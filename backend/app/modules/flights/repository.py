import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.flights.models import Airport, Flight


def next_flight(db: Session, flight_no: str, not_before: datetime) -> Flight | None:
    """The earliest flight with this number that has not landed long ago."""
    return db.scalar(
        select(Flight)
        .where(Flight.flight_no == flight_no, Flight.estimated_arrival >= not_before)
        .order_by(Flight.estimated_arrival)
        .limit(1)
    )


def get_airport(db: Session, airport_id: uuid.UUID) -> Airport | None:
    return db.get(Airport, airport_id)
