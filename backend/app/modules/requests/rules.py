"""Business rules for ride requests, as pure functions that are easy to test."""
from datetime import datetime, timedelta

WALK_MINUTES = 10  # from the gate to the pickup point
BAGGAGE_MINUTES = 20  # extra wait at the belt when there are checked bags


def compute_ready_at(estimated_arrival: datetime, bags: int) -> datetime:
    """When the passenger will actually be at the pickup point (see docs/matching-algorithm.md)."""
    minutes = WALK_MINUTES + (BAGGAGE_MINUTES if bags > 0 else 0)
    return estimated_arrival + timedelta(minutes=minutes)

MIN_DROP_KM = 1.0  # a drop-off at the airport itself is not a ride
MAX_DROP_KM = 150.0  # shared airport rides are for trips to the city and nearby, not long distance


def drop_distance_problem(km: float) -> tuple[str, str] | None:
    """Return (error code, message) if the drop-off is unreasonable, otherwise None."""
    if km < MIN_DROP_KM:
        return ("DROP_TOO_CLOSE",
                "That drop-off is at the airport. Choose where you are going.")
    if km > MAX_DROP_KM:
        return ("DROP_TOO_FAR",
                f"That is too far for a shared ride. The limit is {MAX_DROP_KM:.0f} km "
                "from the airport.")
    return None
