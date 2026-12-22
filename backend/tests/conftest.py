import os
from datetime import timedelta
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app import db
from app.config import settings
from app.core import clock
from app.core.ratelimit import DailyBudget, SlidingWindowLimiter, TTLCache
from app.db import get_db
from app.main import app
from app.modules.flights.models import Airport, Flight
from app.modules.routing.service import RoadDistanceService, get_road_service

BACKEND = Path(__file__).resolve().parent.parent
TEST_DB_NAME = "airpool_test"


@pytest.fixture
def database_required():
    """Skip database tests when no database is running (CI sets REQUIRE_DB=1 to fail instead)."""
    if db.check_database()["database"] == "up":
        return
    if os.getenv("REQUIRE_DB") == "1":
        pytest.fail("REQUIRE_DB=1 but the database is not reachable")
    pytest.skip("No database running. Start PostgreSQL and check DATABASE_URL in backend/.env")


@pytest.fixture(scope="session")
def test_engine():
    """A separate database for tests, created and migrated on first use.

    Tests empty their tables, so they must never run against your development data.
    """
    base = make_url(settings.database_url)
    try:
        admin = create_engine(base.set(database="postgres"), isolation_level="AUTOCOMMIT")
        with admin.connect() as conn:
            exists = conn.execute(text("SELECT 1 FROM pg_database WHERE datname = :n"),
                                  {"n": TEST_DB_NAME}).scalar()
            if not exists:
                conn.execute(text(f'CREATE DATABASE "{TEST_DB_NAME}"'))
        admin.dispose()
    except Exception as error:
        if os.getenv("REQUIRE_DB") == "1":
            pytest.fail(f"REQUIRE_DB=1 but the test database could not be created: {error}")
        pytest.skip("No database running (needed to create the test database)")

    url = base.set(database=TEST_DB_NAME).render_as_string(hide_password=False)
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "alembic"))
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    command.upgrade(config, "head")
    engine = create_engine(url)
    yield engine
    engine.dispose()


@pytest.fixture
def client(test_engine):
    """A test client wired to the test database. Every table is emptied after each test."""
    session_factory = sessionmaker(bind=test_engine, expire_on_commit=False)

    def override_get_db():
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()
    with test_engine.begin() as conn:
        conn.execute(text("TRUNCATE ride_requests, flights, airports, users CASCADE"))


@pytest.fixture
def seeded(client, test_engine):
    """A demo airport with three flights landing soon."""
    now = clock.now().replace(second=0, microsecond=0)
    with sessionmaker(bind=test_engine)() as session:
        airport = Airport(code="DEMO", name="Demo Airport", lat=18.5822, lng=73.9197)
        session.add(airport)
        session.flush()
        for number, terminal, minutes, delay in [("AI123", "T1", 40, 0), ("6E204", "T2", 30, 25),
                                                  ("UK881", "T1", 55, 0)]:
            scheduled = now + timedelta(minutes=minutes)
            session.add(Flight(flight_no=number, airline="Demo Air", airport_id=airport.id,
                               terminal=terminal, scheduled_arrival=scheduled,
                               estimated_arrival=scheduled + timedelta(minutes=delay),
                               status="delayed" if delay else "scheduled"))
        session.commit()
    return client


USER = {"full_name": "Asha Rao", "email": "asha@example.com", "phone": "9876543210",
        "gender": "female", "password": "Secret123"}


def register(client, **overrides):
    return client.post("/api/v1/auth/register", json={**USER, **overrides})


def login_headers(client, email=USER["email"], password=USER["password"]):
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def auth(seeded):
    """Headers for a registered, logged-in woman (Asha)."""
    register(seeded)
    return login_headers(seeded)


@pytest.fixture
def auth_man(seeded):
    """Headers for a second, male user (Ravi)."""
    register(seeded, email="ravi@example.com", full_name="Ravi Kumar", gender="male")
    return login_headers(seeded, "ravi@example.com")


def offline_roads(road_factor: float = 1.3) -> RoadDistanceService:
    """A road service with no provider: always the straight-line estimate, never any network."""
    return RoadDistanceService(None, TTLCache(60), SlidingWindowLimiter(1, 60),
                               DailyBudget(0), road_factor)


@pytest.fixture(autouse=True)
def never_call_the_real_routing_provider():
    """Even if a real ORS_API_KEY is in .env, tests must not spend the free daily quota."""
    app.dependency_overrides[get_road_service] = offline_roads
    yield
    app.dependency_overrides.pop(get_road_service, None)
