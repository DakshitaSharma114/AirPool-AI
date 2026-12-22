"""Passenger accounts. Other modules use these functions, never the users table directly."""
import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import hash_password
from app.modules.passengers import repository
from app.modules.passengers.models import User
from app.modules.passengers.schemas import UserCreate


def get(db: Session, user_id: uuid.UUID) -> User | None:
    return repository.get(db, user_id)


def get_by_email(db: Session, email: str) -> User | None:
    return repository.get_by_email(db, email.strip().lower())


def create(db: Session, data: UserCreate) -> User:
    if repository.get_by_email(db, data.email):
        raise AppError(409, "EMAIL_TAKEN", "An account with this email already exists.")
    user = User(email=data.email, password_hash=hash_password(data.password),
                full_name=data.full_name, phone=data.phone, gender=data.gender)
    try:
        repository.add(db, user)
        db.commit()
    except IntegrityError:  # two sign-ups with the same email at the same moment
        db.rollback()
        raise AppError(409, "EMAIL_TAKEN", "An account with this email already exists.") from None
    return user
