import uuid

import httpx
import pytest

from app.core.errors import AppError
from app.core.ratelimit import MinIntervalThrottle, SlidingWindowLimiter, TTLCache
from app.modules.places.provider import PhotonProvider, PlacesUnavailable, feature_to_place
from app.modules.places.service import PlacesService

FEATURE = {
    "geometry": {"type": "Point", "coordinates": [73.8939, 18.5362]},
    "properties": {"name": "Koregaon Park", "district": "Pune", "city": "Pune",
                   "state": "Maharashtra", "country": "India"},
}


def test_feature_becomes_a_readable_place_without_repeats():
    place = feature_to_place(FEATURE)
    assert place.label == "Koregaon Park, Pune, Maharashtra, India"
    assert (place.lat, place.lng) == (18.5362, 73.8939)  # Photon sends [lng, lat]


def test_street_address_is_assembled():
    feature = {"geometry": {"coordinates": [73.9, 18.5]},
               "properties": {"housenumber": "12", "street": "MG Road", "city": "Pune"}}
    assert feature_to_place(feature).label == "12 MG Road, Pune"


@pytest.mark.parametrize("feature", [
    {}, {"geometry": {}}, {"geometry": {"coordinates": [73.9]}},
    {"geometry": {"coordinates": [999, 18.5]}}, {"geometry": {"coordinates": [73.9, 95]}},
])
def test_unusable_results_are_skipped(feature):
    assert feature_to_place(feature) is None


def provider_with(handler):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return PhotonProvider("https://photon.example", "TestAgent/1.0", client)


def test_search_sends_the_right_request_and_identifies_itself():
    seen = {}

    def handler(request: httpx.Request):
        seen["url"], seen["agent"] = request.url, request.headers["user-agent"]
        return httpx.Response(200, json={"features": [FEATURE, {"geometry": {}}]})

    places = provider_with(handler).search("koregaon", near=(18.6, 73.9))
    assert len(places) == 1  # the unusable result was dropped
    assert seen["agent"] == "TestAgent/1.0"
    assert seen["url"].path == "/api"
    assert dict(seen["url"].params) == {"q": "koregaon", "limit": "5", "lang": "en",
                                        "lat": "18.6", "lon": "73.9"}


def test_reverse_with_no_result_returns_none():
    provider = provider_with(lambda r: httpx.Response(200, json={"features": []}))
    assert provider.reverse(18.5, 73.9) is None


@pytest.mark.parametrize("response", [
    httpx.Response(429), httpx.Response(500), httpx.Response(200, text="not json"),
    httpx.Response(200, json=["unexpected"]),
])
def test_provider_problems_become_one_clear_exception(response):
    with pytest.raises(PlacesUnavailable):
        provider_with(lambda r: response).search("pune")


def test_network_failure_becomes_places_unavailable():
    def handler(request):
        raise httpx.ConnectError("no network")

    with pytest.raises(PlacesUnavailable):
        provider_with(handler).search("pune")


class FakeProvider:
    def __init__(self, fail=False):
        self.calls, self.fail = 0, fail

    def search(self, query, near=None, limit=5):
        self.calls += 1
        if self.fail:
            raise PlacesUnavailable("down")
        return [feature_to_place(FEATURE)]

    def reverse(self, lat, lng):
        self.calls += 1
        return None  # nothing known at this point


def service(provider, limit=30):
    return PlacesService(provider, MinIntervalThrottle(0, sleep=lambda s: None), TTLCache(60),
                         SlidingWindowLimiter(limit, 60))


USER = uuid.uuid4()


def test_repeated_searches_hit_the_provider_once():
    provider = FakeProvider()
    s = service(provider)
    s.search(USER, "Koregaon  Park", (18.55, 73.9))
    s.search(USER, "koregaon park", (18.58, 73.92))  # same words, nearly the same place
    assert provider.calls == 1


def test_provider_outage_is_a_503_with_a_helpful_message():
    with pytest.raises(AppError) as error:
        service(FakeProvider(fail=True)).search(USER, "pune", None)
    assert error.value.status_code == 503 and "pin" in error.value.message


def test_failures_are_not_cached():
    provider = FakeProvider(fail=True)
    s = service(provider)
    for _ in range(2):
        with pytest.raises(AppError):
            s.search(USER, "pune", None)
    assert provider.calls == 2


def test_user_limit_returns_429():
    s = service(FakeProvider(), limit=2)
    s.search(USER, "aaa", None)
    s.search(USER, "bbb", None)
    with pytest.raises(AppError) as error:
        s.search(USER, "ccc", None)
    assert error.value.status_code == 429


def test_reverse_falls_back_to_the_coordinates():
    place = service(FakeProvider()).reverse(USER, 18.52, 73.86)
    assert place.label == "Pinned location (18.5200, 73.8600)"
