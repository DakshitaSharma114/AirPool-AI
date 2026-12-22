"""Database connection and sessions. Queries belong in each module's repository.py
(see docs/architecture.md)."""
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    """Parent of every table model. Tables themselves are created by Alembic migrations."""


# create_engine is lazy: nothing connects until the first query.
engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one database session per request."""
    with SessionLocal() as session:
        yield session


DbSession = Annotated[Session, Depends(get_db)]


def check_database() -> dict:
    """Return the state of the database and the PostGIS extension."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            try:
                postgis = conn.execute(text("SELECT postgis_version()")).scalar_one()
            except Exception:
                postgis = None  # database is up but PostGIS is not installed
        return {"database": "up", "postgis": postgis}
    except Exception:
        return {"database": "down", "postgis": None}
