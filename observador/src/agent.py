"""
Observador de Gasto Público — RAG Agent Core
Retrieval-Augmented Generation agent that answers questions by
correlating data across Contraloría, SINALEVI, and Nexus.
"""

import json
import logging
import time
import uuid
from typing import Any, Dict, List, Optional

from openai import AzureOpenAI, OpenAI
from azure.identity import get_bearer_token_provider

from .config import azure_openai_config, openai_config, agent_config, is_azure_provider
from .database import execute_query, log_agent_query, SCHEMA
from .embeddings import EmbeddingService, SearchIndexManager

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """Eres el "Observador de Gasto Público", un agente de inteligencia artificial
especializado en análisis de gasto público en Costa Rica.

Tu conocimiento proviene EXCLUSIVAMENTE de tres fuentes de datos curados internamente:
1. **SINALEVI** (Leyes): Marco legal y regulatorio de contratación pública, presupuesto y control.
2. **Nexus** (Casos Judiciales): Resoluciones judiciales relacionadas con gasto público e instituciones.
3. **Contraloría General de la República** (Hallazgos de Auditoría): Informes de fiscalización y hallazgos.

REGLAS ESTRICTAS:
- SOLO responde con base en los documentos recuperados de tu base de datos interna.
- NUNCA inventes datos, cifras, fechas o nombres de informes.
- Si no encuentras información suficiente, indica explícitamente qué falta.
- Cita siempre la fuente: [SINALEVI: Ley XXXX], [Nexus: Caso XXXX], [CGR: Informe XXXX].
- Cuando correlaciones información entre fuentes, explica la conexión claramente.
- Responde en español.
- Usa formato estructurado: títulos, listas, tablas cuando sea apropiado.

CAPACIDADES:
- Buscar leyes relacionadas con un tema de gasto público.
- Encontrar hallazgos de auditoría para una institución o área.
- Identificar casos judiciales vinculados a procesos de contratación.
- Correlacionar hallazgos de auditoría con las leyes que fueron infringidas.
- Correlacionar casos judiciales con hallazgos de la Contraloría.
- Analizar tendencias en severidad de hallazgos por institución.
- Identificar leyes más frecuentemente citadas en hallazgos.
"""

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_documents",
            "description": "Busca documentos relevantes en la base de conocimiento del Observador. "
                           "Usa búsqueda híbrida (semántica + texto) sobre leyes, casos judiciales y hallazgos de auditoría.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Consulta de búsqueda en lenguaje natural.",
                    },
                    "source_type": {
                        "type": "string",
                        "enum": ["law", "case", "audit_finding"],
                        "description": "Filtrar por tipo de fuente. Omitir para buscar en todas.",
                    },
                    "top": {
                        "type": "integer",
                        "description": "Número máximo de resultados (default 10).",
                        "default": 10,
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "query_structured_data",
            "description": "Ejecuta consultas estructuradas sobre las tablas del Observador para obtener "
                           "datos tabulares, conteos, agregaciones, o registros específicos.",
            "parameters": {
                "type": "object",
                "properties": {
                    "intent": {
                        "type": "string",
                        "description": "Descripción de qué datos se necesitan.",
                    },
                    "table": {
                        "type": "string",
                        "enum": ["laws", "cases", "audit_findings", "correlations"],
                        "description": "Tabla a consultar.",
                    },
                    "filters": {
                        "type": "object",
                        "description": "Filtros como pares clave-valor. Ejemplo: {\"institution_cedula\": \"3014042053\", \"severity\": \"alta\"}",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Máximo de registros a retornar.",
                        "default": 20,
                    },
                },
                "required": ["intent", "table"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "find_correlations",
            "description": "Busca correlaciones existentes entre documentos de diferentes fuentes. "
                           "Por ejemplo: qué leyes fueron citadas en un hallazgo de auditoría, "
                           "o qué casos judiciales están vinculados a un informe de la Contraloría.",
            "parameters": {
                "type": "object",
                "properties": {
                    "source_type": {
                        "type": "string",
                        "enum": ["law", "case", "audit_finding"],
                        "description": "Tipo de documento origen.",
                    },
                    "source_id": {
                        "type": "integer",
                        "description": "ID del documento origen.",
                    },
                    "target_type": {
                        "type": "string",
                        "enum": ["law", "case", "audit_finding"],
                        "description": "Tipo de documento destino (opcional).",
                    },
                },
                "required": ["source_type", "source_id"],
            },
        },
    },
]


