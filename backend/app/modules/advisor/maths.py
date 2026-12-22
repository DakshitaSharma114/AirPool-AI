"""Wait-or-go maths (see docs/fare-allocation.md, section 6). Pure functions, no database."""
from dataclasses import dataclass
from math import exp

from app.core.money import format_paise


@dataclass(frozen=True)
class Advice:
    decision: str  # "wait" or "go"
    wait_minutes: int
    probability: float  # chance another rider arrives within wait_minutes
    expected_saving_paise: int
    cost_of_waiting_paise: int
    saving_if_joined_paise: int
    reason: str


def arrival_probability(rate_per_min: float, minutes: float) -> float:
    """Chance at least one rider arrives in `minutes`, if riders arrive at random at an
    average of `rate_per_min` per minute (a Poisson process: a simplification)."""
    if rate_per_min < 0 or minutes < 0:
        raise ValueError("rate and minutes must not be negative")
    return 1 - exp(-rate_per_min * minutes)


def recommend_wait_or_go(
    saving_if_joined_paise: int,
    rate_per_min: float,
    max_wait_minutes: int,
    value_of_time_paise_per_min: int = 500,
) -> Advice:
    """Pick the wait (1 to max_wait minutes) with the best expected benefit, or say go."""
    saving = max(0, saving_if_joined_paise)
    best_minutes, best_net = 0, 0.0
    for minutes in range(1, max_wait_minutes + 1):
        gain = arrival_probability(rate_per_min, minutes) * saving
        net = gain - minutes * value_of_time_paise_per_min
        if net > best_net + 1e-9:  # a strictly better wait; ties prefer the shorter wait
            best_minutes, best_net = minutes, net

    if best_minutes == 0:
        if max_wait_minutes <= 0:
            why = "You chose not to wait."
        elif saving == 0:
            why = "Another rider would not lower your fare."
        else:
            why = (f"Another rider could save you {format_paise(saving)}, but is unlikely to "
                   f"arrive soon enough to be worth your time.")
        return Advice("go", 0, 0.0, 0, 0, saving, why)

    probability = arrival_probability(rate_per_min, best_minutes)
    expected = round(probability * saving)
    cost = best_minutes * value_of_time_paise_per_min
    why = (f"Waiting {best_minutes} minutes has about a {round(probability * 100)}% chance of "
           f"another rider joining, which would save you {format_paise(saving)}. "
           f"Waiting costs about {format_paise(cost)} of your time.")
    return Advice("wait", best_minutes, probability, expected, cost, saving, why)
