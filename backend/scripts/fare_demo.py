"""Print example fares. Run from the backend folder:  python scripts/fare_demo.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.geo import Point  # noqa: E402
from app.core.money import format_paise  # noqa: E402
from app.modules.pricing.service import Rider, allocate_fares  # noqa: E402

AIRPORT = Point(0.0, 0.0)


def at_km(km: float) -> Point:
    """A point `km` kilometres east of the airport, along the equator."""
    return Point(0.0, km / 111.195)


CASES = {
    "Everyone gets down at 30 km": {"Asha": 30, "Ravi": 30, "Meena": 30},
    "Meena gets down early, at 12 km": {"Asha": 30, "Ravi": 30, "Meena": 12},
}
for title, drops in CASES.items():
    quote = allocate_fares(AIRPORT, [Rider(n, at_km(km)) for n, km in drops.items()])
    print(f"\n{title}: cab total {format_paise(quote.total_paise)}")
    for name in drops:
        print(f"  {name:6} pays {format_paise(quote.shares_paise[name]):>8}"
              f"   (alone: {format_paise(quote.solo_paise[name])})")
    print("  Fair (nobody pays more than alone):", quote.viable)
