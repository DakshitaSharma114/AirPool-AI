"""Photon client (https://photon.komoot.io): free OpenStreetMap search, as-you-type friendly.

Fair use applies to the public server: the service in service.py caches and throttles calls.
To change provider later (a paid geocoder, or your own Photon server), only this file and the
PHOTON_BASE_URL setting need to change.
"""
import httpx

from app.modules.places.schemas import PlaceOut


class PlacesUnavailable(Exception):
    """The geocoding provider is down, busy or returned something unusable."""


def feature_to_place(feature: dict) -> PlaceOut | None:
    """Turn one Photon (GeoJSON) result into a PlaceOut, or None if it has no usable point."""
    coords = (feature.get("geometry") or {}).get("coordinates")
    if not isinstance(coords, list) or len(coords) < 2:
        return None
    lng, lat = coords[0], coords[1]
    if not (-180 <= lng <= 180 and -90 <= lat <= 90):
        return None
    props = feature.get("properties") or {}
    street = " ".join(p for p in (props.get("housenumber"), props.get("street")) if p)
    parts = [props.get("name"), street, props.get("district"), props.get("city"),
             props.get("state"), props.get("country")]
    label = ", ".join(dict.fromkeys(p for p in parts if p))  # drop empties and repeats
    return PlaceOut(label=label or f"{lat:.5f}, {lng:.5f}", lat=lat, lng=lng)


class PhotonProvider:
    def __init__(self, base_url: str, user_agent: str, client: httpx.Client | None = None,
                 timeout: float = 5.0):
        self._base = base_url.rstrip("/")
        self._client = client or httpx.Client(timeout=timeout)
        self._headers = {"User-Agent": user_agent, "Accept": "application/json"}

    def _get(self, path: str, params: dict) -> list[dict]:
        try:
            response = self._client.get(self._base + path, params=params, headers=self._headers)
            response.raise_for_status()
            return response.json().get("features", [])
        except (httpx.HTTPError, ValueError, AttributeError) as error:
            raise PlacesUnavailable(str(error)) from error

    def search(self, query: str, near: tuple[float, float] | None = None,
               limit: int = 5) -> list[PlaceOut]:
        params: dict = {"q": query, "limit": limit, "lang": "en"}
        if near:  # prefer results close to this point (Photon: lat and lon)
            params["lat"], params["lon"] = near
        places = (feature_to_place(f) for f in self._get("/api", params))
        return [p for p in places if p is not None]

    def reverse(self, lat: float, lng: float) -> PlaceOut | None:
        features = self._get("/reverse", {"lat": lat, "lon": lng, "limit": 1, "lang": "en"})
        return feature_to_place(features[0]) if features else None
