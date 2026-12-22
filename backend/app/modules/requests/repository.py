import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.requests.models import RideRequest


def add(db: Session, request: RideRequest) -> RideRequest:
    db.add(request)
    db.flush()
    return request


def get_for_user(db: Session, request_id: uuid.UUID, user_id: uuid.UUID) -> RideRequest | None:
    return db.scalar(select(RideRequest).where(RideRequest.id == request_id,
                                               RideRequest.user_id == user_id))


def list_for_user(db: Session, user_id: uuid.UUID) -> list[RideRequest]:
    return list(db.scalars(select(RideRequest).where(RideRequest.user_id == user_id)
                           .order_by(RideRequest.created_at.desc())))


def has_active(db: Session, user_id: uuid.UUID, flight_id: uuid.UUID) -> bool:
    return db.scalar(select(RideRequest.id).where(
        RideRequest.user_id == user_id, RideRequest.flight_id == flight_id,
        RideRequest.status.in_(["pending", "matched"])).limit(1)) is not None
