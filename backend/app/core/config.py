"""Application configuration loaded from environment variables (.env)."""
from functools import lru_cache
from urllib.parse import quote, urlsplit, urlunsplit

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
    # Preferred on hosted deploys (Neon/Render): paste the provider's full
    # connection string as one variable instead of splitting it into the
    # POSTGRES_* parts below. When set, it wins over POSTGRES_*.
    DATABASE_URL: str = ""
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
        if self.DATABASE_URL.strip():
            return _normalize_database_url(self.DATABASE_URL.strip())
        # Quote credentials so passwords with @, :, / etc. cannot corrupt the URL.
        user = quote(self.POSTGRES_USER, safe="")
        password = quote(self.POSTGRES_PASSWORD, safe="")
        return (
            f"postgresql+psycopg://{user}:{password}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == "production"


def _normalize_database_url(url: str) -> str:
    """Make a provider connection string usable by SQLAlchemy + psycopg.

    Neon/Render hand out ``postgresql://...`` (sometimes ``postgres://...``);
    SQLAlchemy needs the driver named. Neon also requires TLS, so add
    ``sslmode=require`` for neon.tech hosts when the string omits it.
    """
    parts = urlsplit(url)
    scheme = parts.scheme.lower()
    if scheme in ("postgres", "postgresql"):
        scheme = "postgresql+psycopg"
    query = parts.query
    host = (parts.hostname or "").lower()
    if host.endswith("neon.tech") and "sslmode=" not in query:
        query = f"{query}&sslmode=require" if query else "sslmode=require"
    return urlunsplit((scheme, parts.netloc, parts.path, query, parts.fragment))


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
