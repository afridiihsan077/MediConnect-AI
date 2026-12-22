"""Declarative base (kept separate to avoid circular imports with models)."""
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
