"""Flights (simulated data for now). Other modules use these functions, never the tables."""
import uuid
from datetime import timedelta

from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import AppError
from app.modules.flights import repository
from app.modules.flights.models import Airport, Flight
from app.modules.flights.schemas import AirportOut, FlightOut

LANDED_GRACE = timedelta(hours=3)  # still bookable for a while after landing


def find_flight(db: Session, flight_no: str) -> Flight:
    flight = repository.next_flight(db, flight_no.strip().upper(), clock.now() - LANDED_GRACE)
    if flight is None:
        raise AppError(404, "FLIGHT_NOT_FOUND", "We could not find that flight.")
    return flight


def get_airport(db: Session, airport_id: uuid.UUID) -> Airport:
    airport = repository.get_airport(db, airport_id)
    if airport is None:
        raise AppError(404, "AIRPORT_NOT_FOUND", "Airport not found.")
    return airport


def to_out(flight: Flight, airport: Airport) -> FlightOut:
    delay = round((flight.estimated_arrival - flight.scheduled_arrival).total_seconds() / 60)
    return FlightOut(
        flight_no=flight.flight_no, airline=flight.airline, terminal=flight.terminal,
        scheduled_arrival=flight.scheduled_arrival, estimated_arrival=flight.estimated_arrival,
        status=flight.status, delay_minutes=max(0, delay),
        airport=AirportOut(code=airport.code, name=airport.name, lat=airport.lat, lng=airport.lng),
    )
