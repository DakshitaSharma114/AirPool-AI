import pytest

from app.main import app
from app.modules.places.provider import PlacesUnavailable, feature_to_place
from app.modules.places.service import get_places_service
from tests.unit.test_places import FEATURE, FakeProvider, service

pytestmark = pytest.mark.integration
API = "/api/v1/places"


@pytest.fixture
def places(auth):
    """A places service with a fake provider, plus login headers."""
    provider = FakeProvider()
    shared = service(provider, limit=5)  # one instance, like the real app, so limits persist
    app.dependency_overrides[get_places_service] = lambda: shared
    yield provider
    app.dependency_overrides.pop(get_places_service, None)


def test_search_returns_places(seeded, auth, places):
    response = seeded.get(API + "/search", params={"q": "koregaon", "lat": 18.58, "lng": 73.92},
                          headers=auth)
    assert response.status_code == 200
    assert response.json() == [{"label": feature_to_place(FEATURE).label,
                                "lat": 18.5362, "lng": 73.8939}]


def test_search_needs_login(seeded, places):
    assert seeded.get(API + "/search", params={"q": "pune"}).status_code == 401
    assert seeded.get(API + "/reverse", params={"lat": 18.5, "lng": 73.9}).status_code == 401


@pytest.mark.parametrize("params", [
    {"q": "ab"}, {"q": "x" * 101}, {"q": "pune", "lat": 18.5}, {"q": "pune", "lat": 99, "lng": 73},
])
def test_bad_searches_are_a_422(seeded, auth, places, params):
    response = seeded.get(API + "/search", params=params, headers=auth)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_reverse_lookup(seeded, auth, places):
    response = seeded.get(API + "/reverse", params={"lat": 18.52, "lng": 73.86}, headers=auth)
    assert response.status_code == 200
    assert response.json()["label"].startswith("Pinned location")


def test_user_limit_is_a_429_in_the_api_format(seeded, auth, places):
    for i in range(5):
        response = seeded.get(API + "/search", params={"q": f"place {i}"}, headers=auth)
        assert response.status_code == 200
    response = seeded.get(API + "/search", params={"q": "one more"}, headers=auth)
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "RATE_LIMITED"


def test_provider_outage_is_a_503(seeded, auth, places):
    def broken(*args, **kwargs):
        raise PlacesUnavailable("down")

    places.search = broken
    response = seeded.get(API + "/search", params={"q": "pune"}, headers=auth)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "PLACES_UNAVAILABLE"


def test_flight_lookup_includes_the_airport_for_the_map(seeded, auth):
    airport = seeded.get("/api/v1/flights/AI123", headers=auth).json()["airport"]
    assert airport == {"code": "DEMO", "name": "Demo Airport", "lat": 18.5822, "lng": 73.9197}
