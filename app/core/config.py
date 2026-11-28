"""Application configuration, read from environment variables.

Phase 1: only the app/logging settings are used. LLM, database and cache
settings are declared now as optional placeholders so later phases can wire
them in without changing this module's interface. No real secrets are
defaulted here, and a missing LLM key is a warning, not a startup failure —
the agent (Phase 2+) is what needs a key, not the API skeleton.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "agentworks"
    environment: str = "development"
    log_level: str = "INFO"
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # --- Phase 2+ placeholders (optional, empty by default) ---
    llm_provider: str = "openai"  # openai | anthropic
    llm_model: str = "gpt-4o-mini"
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    database_url: str = ""
    redis_url: str = ""


settings = Settings()
