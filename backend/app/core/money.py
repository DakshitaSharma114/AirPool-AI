"""Money helpers. All money in the app is whole paise (integers), never floats."""
from collections.abc import Sequence
from fractions import Fraction
from math import floor


def round_preserving_sum(values: Sequence[Fraction]) -> list[int]:
    """Round exact fractions to whole paise so that the results add up to the exact total.

    Largest remainder method: round everything down, then give the leftover paise to the
    values with the biggest fractional parts (ties go to the earlier value).
    """
    total = sum(values, Fraction(0))
    if total.denominator != 1:
        raise ValueError("values must add up to a whole number of paise")
    if any(v < 0 for v in values):
        raise ValueError("values must not be negative")
    rounded = [floor(v) for v in values]
    leftover = int(total) - sum(rounded)
    by_remainder = sorted(range(len(values)), key=lambda i: (-(values[i] - rounded[i]), i))
    for i in by_remainder[:leftover]:
        rounded[i] += 1
    return rounded


def format_paise(paise: int) -> str:
    """12050 -> '₹120.50', 30000 -> '₹300'."""
    rupees, rest = divmod(abs(paise), 100)
    sign = "-" if paise < 0 else ""
    return f"{sign}₹{rupees:,}" if rest == 0 else f"{sign}₹{rupees:,}.{rest:02d}"
