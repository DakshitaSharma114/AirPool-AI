"""Distance and route helpers (pure Python, no database).

PostGIS answers "which drops are near each other" inside the database; these helpers work on
small groups in memory (at most 4 to 6 stops), which is what fares and detour checks need.
"""
from collections.abc import Callable
from dataclasses import dataclass
from itertools import permutations
from math import asin, cos, radians, sin, sqrt

EARTH_RADIUS_KM = 6371.0088
MAX_STOPS = 7  # 7! = 5040 orders is still instant; more stops need a smarter solver


@dataclass(frozen=True)
class Point:
    lat: float
    lng: float


DistanceFn = Callable[[Point, Point], float]


def haversine_km(a: Point, b: Point) -> float:
    """Straight-line distance over the Earth's surface in kilometres."""
    d_lat = radians(b.lat - a.lat)
    d_lng = radians(b.lng - a.lng)
    h = sin(d_lat / 2) ** 2 + cos(radians(a.lat)) * cos(radians(b.lat)) * sin(d_lng / 2) ** 2
    return 2 * EARTH_RADIUS_KM * asin(sqrt(h))


def route_length_km(origin: Point, stops: list[Point], dist: DistanceFn = haversine_km) -> float:
    """Length of origin -> stops[0] -> stops[1] -> ... (the cab does not return)."""
    total, here = 0.0, origin
    for stop in stops:
        total += dist(here, stop)
        here = stop
    return total


def best_route(
    origin: Point, stops: list[Point], dist: DistanceFn = haversine_km
) -> tuple[tuple[int, ...], float]:
    """Try every drop order and return (order as indexes into stops, length in km)."""
    if len(stops) > MAX_STOPS:
        raise ValueError(f"at most {MAX_STOPS} stops are supported")
    if not stops:
        return (), 0.0
    best_order, best_km = (), float("inf")
    for order in permutations(range(len(stops))):
        km = route_length_km(origin, [stops[i] for i in order], dist)
        if km < best_km - 1e-9:  # ties keep the first order found, so results are stable
            best_order, best_km = order, km
    return best_order, best_km


def detour_ratios(
    origin: Point, stops: list[Point], dist: DistanceFn = haversine_km
) -> list[float]:
    """For each stop: (km that rider travels in the shared cab) / (km riding alone).

    1.0 means no detour. The matching module rejects groups where anyone is above its limit.
    """
    order, _ = best_route(origin, stops, dist)
    ratios = [1.0] * len(stops)
    travelled, here = 0.0, origin
    for index in order:
        travelled += dist(here, stops[index])
        here = stops[index]
        solo = dist(origin, stops[index])
        ratios[index] = 1.0 if solo == 0 else travelled / solo
    return ratios
