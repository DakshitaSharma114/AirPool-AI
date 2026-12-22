import httpx
import pytest

from app.core.geo import Point, haversine_km
from app.core.ratelimit import DailyBudget, SlidingWindowLimiter, TTLCache
from app.modules.routing.provider import OrsClient, RoutingUnavailable
from app.modules.routing.service import RoadDistanceService

A, B = Point(18.5822, 73.9197), Point(18.5362, 73.8939)


def client_for(handler) -> OrsClient:
    http = httpx.Client(transport=httpx.MockTransport(handler))
    return OrsClient("https://ors.example/openrouteservice/", "secret-key", http)


def test_sends_the_request_the_way_ors_expects():
    seen = {}

    def handler(request: httpx.Request):
        seen["url"], seen["auth"] = str(request.url), request.headers["authorization"]
        seen["body"] = request.read().decode()
        return httpx.Response(200, json={"routes": [{"summary": {"distance": 12345.6}}]})

    assert client_for(handler).route_km(A, B) == pytest.approx(12.3456)
    assert seen["url"] == "https://ors.example/openrouteservice/v2/directions/driving-car"
    assert seen["auth"] == "secret-key"  # the raw key, not "Bearer ..."
    assert '"coordinates":[[73.9197,18.5822],[73.8939,18.5362]]' in seen["body"].replace(" ", "")


def test_understands_the_geojson_reply_too():
    reply = {"features": [{"properties": {"summary": {"distance": 5000, "duration": 600}}}]}
    assert client_for(lambda r: httpx.Response(200, json=reply)).route_km(A, B) == 5.0


@pytest.mark.parametrize("response", [
    httpx.Response(401, json={"error": "bad key"}), httpx.Response(403),
    httpx.Response(404, json={"error": {"code": 2010}}), httpx.Response(429), httpx.Response(500),
    httpx.Response(200, text="<html>not json</html>"), httpx.Response(200, json={}),
    httpx.Response(200, json={"routes": []}), httpx.Response(200, json={"routes": [{}]}),
    httpx.Response(200, json={"routes": [{"summary": {"distance": "far"}}]}),
])
def test_every_kind_of_failure_becomes_one_exception(response):
    with pytest.raises(RoutingUnavailable):
        client_for(lambda r: response).route_km(A, B)


def test_network_failure_becomes_routing_unavailable():
    def handler(request):
        raise httpx.ConnectError("offline")

    with pytest.raises(RoutingUnavailable):
        client_for(handler).route_km(A, B)


class FakeProvider:
    def __init__(self, km=12.0, fail=False):
        self.calls, self.km, self.fail = 0, km, fail

    def route_km(self, a, b):
        self.calls += 1
        if self.fail:
            raise RoutingUnavailable("down")
        return self.km


class Clock:
    now = 1000.0

    def __call__(self):
        return self.now


def make(provider, per_minute=40, daily=100, clock=None):
    return RoadDistanceService(provider, TTLCache(3600), SlidingWindowLimiter(per_minute, 60),
                               DailyBudget(daily, today=lambda: "day-1"), 1.3, clock or Clock())


def test_uses_the_real_route_and_says_so():
    result = make(FakeProvider(12.0)).distance(A, B)
    assert (result.km, result.source) == (12.0, "road")


def test_same_trip_is_answered_from_the_cache():
    provider = FakeProvider()
    service = make(provider)
    service.distance(A, B)
    service.distance(Point(18.58220001, 73.91970001), B)  # a few centimetres away: same trip
    assert provider.calls == 1


def test_without_a_provider_it_estimates_and_says_so():
    result = make(None).distance(A, B)
    assert result.source == "estimate"
    assert result.km == pytest.approx(haversine_km(A, B) * 1.3, abs=0.01)


def test_provider_failure_falls_back_to_the_estimate_and_is_not_cached():
    provider = FakeProvider(fail=True)
    service = make(provider)
    assert service.distance(A, B).source == "estimate"
    provider.fail = False
    assert service.distance(A, B).source == "road"  # the next request tries again


def test_stops_calling_a_broken_provider_for_a_while():
    clock, provider = Clock(), FakeProvider(fail=True)
    service = make(provider, clock=clock)
    for i in range(6):
        service.distance(Point(18.5 + i / 100, 73.9), B)
    assert provider.calls == 3  # then paused: no slow failing calls on every request
    clock.now += 61
    service.distance(Point(18.9, 73.9), B)
    assert provider.calls == 4  # tries again after the pause


def test_daily_budget_is_respected():
    provider = FakeProvider()
    service = make(provider, daily=2)
    results = [service.distance(Point(18.5 + i / 100, 73.9), B).source for i in range(4)]
    assert results == ["road", "road", "estimate", "estimate"]
    assert provider.calls == 2


def test_per_minute_limit_is_respected():
    provider = FakeProvider()
    service = make(provider, per_minute=1)
    first = service.distance(Point(18.50, 73.9), B)
    second = service.distance(Point(18.51, 73.9), B)
    assert (first.source, second.source) == ("road", "estimate")


def test_daily_budget_resets_on_a_new_day():
    day = {"value": "day-1"}
    budget = DailyBudget(1, today=lambda: day["value"])
    assert budget.try_use() and not budget.try_use()
    day["value"] = "day-2"
    assert budget.try_use()
