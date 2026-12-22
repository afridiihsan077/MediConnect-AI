"""SQLAlchemy engine and session management."""
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.db.bootstrap import ensure_schema

_connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, pool_pre_ping=True, connect_args=_connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

# Create tables on startup for the SQLite dev fallback. For a hosted
# Postgres deploy without Alembic migrations in the repo, set
# AUTO_CREATE_SCHEMA=true so tables are created on first boot.
if settings.database_url.startswith("sqlite") or settings.AUTO_CREATE_SCHEMA:
    ensure_schema(engine)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency: one session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
