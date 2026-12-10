"""
Observador de Gasto Público — Configuration
Loads environment variables and provides typed config objects.
"""

import os
from pathlib import Path
from dataclasses import dataclass, field
from dotenv import load_dotenv

# Load .env from observador/ directory
_ENV_PATH = Path(__file__).parent.parent / ".env"
if _ENV_PATH.exists():
    load_dotenv(_ENV_PATH)
else:
    # Fallback to project root .env
    load_dotenv(Path(__file__).parent.parent.parent / ".env")


def _env(key: str, default: str = "") -> str:
    return os.environ.get(key, default)


def is_azure_provider() -> bool:
    return _env("OPENAI_PROVIDER", "openai").lower() == "azure"


@dataclass(frozen=True)
class OpenAIConfig:
    api_key: str = field(default_factory=lambda: _env("OPENAI_API_KEY"))
    chat_model: str = field(default_factory=lambda: _env("OPENAI_CHAT_MODEL", "gpt-4o"))
    embedding_model: str = field(default_factory=lambda: _env("OPENAI_EMBEDDING_MODEL", "text-embedding-3-large"))

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)


@dataclass(frozen=True)
class AzureOpenAIConfig:
    endpoint: str = field(default_factory=lambda: _env("AZURE_OPENAI_ENDPOINT"))
    api_key: str = field(default_factory=lambda: _env("AZURE_OPENAI_API_KEY"))  # Optional — falls back to DefaultAzureCredential
    chat_deployment: str = field(default_factory=lambda: _env("AZURE_OPENAI_CHAT_DEPLOYMENT", "gpt-4o"))
    embedding_deployment: str = field(default_factory=lambda: _env("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "text-embedding-3-large"))
    api_version: str = field(default_factory=lambda: _env("AZURE_OPENAI_API_VERSION", "2024-12-01-preview"))

    @property
    def use_entra_auth(self) -> bool:
        return not self.api_key


@dataclass(frozen=True)
class AzureSearchConfig:
    endpoint: str = field(default_factory=lambda: _env("AZURE_SEARCH_ENDPOINT"))
    api_key: str = field(default_factory=lambda: _env("AZURE_SEARCH_API_KEY"))  # Optional — falls back to DefaultAzureCredential
    index_name: str = field(default_factory=lambda: _env("AZURE_SEARCH_INDEX_NAME", "observador-docs"))

    @property
    def use_entra_auth(self) -> bool:
        return not self.api_key


@dataclass(frozen=True)
class DatabaseConfig:
    host: str = field(default_factory=lambda: _env("POSTGRES_HOST", "localhost"))
    port: int = field(default_factory=lambda: int(_env("POSTGRES_PORT", "5432")))
    database: str = field(default_factory=lambda: _env("POSTGRES_DB", "sicop_open_data"))
    user: str = field(default_factory=lambda: _env("POSTGRES_USER", "postgres"))
    password: str = field(default_factory=lambda: _env("POSTGRES_PASSWORD", "postgres"))

    @property
    def connection_params(self) -> dict:
        return {
            "host": self.host,
            "port": self.port,
            "database": self.database,
            "user": self.user,
            "password": self.password,
        }


@dataclass(frozen=True)
class AgentConfig:
    embedding_model: str = field(default_factory=lambda: _env("EMBEDDING_MODEL", "text-embedding-3-large"))
    embedding_dimensions: int = field(default_factory=lambda: int(_env("EMBEDDING_DIMENSIONS", "1536")))
    chunk_size: int = field(default_factory=lambda: int(_env("CHUNK_SIZE", "1000")))
    chunk_overlap: int = field(default_factory=lambda: int(_env("CHUNK_OVERLAP", "200")))
    max_retrieval_results: int = field(default_factory=lambda: int(_env("MAX_RETRIEVAL_RESULTS", "10")))
    temperature: float = field(default_factory=lambda: float(_env("TEMPERATURE", "0.1")))


# Singleton instances
openai_config = OpenAIConfig()
azure_openai_config = AzureOpenAIConfig()
azure_search_config = AzureSearchConfig()
db_config = DatabaseConfig()
agent_config = AgentConfig()
