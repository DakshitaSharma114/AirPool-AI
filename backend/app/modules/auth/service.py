from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import create_access_token, verify_password, waste_time_like_a_login
from app.modules.auth.schemas import LoginIn, TokenOut
from app.modules.passengers import service as passengers
from app.modules.passengers.models import User
from app.modules.passengers.schemas import UserCreate

BAD_LOGIN = AppError(401, "INVALID_CREDENTIALS", "Email or password is incorrect.")


def register(db: Session, data: UserCreate) -> User:
    return passengers.create(db, data)


def login(db: Session, data: LoginIn) -> TokenOut:
    user = passengers.get_by_email(db, data.email)
    if user is None:
        waste_time_like_a_login(data.password)
        raise BAD_LOGIN
    if not verify_password(data.password, user.password_hash):
        raise BAD_LOGIN
    return TokenOut(access_token=create_access_token(str(user.id)))
