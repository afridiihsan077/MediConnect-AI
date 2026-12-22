"""Application configuration loaded from environment variables (.env)."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- App ---
    APP_NAME: str = "MediConnect AI"
    ENVIRONMENT: str = "development"
    SECRET_KEY: str = "change-me-to-a-long-random-string"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7

    # --- Database ---
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = "mediconnect"
    POSTGRES_PASSWORD: str = "change-me"
    POSTGRES_DB: str = "mediconnect"
    # Dev-only fallback: use local SQLite when Postgres is unavailable.
    # Production MUST use PostgreSQL (pgvector + row locks are required).
    DB_FALLBACK_SQLITE: bool = False
    # Hosted deploys without Alembic migrations: create tables on boot.
    AUTO_CREATE_SCHEMA: bool = False
    # Comma-separated frontend origins allowed by CORS (deployed site URL).
    FRONTEND_ORIGINS: str = "http://localhost:3000"

    # --- Redis ---
    REDIS_URL: str = "redis://localhost:6379/0"

    # --- AI / Mock Mode ---
    AI_MOCK_MODE: bool = True
    LLM_PROVIDER: str = "mock"
    LLM_API_KEY: str = ""

    # --- RAG / embeddings ---
    VECTOR_DIM: int = 1536

    @property
    def database_url(self) -> str:
        if self.DB_FALLBACK_SQLITE and not self.is_production:
            return "sqlite+pysqlite:///./mediconnect-dev.db"
        return (
            f"postgresql+psycopg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
