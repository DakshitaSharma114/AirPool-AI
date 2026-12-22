import time

import jwt

from app.config import settings
from app.core.security import (
    ALGORITHM,
    create_access_token,
    hash_password,
    read_access_token,
    verify_password,
)


def test_password_roundtrip_and_salting():
    hashed = hash_password("Secret123")
    assert hashed != "Secret123"
    assert verify_password("Secret123", hashed)
    assert not verify_password("wrong", hashed)
    assert hash_password("Secret123") != hashed  # a fresh random salt each time


def test_garbage_hash_is_rejected_not_crashed():
    assert not verify_password("Secret123", "not-a-hash")


def test_token_roundtrip():
    assert read_access_token(create_access_token("user-1")) == "user-1"


def test_expired_token_is_rejected():
    token = create_access_token("user-1", minutes=-1)
    assert read_access_token(token) is None


def test_token_signed_with_another_key_is_rejected():
    other_key = "a-completely-different-secret-key-0123456789"
    forged = jwt.encode({"sub": "user-1", "exp": time.time() + 600}, other_key, algorithm=ALGORITHM)
    assert read_access_token(forged) is None


def test_tampered_token_is_rejected():
    token = create_access_token("user-1")
    assert read_access_token(token[:-2] + "xx") is None


def test_token_with_no_signature_is_rejected():
    unsigned = jwt.encode({"sub": "user-1"}, "", algorithm="none")
    assert read_access_token(unsigned) is None


def test_secret_key_is_set():
    assert len(settings.secret_key) > 10
