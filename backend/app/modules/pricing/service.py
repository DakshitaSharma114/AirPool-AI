"""Fair fare allocation for one shared cab (see docs/fare-allocation.md)."""
from collections.abc import Sequence
from dataclasses import dataclass

from app.core.geo import DistanceFn, Point, best_route, haversine_km
from app.core.money import round_preserving_sum
from app.modules.pricing.shapley import shapley_values


@dataclass(frozen=True)
class FareConfig:
    base_fare_paise: int = 0
    rate_per_km_paise: int = 3000  # sample value: 30 km costs 900 rupees


@dataclass(frozen=True)
class Rider:
    id: str
    drop: Point


@dataclass(frozen=True)
class FareQuote:
    total_paise: int
    shares_paise: dict[str, int]
    solo_paise: dict[str, int]
    route_order: tuple[str, ...]  # rider ids in drop-off order
    method: str = "shapley_v1"

    @property
    def over_solo(self) -> list[str]:
        """Riders who would pay more than riding alone. The group must be rejected if any."""
        return [r for r, share in self.shares_paise.items() if share > self.solo_paise[r]]

    @property
    def viable(self) -> bool:
        return not self.over_solo

    def saving_paise(self, rider_id: str) -> int:
        return self.solo_paise[rider_id] - self.shares_paise[rider_id]


def group_cost_paise(
    origin: Point, drops: Sequence[Point], config: FareConfig, dist: DistanceFn = haversine_km
) -> int:
    """Cost of one cab dropping everyone, by the shortest route. Zero riders cost nothing."""
    if not drops:
        return 0
    _, km = best_route(origin, list(drops), dist)
    return config.base_fare_paise + round(config.rate_per_km_paise * km)


def allocate_fares(
    origin: Point,
    riders: Sequence[Rider],
    config: FareConfig = FareConfig(),  # noqa: B008  (frozen, so safe as a default)
    dist: DistanceFn = haversine_km,
) -> FareQuote:
    """Split the cab's cost with Shapley values, rounded to whole paise that add up exactly."""
    if not riders:
        raise ValueError("at least one rider is needed")
    ids = [r.id for r in riders]
    drops = {r.id: r.drop for r in riders}

    def cost(group: frozenset) -> int:
        return group_cost_paise(origin, [drops[i] for i in sorted(group)], config, dist)

    exact = shapley_values(ids, cost)
    shares = dict(zip(ids, round_preserving_sum([exact[i] for i in ids]), strict=True))
    solo = {i: cost(frozenset([i])) for i in ids}
    order, _ = best_route(origin, [drops[i] for i in ids], dist)
    return FareQuote(
        total_paise=cost(frozenset(ids)),
        shares_paise=shares,
        solo_paise=solo,
        route_order=tuple(ids[i] for i in order),
    )
