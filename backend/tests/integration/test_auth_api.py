import pytest

from tests.conftest import USER, login_headers, register

pytestmark = pytest.mark.integration
API = "/api/v1/auth"


def test_register_returns_the_user_without_secrets(seeded):
    response = register(seeded)
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "asha@example.com"
    assert body["verification_status"] == "unverified"
    assert "password" not in body and "password_hash" not in body


def test_duplicate_email_is_refused_even_with_different_case(seeded):
    register(seeded)
    response = register(seeded, email="ASHA@example.com")
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EMAIL_TAKEN"


def test_weak_password_gets_a_clear_error_in_the_api_format(seeded):
    response = register(seeded, password="short")
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert "password" in error["message"]


def test_password_is_stored_hashed(seeded, test_engine):
    from sqlalchemy import text
    register(seeded)
    with test_engine.connect() as conn:
        stored = conn.execute(text("SELECT password_hash FROM users")).scalar_one()
    assert stored.startswith("$argon2") and USER["password"] not in stored


def test_login_and_me(seeded):
    register(seeded)
    response = seeded.post(f"{API}/login", json={"email": "Asha@Example.com",
                                                 "password": USER["password"]})
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    me = seeded.get(f"{API}/me", headers=login_headers(seeded))
    assert me.status_code == 200
    assert me.json()["full_name"] == "Asha Rao"


def test_wrong_password_and_unknown_email_look_identical(seeded):
    register(seeded)
    wrong = seeded.post(f"{API}/login", json={"email": USER["email"], "password": "Nope12345"})
    unknown = seeded.post(f"{API}/login",
                          json={"email": "who@example.com", "password": "Nope12345"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert wrong.json()["error"]["code"] == "INVALID_CREDENTIALS"


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer nonsense"},
                                     {"Authorization": "Basic abc"}])
def test_me_needs_a_valid_token(seeded, headers):
    response = seeded.get(f"{API}/me", headers=headers)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "NOT_LOGGED_IN"


def test_token_for_a_deleted_user_is_refused(seeded, test_engine):
    from sqlalchemy import text
    register(seeded)
    headers = login_headers(seeded)
    with test_engine.begin() as conn:
        conn.execute(text("DELETE FROM users"))
    assert seeded.get(f"{API}/me", headers=headers).status_code == 401


def test_unknown_url_uses_the_error_format(seeded):
    response = seeded.get("/api/v1/nothing-here")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"