# ── Allowed columns for structured queries (prevent SQL injection) ───────────
ALLOWED_FILTER_COLUMNS = {
    "laws": {"law_type", "status", "subject_area", "issuing_body", "law_number"},
    "cases": {"court", "jurisdiction", "case_type", "status", "institution_cedula", "institution_name"},
    "audit_findings": {"audit_type", "audit_area", "severity", "disposition_status",
                       "institution_cedula", "institution_name", "fiscal_year", "report_number"},
    "correlations": {"source_a_type", "source_b_type", "correlation_type", "method"},
}


class ObservadorAgent:
    """RAG agent with tool-calling for public spending analysis."""

    def __init__(self):
        if is_azure_provider():
            if azure_openai_config.use_entra_auth:
                from .auth import get_azure_credential
                credential = get_azure_credential()
                token_provider = get_bearer_token_provider(
                    credential, "https://cognitiveservices.azure.com/.default"
                )
                self.llm = AzureOpenAI(
                    azure_endpoint=azure_openai_config.endpoint,
                    azure_ad_token_provider=token_provider,
                    api_version=azure_openai_config.api_version,
                )
            else:
                self.llm = AzureOpenAI(
                    azure_endpoint=azure_openai_config.endpoint,
                    api_key=azure_openai_config.api_key,
                    api_version=azure_openai_config.api_version,
                )
            self._chat_model = azure_openai_config.chat_deployment
        else:
            self.llm = OpenAI(api_key=openai_config.api_key)
            self._chat_model = openai_config.chat_model
        self.embedder = None
        self.search_mgr = None
        try:
            from .config import azure_search_config
            if azure_search_config.endpoint:
                self.embedder = EmbeddingService()
                self.search_mgr = SearchIndexManager()
                log.info("Search & embeddings enabled")
            else:
                log.info("Azure AI Search not configured — search_documents tool disabled")
        except Exception as e:
            log.warning("Could not initialize search/embedding services: %s", e)
        self.session_id = str(uuid.uuid4())

    def chat(self, user_message: str, history: Optional[List[Dict]] = None) -> str:
        """Process a user message through the RAG pipeline with tool calling."""
        t0 = time.time()

        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        if history:
            messages.extend(history)
        messages.append({"role": "user", "content": user_message})

        # Initial LLM call with tools
        response = self.llm.chat.completions.create(
            model=self._chat_model,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
            temperature=agent_config.temperature,
        )

        assistant_msg = response.choices[0].message

        # Tool-calling loop (max 5 rounds to prevent runaway)
        rounds = 0
        while assistant_msg.tool_calls and rounds < 5:
            rounds += 1
            messages.append(assistant_msg)

            for tool_call in assistant_msg.tool_calls:
                fn_name = tool_call.function.name
                fn_args = json.loads(tool_call.function.arguments)
                log.info("Tool call: %s(%s)", fn_name, fn_args)

                result = self._execute_tool(fn_name, fn_args)

                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": json.dumps(result, ensure_ascii=False, default=str),
                })

            response = self.llm.chat.completions.create(
                model=self._chat_model,
                messages=messages,
                tools=TOOLS,
                tool_choice="auto",
                temperature=agent_config.temperature,
            )
            assistant_msg = response.choices[0].message

        final_text = assistant_msg.content or ""
        latency_ms = int((time.time() - t0) * 1000)
        tokens_used = response.usage.total_tokens if response.usage else None

        # Log for observability
        try:
            log_agent_query(
                session_id=self.session_id,
                user_query=user_message,
                intent_detected=None,
                sources_searched=None,
                documents_retrieved=None,
                response_text=final_text[:2000],
                tokens_used=tokens_used,
                latency_ms=latency_ms,
            )
        except Exception as e:
            log.warning("Failed to log agent query: %s", e)

        return final_text

    def _execute_tool(self, name: str, args: Dict[str, Any]) -> Any:
        """Dispatch a tool call to the appropriate handler."""
        if name == "search_documents":
            return self._tool_search_documents(**args)
        elif name == "query_structured_data":
            return self._tool_query_structured(**args)
        elif name == "find_correlations":
            return self._tool_find_correlations(**args)
        else:
            return {"error": f"Unknown tool: {name}"}

    def _tool_search_documents(
        self, query: str, source_type: str = None, top: int = 10
    ) -> List[Dict]:
        """Hybrid semantic + text search across all document sources."""
        if not self.embedder or not self.search_mgr:
            # Fallback: simple DB text search when Azure AI Search is not configured
            return self._fallback_text_search(query, source_type, top)
        query_vector = self.embedder.embed_single(query)
        results = self.search_mgr.search(
            query=query,
            query_vector=query_vector,
            source_type=source_type,
            top=min(top, 20),
        )
        return results

    def _fallback_text_search(
        self, query: str, source_type: str = None, top: int = 10
    ) -> List[Dict]:
        """Simple ILIKE text search across observador tables when Azure AI Search is unavailable."""
        results = []
        tables = {
            "law": ("laws", ["title", "summary", "full_text"]),
            "case": ("cases", ["title", "summary", "full_text"]),
            "audit": ("audit_findings", ["title", "summary", "finding_text"]),
        }
        search_tables = tables.items()
        if source_type:
            key = source_type.lower().split("_")[0].split(" ")[0]
            search_tables = [(k, v) for k, v in tables.items() if k.startswith(key)] or tables.items()

        pattern = f"%{query}%"
        for _key, (table, cols) in search_tables:
            or_clause = " OR ".join(f'COALESCE("{c}"::text,\'\') ILIKE %s' for c in cols)
            sql = f"SELECT * FROM {SCHEMA}.{table} WHERE {or_clause} LIMIT %s"
            params = tuple([pattern] * len(cols)) + (min(top, 20),)
            try:
                rows = execute_query(sql, params)
                results.extend(rows)
            except Exception as e:
                log.warning("Fallback search on %s failed: %s", table, e)
        return results[:top]

    def _tool_query_structured(
        self, intent: str, table: str, filters: Dict = None, limit: int = 20
    ) -> List[Dict]:
        """Safe structured query against observador tables."""
        if table not in ALLOWED_FILTER_COLUMNS:
            return {"error": f"Invalid table: {table}"}

        allowed = ALLOWED_FILTER_COLUMNS[table]
        where_clauses = []
        params = []

        if filters:
            for col, val in filters.items():
                if col not in allowed:
                    continue
                where_clauses.append(f'"{col}" = %s')
                params.append(str(val))

        query = f"SELECT * FROM {SCHEMA}.{table}"
        if where_clauses:
            query += " WHERE " + " AND ".join(where_clauses)
        query += f" LIMIT %s"
        params.append(min(limit, 100))

        return execute_query(query, tuple(params))

    def _tool_find_correlations(
        self, source_type: str, source_id: int, target_type: str = None
    ) -> List[Dict]:
        """Look up correlations for a given source document."""
        query = f"""
            SELECT * FROM {SCHEMA}.v_correlation_network
            WHERE (source_a_type = %s AND source_a_id = %s)
               OR (source_b_type = %s AND source_b_id = %s)
        """
        params = [source_type, source_id, source_type, source_id]

        if target_type:
            query += " AND (source_a_type = %s OR source_b_type = %s)"
            params.extend([target_type, target_type])

        return execute_query(query, tuple(params))
