"""Ride requests: a passenger asking for a shared cab from the airport."""
import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.geo import Point, haversine_km
from app.modules.flights import service as flights
from app.modules.passengers.models import User
from app.modules.pricing.service import FareConfig, group_cost_paise
from app.modules.requests import repository, rules
from app.modules.requests.models import RideRequest
from app.modules.requests.schemas import RideRequestCreate
from app.modules.routing.service import RoadDistanceService

DUPLICATE = (
    "DUPLICATE_REQUEST",
    "You already have an active request for this flight. Cancel it first to make a new one.",
)


def create(db: Session, user: User, data: RideRequestCreate,
           roads: RoadDistanceService) -> RideRequest:
    flight = flights.find_flight(db, data.flight_no)
    if data.women_only and user.gender != "female":
        raise AppError(403, "WOMEN_ONLY_NOT_ALLOWED",
                       "Women-only groups are open to riders whose profile gender is female.")
    if repository.has_active(db, user.id, flight.id):
        raise AppError(409, *DUPLICATE)

    airport = flights.get_airport(db, flight.airport_id)
    origin, drop = Point(airport.lat, airport.lng), Point(data.drop_lat, data.drop_lng)
    problem = rules.drop_distance_problem(haversine_km(origin, drop))
    if problem:
        raise AppError(422, *problem)
    road = roads.distance(origin, drop)  # the fare is based on road distance when we have it
    solo_fare = group_cost_paise(origin, [drop], FareConfig(), dist=lambda a, b: road.km)
    request = RideRequest(
        user_id=user.id, flight_id=flight.id, airport_id=airport.id, flight_no=flight.flight_no,
        terminal=flight.terminal, drop_label=data.drop_label, drop_lat=data.drop_lat,
        drop_lng=data.drop_lng,
        ready_at=rules.compute_ready_at(flight.estimated_arrival, data.bags),
        max_wait_minutes=data.max_wait_minutes, bags=data.bags, women_only=data.women_only,
        solo_fare_paise=solo_fare, drop_distance_km=road.km, distance_source=road.source,
    )
    try:
        repository.add(db, request)
        db.commit()
    except IntegrityError:  # the database's one-active-request rule caught a double click
        db.rollback()
        raise AppError(409, *DUPLICATE) from None
    return request


def get(db: Session, user: User, request_id: uuid.UUID) -> RideRequest:
    request = repository.get_for_user(db, request_id, user.id)
    if request is None:  # also hides other people's requests
        raise AppError(404, "REQUEST_NOT_FOUND", "We could not find that request.")
    return request


def list_mine(db: Session, user: User) -> list[RideRequest]:
    return repository.list_for_user(db, user.id)


def cancel(db: Session, user: User, request_id: uuid.UUID) -> RideRequest:
    request = get(db, user, request_id)
    if request.status != "pending":
        raise AppError(409, "NOT_CANCELLABLE", "This request can no longer be cancelled here.")
    request.status = "cancelled"
    db.commit()
    return request
