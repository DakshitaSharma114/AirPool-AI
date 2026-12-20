import os

import pytest

from app import db


@pytest.fixture
def database_required():
    """Skip database tests when no database is running (CI sets REQUIRE_DB=1 to fail instead)."""
    if db.check_database()["database"] == "up":
        return
    if os.getenv("REQUIRE_DB") == "1":
        pytest.fail("REQUIRE_DB=1 but the database is not reachable")
    pytest.skip("No database running. Start it with: docker compose up -d db")
