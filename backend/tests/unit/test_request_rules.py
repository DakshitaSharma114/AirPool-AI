from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError

from app.modules.passengers.schemas import UserCreate
from app.modules.requests.rules import compute_ready_at, drop_distance_problem
from app.modules.requests.schemas import RideRequestCreate

LANDING = datetime(2026, 12, 20, 15, 0, tzinfo=UTC)


def test_ready_time_without_bags_is_landing_plus_walking():
    assert compute_ready_at(LANDING, 0) == LANDING + timedelta(minutes=10)


def test_checked_bags_add_baggage_wait():
    assert compute_ready_at(LANDING, 2) == LANDING + timedelta(minutes=30)


REQUEST = {"flight_no": "ai 123", "drop_label": " City centre ", "drop_lat": 18.52,
           "drop_lng": 73.86, "bags": 1, "max_wait_minutes": 20}


def test_request_is_cleaned_up():
    request = RideRequestCreate(**REQUEST)
    assert request.flight_no == "AI123"
    assert request.drop_label == "City centre"
    assert request.women_only is False


@pytest.mark.parametrize("change", [
    {"bags": 5}, {"bags": -1}, {"max_wait_minutes": 4}, {"max_wait_minutes": 61},
    {"drop_lat": 91}, {"drop_lng": 181}, {"flight_no": "A"}, {"flight_no": "ABC12345"},
    {"drop_label": "   "},
])
def test_bad_requests_are_refused(change):
    with pytest.raises(ValidationError):
        RideRequestCreate(**{**REQUEST, **change})


USER = {"full_name": "Asha Rao", "email": "  Asha@Example.com ", "phone": "98765 43210",
        "gender": "female", "password": "Secret123"}


def test_user_is_cleaned_up():
    user = UserCreate(**USER)
    assert user.email == "asha@example.com"
    assert user.phone == "9876543210"


@pytest.mark.parametrize("change", [
    {"password": "short1"}, {"password": "onlyletters"}, {"password": "12345678"},
    {"phone": "12345"}, {"phone": "5876543210"}, {"gender": "robot"}, {"full_name": "A"},
    {"email": "not-an-email"},
])
def test_bad_users_are_refused(change):
    with pytest.raises(ValidationError):
        UserCreate(**{**USER, **change})


@pytest.mark.parametrize(("km", "code"), [(0.0, "DROP_TOO_CLOSE"), (0.99, "DROP_TOO_CLOSE"),
                                          (150.1, "DROP_TOO_FAR"), (900, "DROP_TOO_FAR")])
def test_unreasonable_drop_distances_are_refused(km, code):
    assert drop_distance_problem(km)[0] == code


@pytest.mark.parametrize("km", [1.0, 5, 40, 150])
def test_reasonable_drop_distances_are_accepted(km):
    assert drop_distance_problem(km) is None
