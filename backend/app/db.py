"""Database connection. Only connection helpers live here; queries belong in each module's
repository.py (see docs/architecture.md)."""
from sqlalchemy import create_engine, text

from app.config import settings

# create_engine is lazy: nothing connects until the first query.
engine = create_engine(settings.database_url, pool_pre_ping=True)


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
