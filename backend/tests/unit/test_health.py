"""Unit tests: the database is replaced by a fake, so no Docker is needed."""
from fastapi.testclient import TestClient

from app.core import health as health_module
from app.main import app

client = TestClient(app)


def test_health_ok_when_database_and_postgis_are_up(monkeypatch):
    monkeypatch.setattr(health_module.db, "check_database",
                        lambda: {"database": "up", "postgis": "3.4 USE_GEOS=1"})
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "up", "postgis": "3.4 USE_GEOS=1"}


def test_health_503_when_database_is_down(monkeypatch):
    monkeypatch.setattr(health_module.db, "check_database",
                        lambda: {"database": "down", "postgis": None})
    response = client.get("/api/v1/health")
    assert response.status_code == 503
    assert response.json()["status"] == "degraded"


def test_health_503_when_postgis_is_missing(monkeypatch):
    monkeypatch.setattr(health_module.db, "check_database",
                        lambda: {"database": "up", "postgis": None})
    assert client.get("/api/v1/health").status_code == 503


def test_cors_allows_the_frontend_origin():
    response = client.options(
        "/api/v1/health",
        headers={"Origin": "http://localhost:8080", "Access-Control-Request-Method": "GET"},
    )
    assert response.headers["access-control-allow-origin"] == "http://localhost:8080"
