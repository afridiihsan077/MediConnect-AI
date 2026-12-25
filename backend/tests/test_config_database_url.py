"""DATABASE_URL handling for hosted deploys (Neon -> Render).

The deploy step should be "paste one connection string", not "split it into
four variables by hand" — and Neon requires TLS.
"""
from app.core.config import Settings


def make(**kwargs) -> Settings:
    return Settings(_env_file=None, **kwargs)


def test_neon_url_gets_driver_and_ssl():
    s = make(DATABASE_URL="postgresql://user:pass@ep-x.aws.neon.tech/mediconnect")
    assert s.database_url == (
        "postgresql+psycopg://user:pass@ep-x.aws.neon.tech/mediconnect"
        "?sslmode=require"
    )


def test_neon_url_keeps_existing_sslmode():
    url = "postgresql://user:pass@ep-x-pooler.aws.neon.tech/db?sslmode=require"
    assert make(DATABASE_URL=url).database_url == (
        "postgresql+psycopg://user:pass@ep-x-pooler.aws.neon.tech/db"
        "?sslmode=require"
    )


def test_legacy_postgres_scheme_is_normalized():
    s = make(DATABASE_URL="postgres://user:pass@localhost:5432/mediconnect")
    assert s.database_url == "postgresql+psycopg://user:pass@localhost:5432/mediconnect"


def test_database_url_wins_over_postgres_parts():
    s = make(
        DATABASE_URL="postgresql://u:p@host.example.com/db",
        POSTGRES_HOST="other",
        POSTGRES_USER="ignored",
    )
    assert "host.example.com" in s.database_url
    assert "ignored" not in s.database_url


def test_split_parts_quote_special_characters_in_password():
    s = make(POSTGRES_USER="user", POSTGRES_PASSWORD="p@ss:w/rd", POSTGRES_HOST="h")
    assert s.database_url == "postgresql+psycopg://user:p%40ss%3Aw%2Frd@h:5432/mediconnect"
