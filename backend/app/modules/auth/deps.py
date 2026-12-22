"""Dependency that other routers use to require a logged-in user."""
import uuid
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.errors import AppError
from app.core.security import read_access_token
from app.db import DbSession
from app.modules.passengers import service as passengers
from app.modules.passengers.models import User

_bearer = HTTPBearer(auto_error=False)
Credentials = Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]


def current_user(credentials: Credentials, db: DbSession) -> User:
    if credentials is None:
        raise AppError(401, "NOT_LOGGED_IN", "Please log in.")
    user_id = read_access_token(credentials.credentials)
    try:
        user = passengers.get(db, uuid.UUID(user_id)) if user_id else None
    except ValueError:
        user = None
    if user is None:
        raise AppError(401, "NOT_LOGGED_IN", "Please log in again.")
    return user


CurrentUser = Annotated[User, Depends(current_user)]
