from datetime import datetime, timedelta

import pytest
from sqlalchemy import text

pytestmark = pytest.mark.integration
API = "/api/v1/ride-requests"
BODY = {"flight_no": "AI123", "drop_label": "Zone C, city centre", "drop_lat": 18.52,
        "drop_lng": 73.86, "bags": 1, "max_wait_minutes": 20, "women_only": False}


def parse(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def test_create_request_computes_ready_time_and_fare_on_the_server(seeded, auth):
    flight = seeded.get("/api/v1/flights/AI123", headers=auth).json()
    response = seeded.post(API, json=BODY, headers=auth)
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "pending" and body["group_id"] is None
    assert body["flight_no"] == "AI123" and body["terminal"] == "T1"
    # landing + 10 min walking + 20 min for checked bags
    assert parse(body["ready_at"]) - parse(flight["estimated_arrival"]) == timedelta(minutes=30)
    assert body["solo_fare_paise"] > 0


def test_no_bags_means_no_baggage_wait(seeded, auth):
    flight = seeded.get("/api/v1/flights/AI123", headers=auth).json()
    body = seeded.post(API, json={**BODY, "bags": 0}, headers=auth).json()
    assert parse(body["ready_at"]) - parse(flight["estimated_arrival"]) == timedelta(minutes=10)


def test_fare_comes_from_the_pricing_engine_using_the_estimated_road_distance(seeded, auth):
    from app.core.geo import Point, haversine_km
    from app.modules.pricing.service import FareConfig, group_cost_paise
    body = seeded.post(API, json=BODY, headers=auth).json()
    km = haversine_km(Point(18.5822, 73.9197), Point(18.52, 73.86)) * 1.3
    assert body["distance_source"] == "estimate"  # tests never use a real routing provider
    assert body["drop_distance_km"] == pytest.approx(km, abs=0.01)
    expected = group_cost_paise(Point(18.5822, 73.9197), [Point(18.52, 73.86)], FareConfig(),
                                dist=lambda a, b: round(km, 2))
    assert body["solo_fare_paise"] == expected


def test_a_real_route_sets_the_distance_and_the_fare(seeded, auth):
    from app.main import app
    from app.modules.routing.service import get_road_service
    from tests.unit.test_routing import FakeProvider, make
    app.dependency_overrides[get_road_service] = lambda: make(FakeProvider(km=12.5))
    body = seeded.post(API, json=BODY, headers=auth).json()
    assert body["distance_source"] == "road" and body["drop_distance_km"] == 12.5
    assert body["solo_fare_paise"] == 37500  # 12.5 km at 30 rupees per km


def test_a_broken_routing_provider_does_not_break_requests(seeded, auth):
    from app.main import app
    from app.modules.routing.service import get_road_service
    from tests.unit.test_routing import FakeProvider, make
    app.dependency_overrides[get_road_service] = lambda: make(FakeProvider(fail=True))
    response = seeded.post(API, json=BODY, headers=auth)
    assert response.status_code == 201
    assert response.json()["distance_source"] == "estimate"


def test_a_farther_drop_costs_more(seeded, auth):
    near = seeded.post(API, json={**BODY, "drop_lat": 18.57, "drop_lng": 73.91}, headers=auth)
    seeded.delete(f"{API}/{near.json()['id']}", headers=auth)
    far = seeded.post(API, json={**BODY, "drop_lat": 18.40, "drop_lng": 73.70}, headers=auth)
    assert far.json()["solo_fare_paise"] > near.json()["solo_fare_paise"]


def test_requests_need_login(seeded):
    assert seeded.post(API, json=BODY).status_code == 401
    assert seeded.get(API).status_code == 401


def test_unknown_flight_is_a_404(seeded, auth):
    response = seeded.post(API, json={**BODY, "flight_no": "XX999"}, headers=auth)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "FLIGHT_NOT_FOUND"


@pytest.mark.parametrize("change", [{"bags": 7}, {"max_wait_minutes": 2}, {"flight_no": "?"},
                                    {"drop_lat": 200}])
def test_invalid_requests_are_a_422(seeded, auth, change):
    assert seeded.post(API, json={**BODY, **change}, headers=auth).status_code == 422


def test_second_active_request_for_the_same_flight_is_refused(seeded, auth):
    assert seeded.post(API, json=BODY, headers=auth).status_code == 201
    response = seeded.post(API, json=BODY, headers=auth)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "DUPLICATE_REQUEST"


def test_the_database_itself_blocks_duplicates(seeded, auth, test_engine):
    first = seeded.post(API, json=BODY, headers=auth).json()
    with test_engine.begin() as conn, pytest.raises(Exception, match="ride_requests_one_active"):
        conn.execute(text("""
            INSERT INTO ride_requests (user_id, flight_id, airport_id, flight_no, terminal,
              drop_label, drop_lat, drop_lng, ready_at, max_wait_minutes, bags, solo_fare_paise,
              drop_distance_km, distance_source)
            SELECT user_id, flight_id, airport_id, flight_no, terminal, drop_label, drop_lat,
              drop_lng, ready_at, max_wait_minutes, bags, solo_fare_paise,
              drop_distance_km, distance_source
            FROM ride_requests WHERE id = :id"""), {"id": first["id"]})


def test_women_only_is_for_women(seeded, auth, auth_man):
    assert seeded.post(API, json={**BODY, "women_only": True}, headers=auth).status_code == 201
    response = seeded.post(API, json={**BODY, "women_only": True}, headers=auth_man)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "WOMEN_ONLY_NOT_ALLOWED"


def test_list_shows_only_my_requests_newest_first(seeded, auth, auth_man):
    seeded.post(API, json=BODY, headers=auth)
    seeded.post(API, json={**BODY, "flight_no": "UK881"}, headers=auth)
    seeded.post(API, json=BODY, headers=auth_man)
    mine = seeded.get(API, headers=auth).json()
    assert [r["flight_no"] for r in mine] == ["UK881", "AI123"]
    assert len(seeded.get(API, headers=auth_man).json()) == 1


def test_other_peoples_requests_look_like_they_do_not_exist(seeded, auth, auth_man):
    request_id = seeded.post(API, json=BODY, headers=auth).json()["id"]
    assert seeded.get(f"{API}/{request_id}", headers=auth).status_code == 200
    assert seeded.get(f"{API}/{request_id}", headers=auth_man).status_code == 404
    assert seeded.delete(f"{API}/{request_id}", headers=auth_man).status_code == 404


def test_malformed_id_is_a_422_not_a_crash(seeded, auth):
    assert seeded.get(f"{API}/not-a-uuid", headers=auth).status_code == 422


def test_cancel_then_request_again(seeded, auth):
    request_id = seeded.post(API, json=BODY, headers=auth).json()["id"]
    cancelled = seeded.delete(f"{API}/{request_id}", headers=auth)
    assert cancelled.status_code == 200 and cancelled.json()["status"] == "cancelled"
    again = seeded.delete(f"{API}/{request_id}", headers=auth)
    assert again.status_code == 409 and again.json()["error"]["code"] == "NOT_CANCELLABLE"
    assert seeded.post(API, json=BODY, headers=auth).status_code == 201


def test_spatial_column_is_filled_by_the_database(seeded, auth, test_engine):
    seeded.post(API, json=BODY, headers=auth)
    with test_engine.connect() as conn:
        lat, lng, metres = conn.execute(text("""
            SELECT ST_Y(r.drop_location::geometry), ST_X(r.drop_location::geometry),
                   ST_Distance(r.drop_location, a.location)
            FROM ride_requests r JOIN airports a ON a.id = r.airport_id""")).one()
    assert (lat, lng) == (18.52, 73.86)
    assert 5_000 < metres < 15_000  # the drop is some kilometres from the airport


@pytest.mark.parametrize(("lat", "lng", "code"), [
    (18.5822, 73.9197, "DROP_TOO_CLOSE"),  # exactly at the airport
    (28.6, 77.2, "DROP_TOO_FAR"),  # another city, far beyond the limit
])
def test_drop_off_must_be_a_sensible_distance_from_the_airport(seeded, auth, lat, lng, code):
    response = seeded.post(API, json={**BODY, "drop_lat": lat, "drop_lng": lng}, headers=auth)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == code
    assert seeded.get(API, headers=auth).json() == []  # nothing was saved
