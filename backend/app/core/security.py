"""Password hashing and login tokens."""
from datetime import timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.config import settings
from app.core import clock

_hasher = PasswordHasher()
_DUMMY_HASH = _hasher.hash("not-a-real-password")
ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    """Slow, salted hash. The plain password is never stored."""
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def waste_time_like_a_login(password: str) -> None:
    """Called when the email is unknown, so 'no such user' takes as long as 'wrong password'
    and an attacker cannot tell which emails have accounts."""
    verify_password(password, _DUMMY_HASH)


def create_access_token(user_id: str, minutes: int | None = None) -> str:
    now = clock.now()
    lifetime = timedelta(minutes=settings.access_token_minutes if minutes is None else minutes)
    return jwt.encode({"sub": user_id, "iat": now, "exp": now + lifetime},
                      settings.secret_key, algorithm=ALGORITHM)


def read_access_token(token: str) -> str | None:
    """Return the user id inside a valid token, or None if it is forged, damaged or expired."""
    try:
        claims = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return None
    return claims.get("sub")
