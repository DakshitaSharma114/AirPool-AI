from app.core.geo import Point
from app.modules.advisor.service import advise_rider
from app.modules.pricing.service import Rider

ORIGIN = Point(0.0, 0.0)


def east(km: float) -> Point:
    return Point(0.0, km / 111.195)


def test_a_lone_rider_is_advised_to_wait_for_a_busy_airport():
    advice = advise_rider("you", ORIGIN, [Rider("you", east(30))], Rider("extra", east(30)),
                          rate_per_min=0.2, max_wait_minutes=20)
    assert advice.decision == "wait"
    assert 44000 <= advice.saving_if_joined_paise <= 46000  # a second rider halves about ₹900


def test_a_lone_rider_is_advised_to_go_when_the_airport_is_quiet():
    advice = advise_rider("you", ORIGIN, [Rider("you", east(30))], Rider("extra", east(30)),
                          rate_per_min=0.001, max_wait_minutes=20)
    assert advice.decision == "go"


def test_no_saving_when_the_extra_rider_would_make_the_group_unfair():
    far_north = Rider("extra", Point(29 / 111.195, 0.0))
    advice = advise_rider("you", ORIGIN, [Rider("you", east(30))], far_north,
                          rate_per_min=1.0, max_wait_minutes=20)
    assert advice.decision == "go"
    assert advice.saving_if_joined_paise == 0


def test_a_full_looking_group_still_gets_advice():
    riders = [Rider("you", east(30)), Rider("asha", east(30))]
    advice = advise_rider("you", ORIGIN, riders, Rider("extra", east(30)),
                          rate_per_min=0.2, max_wait_minutes=20)
    assert advice.saving_if_joined_paise > 0  # three riders pay less each than two
