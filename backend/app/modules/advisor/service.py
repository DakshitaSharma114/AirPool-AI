"""Wait-or-go advice for one rider, using the pricing module to value an extra rider."""
from collections.abc import Sequence

from app.core.geo import DistanceFn, Point, haversine_km
from app.modules.advisor.maths import Advice, recommend_wait_or_go
from app.modules.pricing.service import FareConfig, Rider, allocate_fares


def advise_rider(
    rider_id: str,
    origin: Point,
    riders: Sequence[Rider],
    typical_extra: Rider,
    rate_per_min: float,
    max_wait_minutes: int,
    value_of_time_paise_per_min: int = 500,
    config: FareConfig = FareConfig(),  # noqa: B008
    dist: DistanceFn = haversine_km,
) -> Advice:
    """How much would a typical extra rider save this rider, and is waiting for one worth it?"""
    current = allocate_fares(origin, riders, config, dist)
    if rider_id not in current.shares_paise:
        raise ValueError("rider_id is not in this group")
    bigger = allocate_fares(origin, [*riders, typical_extra], config, dist)
    # If the bigger group would be unfair to someone, matching would reject it: no saving.
    saving = current.shares_paise[rider_id] - bigger.shares_paise[rider_id] if bigger.viable else 0
    return recommend_wait_or_go(saving, rate_per_min, max_wait_minutes, value_of_time_paise_per_min)
