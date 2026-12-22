"""Integration test: talks to the real PostgreSQL + PostGIS database."""
import pytest
from fastapi.testclient import TestClient

from app.main import app

pytestmark = pytest.mark.integration


def test_health_with_real_database(database_required):
    response = TestClient(app).get("/api/v1/health")
    body = response.json()
    assert response.status_code == 200
    assert body["database"] == "up"
    assert body["postgis"]  # a version string such as "3.4 USE_GEOS=1 ..."
