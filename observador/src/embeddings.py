"""
Observador de Gasto Público — Embedding & Search Layer
Handles document chunking, embedding via Azure OpenAI, and indexing
in Azure AI Search for RAG retrieval.
"""

import hashlib
import json
import logging
from typing import Any, Dict, List, Optional

import tiktoken
from openai import AzureOpenAI, OpenAI
from azure.core.credentials import AzureKeyCredential
from azure.identity import InteractiveBrowserCredential, get_bearer_token_provider
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchIndex,
    SearchField,
    SearchFieldDataType,
    SimpleField,
    SearchableField,
    VectorSearch,
    HnswAlgorithmConfiguration,
    VectorSearchProfile,
    SearchField as VectorField,
)
from azure.search.documents.models import VectorizedQuery

from .config import azure_openai_config, azure_search_config, agent_config, openai_config, is_azure_provider

log = logging.getLogger(__name__)


class DocumentChunker:
    """Split documents into token-bounded chunks with overlap."""

    def __init__(
        self,
        chunk_size: int = agent_config.chunk_size,
        chunk_overlap: int = agent_config.chunk_overlap,
        model: str = "cl100k_base",
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.tokenizer = tiktoken.get_encoding(model)

    def chunk(self, text: str) -> List[str]:
        """Split text into overlapping token-bounded chunks."""
        if not text or not text.strip():
            return []

        tokens = self.tokenizer.encode(text)
        if len(tokens) <= self.chunk_size:
            return [text]

        chunks = []
        start = 0
        while start < len(tokens):
            end = start + self.chunk_size
            chunk_tokens = tokens[start:end]
            chunk_text = self.tokenizer.decode(chunk_tokens)
            chunks.append(chunk_text)
            start += self.chunk_size - self.chunk_overlap

        return chunks

    def count_tokens(self, text: str) -> int:
        return len(self.tokenizer.encode(text))


class EmbeddingService:
    """Generate embeddings using OpenAI or Azure OpenAI."""

    def __init__(self):
        if is_azure_provider():
            if azure_openai_config.use_entra_auth:
                from .auth import get_azure_credential
                credential = get_azure_credential()
                token_provider = get_bearer_token_provider(
                    credential, "https://cognitiveservices.azure.com/.default"
                )
                self.client = AzureOpenAI(
                    azure_endpoint=azure_openai_config.endpoint,
                    azure_ad_token_provider=token_provider,
                    api_version=azure_openai_config.api_version,
                )
            else:
                self.client = AzureOpenAI(
                    azure_endpoint=azure_openai_config.endpoint,
                    api_key=azure_openai_config.api_key,
                    api_version=azure_openai_config.api_version,
                )
            self.deployment = azure_openai_config.embedding_deployment
        else:
            self.client = OpenAI(api_key=openai_config.api_key)
            self.deployment = openai_config.embedding_model
        self.dimensions = agent_config.embedding_dimensions

    def embed(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for a batch of texts."""
        if not texts:
            return []

        response = self.client.embeddings.create(
            input=texts,
            model=self.deployment,
            dimensions=self.dimensions,
        )
        return [item.embedding for item in response.data]

    def embed_single(self, text: str) -> List[float]:
        """Generate embedding for a single text."""
        return self.embed([text])[0]


class SearchIndexManager:
    """Create and manage the Azure AI Search index."""

    INDEX_NAME = azure_search_config.index_name

    def __init__(self):
        if azure_search_config.use_entra_auth:
            from .auth import get_azure_credential
            self.credential = get_azure_credential()
        else:
            self.credential = AzureKeyCredential(azure_search_config.api_key)
        self.index_client = SearchIndexClient(
            endpoint=azure_search_config.endpoint,
            credential=self.credential,
        )
        self.search_client = SearchClient(
            endpoint=azure_search_config.endpoint,
            index_name=self.INDEX_NAME,
            credential=self.credential,
        )

    def create_or_update_index(self):
        """Create the search index with vector and hybrid search support."""
        fields = [
            SimpleField(name="id", type=SearchFieldDataType.String, key=True, filterable=True),
            SimpleField(name="source_type", type=SearchFieldDataType.String, filterable=True, facetable=True),
            SimpleField(name="source_id", type=SearchFieldDataType.Int32, filterable=True),
            SimpleField(name="chunk_index", type=SearchFieldDataType.Int32, filterable=True),
            SearchableField(name="title", type=SearchFieldDataType.String),
            SearchableField(name="content", type=SearchFieldDataType.String, analyzer_name="es.microsoft"),
            SimpleField(name="category", type=SearchFieldDataType.String, filterable=True, facetable=True),
            SimpleField(name="doc_date", type=SearchFieldDataType.DateTimeOffset, filterable=True, sortable=True),
            SimpleField(name="external_id", type=SearchFieldDataType.String, filterable=True),
            SearchableField(name="tags", type=SearchFieldDataType.Collection(SearchFieldDataType.String), filterable=True, facetable=True),
            SearchField(
                name="content_vector",
                type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                searchable=True,
                vector_search_dimensions=agent_config.embedding_dimensions,
                vector_search_profile_name="observador-vector-profile",
            ),
        ]

        vector_search = VectorSearch(
            algorithms=[HnswAlgorithmConfiguration(name="observador-hnsw")],
            profiles=[
                VectorSearchProfile(
                    name="observador-vector-profile",
                    algorithm_configuration_name="observador-hnsw",
                )
            ],
        )

        index = SearchIndex(
            name=self.INDEX_NAME,
            fields=fields,
            vector_search=vector_search,
        )

        result = self.index_client.create_or_update_index(index)
        log.info("Index '%s' created/updated", result.name)
        return result

    def index_documents(self, documents: List[Dict[str, Any]]) -> int:
        """Upload documents to the search index. Returns count indexed."""
        if not documents:
            return 0

        # Azure AI Search supports batches of 1000
        batch_size = 1000
        total = 0
        for i in range(0, len(documents), batch_size):
            batch = documents[i : i + batch_size]
            result = self.search_client.upload_documents(documents=batch)
            succeeded = sum(1 for r in result if r.succeeded)
            total += succeeded
            log.info("Indexed batch %d-%d: %d/%d succeeded",
                     i, i + len(batch), succeeded, len(batch))

        return total

    def search(
        self,
        query: str,
        query_vector: Optional[List[float]] = None,
        source_type: Optional[str] = None,
        top: int = agent_config.max_retrieval_results,
    ) -> List[Dict[str, Any]]:
        """Hybrid search: text + vector with optional source filter."""
        filter_expr = None
        if source_type:
            filter_expr = f"source_type eq '{source_type}'"

        vector_queries = []
        if query_vector:
            vector_queries.append(
                VectorizedQuery(
                    vector=query_vector,
                    k_nearest_neighbors=top,
                    fields="content_vector",
                )
            )

        results = self.search_client.search(
            search_text=query,
            vector_queries=vector_queries if vector_queries else None,
            filter=filter_expr,
            top=top,
            select=["id", "source_type", "source_id", "title", "content",
                     "category", "doc_date", "external_id", "tags"],
        )

        return [
            {
                "id": r["id"],
                "source_type": r["source_type"],
                "source_id": r["source_id"],
                "title": r["title"],
                "content": r["content"],
                "category": r.get("category"),
                "doc_date": r.get("doc_date"),
                "tags": r.get("tags", []),
                "score": r["@search.score"],
            }
            for r in results
        ]


class EmbeddingPipeline:
    """Orchestrate chunking → embedding → indexing for all source documents."""

    def __init__(self):
        self.chunker = DocumentChunker()
        self.embedder = EmbeddingService()
        self.search_mgr = SearchIndexManager()

    def process_documents(self, documents: List[Dict[str, Any]]) -> int:
        """Process a batch of documents from v_documents_for_embedding view."""
        all_index_docs = []

        for doc in documents:
            content = doc.get("content", "")
            if not content or not content.strip():
                continue

            chunks = self.chunker.chunk(content)
            texts_to_embed = []
            chunk_metas = []

            for i, chunk_text in enumerate(chunks):
                doc_id = f"{doc['source_type']}_{doc['source_id']}_{i}"
                texts_to_embed.append(chunk_text)
                chunk_metas.append({
                    "id": doc_id,
                    "source_type": doc["source_type"],
                    "source_id": doc["source_id"],
                    "chunk_index": i,
                    "title": doc.get("title", ""),
                    "content": chunk_text,
                    "category": doc.get("category"),
                    "doc_date": doc.get("doc_date"),
                    "external_id": doc.get("external_id", ""),
                    "tags": doc.get("tags") or [],
                })

            # Embed in batches of 16
            batch_size = 16
            for j in range(0, len(texts_to_embed), batch_size):
                batch_texts = texts_to_embed[j : j + batch_size]
                batch_metas = chunk_metas[j : j + batch_size]
                embeddings = self.embedder.embed(batch_texts)

                for meta, vector in zip(batch_metas, embeddings):
                    meta["content_vector"] = vector
                    all_index_docs.append(meta)

        if all_index_docs:
            count = self.search_mgr.index_documents(all_index_docs)
            log.info("Embedding pipeline: %d chunks indexed from %d documents",
                     count, len(documents))
            return count
        return 0
