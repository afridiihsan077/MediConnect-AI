"""Dev-only schema bootstrap for the SQLite fallback (no Alembic needed)."""
from sqlalchemy import text
from sqlalchemy.engine import Engine


def ensure_schema(engine: Engine) -> None:
    """Create all tables if they do not exist (dev/demo convenience only)."""
    from app.db.base import Base

    Base.metadata.create_all(engine)
