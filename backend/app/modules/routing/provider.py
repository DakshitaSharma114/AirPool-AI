"""OpenRouteService client (free plan). Only this file knows ORS's request and response shape.

Docs: https://openrouteservice.org/dev/#/api-docs . The address is a setting (ORS_BASE_URL)
because it has moved before. Run `python scripts/check_routing.py` to test a real call.
"""
import httpx

from app.core.geo import Point


class RoutingUnavailable(Exception):
    """No route could be obtained: no key, quota used up, provider down, or no road nearby."""


class OrsClient:
    def __init__(self, base_url: str, api_key: str, client: httpx.Client | None = None,
                 timeout: float = 8.0):
        self._url = base_url.rstrip("/") + "/v2/directions/driving-car"
        self._client = client or httpx.Client(timeout=timeout)
        self._headers = {"Authorization": api_key, "Accept": "application/json"}  # raw key

    def route_km(self, origin: Point, destination: Point) -> float:
        body = {
            # ORS wants longitude first, then latitude
            "coordinates": [[origin.lng, origin.lat], [destination.lng, destination.lat]],
            "radiuses": [1000, 1000],  # snap to a road within 1 km, or give up
        }
        try:
            response = self._client.post(self._url, json=body, headers=self._headers)
            response.raise_for_status()
            data = response.json()
            # The plain JSON format has routes[0].summary; the GeoJSON format has
            # features[0].properties.summary. Accept both.
            route = (data.get("routes") or [None])[0]
            summary = route["summary"] if route else data["features"][0]["properties"]["summary"]
            metres = float(summary["distance"])
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError, AttributeError) as e:
            raise RoutingUnavailable(f"{type(e).__name__}: {e}") from e
        if metres < 0:
            raise RoutingUnavailable("negative distance")
        return metres / 1000
