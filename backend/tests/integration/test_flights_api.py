import pytest

pytestmark = pytest.mark.integration


def test_flight_lookup(seeded, auth):
    response = seeded.get("/api/v1/flights/ai123", headers=auth)
    assert response.status_code == 200
    body = response.json()
    assert body["flight_no"] == "AI123" and body["terminal"] == "T1"
    assert body["delay_minutes"] == 0


def test_delayed_flight_reports_its_delay(seeded, auth):
    body = seeded.get("/api/v1/flights/6E204", headers=auth).json()
    assert body["delay_minutes"] == 25 and body["status"] == "delayed"


def test_unknown_flight(seeded, auth):
    response = seeded.get("/api/v1/flights/XX999", headers=auth)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "FLIGHT_NOT_FOUND"


def test_flight_lookup_needs_login(seeded):
    assert seeded.get("/api/v1/flights/AI123").status_code == 401
