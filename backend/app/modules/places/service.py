"""Address search and reverse lookup, protecting the free shared provider.

Protections: results are cached, all users share one slow lane to the provider, and each user
has a per-minute limit. Queries are never logged: what people search for is personal data.
"""
import uuid

from app.config import settings
from app.core.errors import AppError
from app.core.ratelimit import MinIntervalThrottle, SlidingWindowLimiter, TooBusy, TTLCache
from app.modules.places.provider import PhotonProvider, PlacesUnavailable
from app.modules.places.schemas import PlaceOut

UNAVAILABLE = AppError(
    503, "PLACES_UNAVAILABLE",
    "Address search is busy right now. Try again, or tap the map to place the pin.",
)


class PlacesService:
    def __init__(self, provider, throttle: MinIntervalThrottle, cache: TTLCache,
                 user_limiter: SlidingWindowLimiter):
        self._provider, self._throttle, self._cache, self._limiter = (
            provider, throttle, cache, user_limiter)

    def _check_user(self, user_id: uuid.UUID) -> None:
        if not self._limiter.allow(str(user_id)):
            raise AppError(429, "RATE_LIMITED", "Too many searches. Wait a moment and try again.")

    def _call(self, key, fetch):
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        try:
            self._throttle.wait()
            result = fetch()
        except (TooBusy, PlacesUnavailable):
            raise UNAVAILABLE from None
        self._cache.set(key, result)
        return result

    def search(self, user_id: uuid.UUID, query: str,
               near: tuple[float, float] | None) -> list[PlaceOut]:
        self._check_user(user_id)
        query = " ".join(query.split())
        bias = (round(near[0], 1), round(near[1], 1)) if near else None  # coarse: better caching
        return self._call(("search", query.lower(), bias),
                          lambda: self._provider.search(query, bias))

    def reverse(self, user_id: uuid.UUID, lat: float, lng: float) -> PlaceOut:
        self._check_user(user_id)
        lat, lng = round(lat, 4), round(lng, 4)  # about 10 metres
        place = self._call(("reverse", lat, lng), lambda: self._provider.reverse(lat, lng))
        return place or PlaceOut(label=f"Pinned location ({lat:.4f}, {lng:.4f})", lat=lat, lng=lng)


def build_service() -> PlacesService:
    return PlacesService(
        PhotonProvider(settings.photon_base_url, settings.geocoder_user_agent),
        MinIntervalThrottle(settings.places_min_interval_seconds),
        TTLCache(settings.places_cache_seconds),
        SlidingWindowLimiter(settings.places_user_limit_per_minute, 60),
    )


_service: PlacesService | None = None


def get_places_service() -> PlacesService:
    """FastAPI dependency. One shared instance, so the cache and limits are shared."""
    global _service
    if _service is None:
        _service = build_service()
    return _service
