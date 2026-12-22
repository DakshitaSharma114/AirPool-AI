"""Road distance between two points, protecting the free quota and never failing a request.

Order of attempts: cache -> routing provider -> straight-line estimate. The answer always says
which one it was, so fares can be explained honestly.
"""
import time
from collections.abc import Callable
from dataclasses import dataclass

from app.config import settings
from app.core.geo import Point, haversine_km
from app.core.ratelimit import DailyBudget, SlidingWindowLimiter, TTLCache
from app.modules.routing.provider import OrsClient, RoutingUnavailable

WEEK = 7 * 24 * 3600
FAILURES_BEFORE_PAUSE = 3  # then stop calling the provider for a while instead of waiting each time
PAUSE_SECONDS = 60


@dataclass(frozen=True)
class RoadDistance:
    km: float
    source: str  # "road" (a real route) or "estimate" (straight line times a road factor)


class RoadDistanceService:
    def __init__(self, provider: OrsClient | None, cache: TTLCache,
                 limiter: SlidingWindowLimiter, budget: DailyBudget, road_factor: float = 1.3,
                 clock: Callable[[], float] = time.monotonic):
        self._provider, self._cache, self._limiter = provider, cache, limiter
        self._budget, self._factor, self._clock = budget, road_factor, clock
        self._failures, self._paused_until = 0, 0.0

    def estimate(self, a: Point, b: Point) -> RoadDistance:
        return RoadDistance(round(haversine_km(a, b) * self._factor, 2), "estimate")

    def distance(self, a: Point, b: Point) -> RoadDistance:
        key = (round(a.lat, 4), round(a.lng, 4), round(b.lat, 4), round(b.lng, 4))  # about 10 m
        cached = self._cache.get(key)
        if cached:
            return cached
        if self._provider is None or self._clock() < self._paused_until:
            return self.estimate(a, b)
        # Spend quota only if both the per-minute and the daily allowance say yes.
        if not self._limiter.allow("ors") or not self._budget.try_use():
            return self.estimate(a, b)
        try:
            result = RoadDistance(round(self._provider.route_km(a, b), 2), "road")
        except RoutingUnavailable:
            self._failures += 1
            if self._failures >= FAILURES_BEFORE_PAUSE:
                self._paused_until = self._clock() + PAUSE_SECONDS
                self._failures = 0
            return self.estimate(a, b)
        self._failures = 0
        self._cache.set(key, result)
        return result


def build_service() -> RoadDistanceService:
    provider = (OrsClient(settings.ors_base_url, settings.ors_api_key)
                if settings.ors_api_key else None)
    return RoadDistanceService(
        provider, TTLCache(WEEK, 5000),
        SlidingWindowLimiter(settings.ors_per_minute_limit, 60),
        DailyBudget(settings.ors_daily_limit), settings.road_factor,
    )


_service: RoadDistanceService | None = None


def get_road_service() -> RoadDistanceService:
    """One shared instance, so the cache, limits and daily budget are shared by all requests."""
    global _service
    if _service is None:
        _service = build_service()
    return _service
