"""Create a demo airport and flights, so the API has something to look up.

Run from the backend folder (after `alembic upgrade head`):  python scripts/seed_demo.py
Safe to run again: it refreshes the demo flights so their times are always in the near future.
"""
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import delete, select  # noqa: E402

from app.core import clock  # noqa: E402
from app.db import SessionLocal  # noqa: E402
from app.modules.flights.models import Airport, Flight  # noqa: E402
from app.modules.requests.models import RideRequest  # noqa: E402

# flight number, airline, terminal, minutes from now until landing, delay in minutes
DEMO_FLIGHTS = [
    ("AI123", "Demo Air", "T1", 40, 0),
    ("6E204", "Demo Jet", "T2", 30, 25),
    ("UK881", "Demo Wings", "T1", 55, 0),
]


def seed(db) -> None:
    airport = db.scalar(select(Airport).where(Airport.code == "DEMO"))
    if airport is None:
        airport = Airport(code="DEMO", name="Demo Airport", lat=18.5822, lng=73.9197)
        db.add(airport)
        db.flush()

    # Replace old demo flights, except ones that ride requests already point to.
    used = select(RideRequest.flight_id)
    numbers = [flight[0] for flight in DEMO_FLIGHTS]
    db.execute(delete(Flight).where(Flight.flight_no.in_(numbers), Flight.id.not_in(used)))

    now = clock.now().replace(second=0, microsecond=0)
    for number, airline, terminal, minutes, delay in DEMO_FLIGHTS:
        scheduled = now + timedelta(minutes=minutes)
        db.add(Flight(
            flight_no=number, airline=airline, airport_id=airport.id, terminal=terminal,
            scheduled_arrival=scheduled,
            estimated_arrival=scheduled + timedelta(minutes=delay),
            status="delayed" if delay else "scheduled",
        ))
    db.commit()


if __name__ == "__main__":
    with SessionLocal() as session:
        seed(session)
    print("Demo airport and flights created: AI123, 6E204 (delayed 25 min), UK881")
