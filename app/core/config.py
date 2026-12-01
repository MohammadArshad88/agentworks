"""Application configuration, read from environment variables.

Phase 2: Ollama is the default LLM / embedding provider, running locally
— no API key is needed to start the API. If Ollama is not running, the
API still starts and /health still answers; RAG falls back to a local
hash-based embedding and an extractive (quoted-passage) answer, and the
vector store is a local SQLite file. PostgreSQL + pgvector remains the
documented production option in docker-compose.yml.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "agentworks"
    environment: str = "development"
    log_level: str = "INFO"
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # --- LLM provider (Phase 2: Ollama local by default) ---
    llm_provider: str = "ollama"  # ollama | openai | anthropic
    llm_model: str = "llama3.1:8b"
    ollama_base_url: str = "http://localhost:11434"
    ollama_embedding_model: str = "nomic-embed-text"
    openai_api_key: str = ""
    anthropic_api_key: str = ""

    # --- RAG ---
    embedding_mode: str = "auto"  # auto | ollama | hash
    embedding_dim: int = 384
    vector_store_path: str = "data/vector_store.db"
    data_docs_dir: str = "data/docs"
    chunk_size: int = 800
    chunk_overlap: int = 100
    top_k: int = 4

    # --- Data layer (production option) ---
    database_url: str = ""
    redis_url: str = ""

    # --- Phase 3: per-request metrics log (local SQLite file) ---
    metrics_db_path: str = "data/metrics.db"


settings = Settings()
