"""Migrate all tables and rows from local SQLite dev DB to PostgreSQL.

Usage (from backend/):
    .venv/Scripts/python scripts/migrate_sqlite_to_postgres.py
    .venv/Scripts/python scripts/migrate_sqlite_to_postgres.py --truncate
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine, func, select, text

from app.core.config import settings
from app.db.base import Base


def build_postgres_url() -> str:
    return (
        f"postgresql+psycopg://{settings.POSTGRES_USER}:{settings.POSTGRES_PASSWORD}"
        f"@{settings.POSTGRES_HOST}:{settings.POSTGRES_PORT}/{settings.POSTGRES_DB}"
    )


def migrate(sqlite_path: Path, pg_url: str, truncate: bool = False) -> None:
    if not sqlite_path.exists():
        raise FileNotFoundError(f"SQLite database not found: {sqlite_path}")

    sqlite_engine = create_engine(f"sqlite+pysqlite:///{sqlite_path}")
    pg_engine = create_engine(pg_url)

    # Create all tables, constraints, and partial indexes on PostgreSQL
    Base.metadata.create_all(bind=pg_engine)

    tables = list(Base.metadata.sorted_tables)

    with sqlite_engine.connect() as src_conn, pg_engine.begin() as dst_conn:
        if truncate:
            table_names = ", ".join(f'"{t.name}"' for t in reversed(tables))
            dst_conn.execute(text(f"TRUNCATE TABLE {table_names} RESTART IDENTITY CASCADE"))

        print(f"Migrating {len(tables)} tables from {sqlite_path.name} -> PostgreSQL...")
        for table in tables:
            existing_count = dst_conn.scalar(select(func.count()).select_from(table))
            src_rows = src_conn.execute(select(table)).fetchall()

            if existing_count and existing_count > 0:
                print(
                    f"  [SKIP] {table.name}: PostgreSQL already has {existing_count} rows "
                    f"(SQLite has {len(src_rows)}). Use --truncate to overwrite."
                )
                continue

            if src_rows:
                payload = [dict(row._mapping) for row in src_rows]
                dst_conn.execute(table.insert(), payload)

            dst_count = dst_conn.scalar(select(func.count()).select_from(table))
            print(f"  [OK]   {table.name}: {len(src_rows)} -> {dst_count} rows")

        # Sync PostgreSQL serial sequence for integer primary key tables (audit_logs)
        dst_conn.execute(
            text(
                "SELECT setval("
                "pg_get_serial_sequence('audit_logs', 'id'), "
                "COALESCE((SELECT MAX(id) FROM audit_logs), 1), "
                "(SELECT COUNT(*) > 0 FROM audit_logs)"
                ")"
            )
        )

    print("Migration completed successfully.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Migrate MediConnect SQLite data to PostgreSQL.")
    parser.add_argument(
        "--sqlite-path",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "mediconnect-dev.db",
        help="Path to the source SQLite database file.",
    )
    parser.add_argument(
        "--pg-url",
        type=str,
        default=build_postgres_url(),
        help="Target PostgreSQL SQLAlchemy URL.",
    )
    parser.add_argument(
        "--truncate",
        action="store_true",
        help="Truncate target PostgreSQL tables before importing.",
    )
    args = parser.parse_args()
    migrate(args.sqlite_path, args.pg_url, truncate=args.truncate)


if __name__ == "__main__":
    main()

