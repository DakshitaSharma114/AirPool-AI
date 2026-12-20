import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from app.core.geo import Point
from app.modules.pricing.service import FareConfig, Rider, allocate_fares

ORIGIN = Point(0.0, 0.0)


def east(km: float) -> Point:
    return Point(0.0, km / 111.195)


def quote(drops: dict[str, float], **kwargs):
    return allocate_fares(ORIGIN, [Rider(name, east(km)) for name, km in drops.items()], **kwargs)


def test_single_rider_pays_the_solo_fare():
    q = quote({"asha": 30})
    assert q.shares_paise["asha"] == q.solo_paise["asha"] == q.total_paise
    assert q.total_paise == pytest.approx(90000, abs=10)  # about ₹900


def test_same_drop_splits_equally_to_within_a_paisa():
    q = quote({"a": 30, "b": 30, "c": 30})
    assert max(q.shares_paise.values()) - min(q.shares_paise.values()) <= 1
    assert sum(q.shares_paise.values()) == q.total_paise
    assert q.viable


def test_early_drop_pays_less_and_everyone_saves():
    q = quote({"asha": 30, "ravi": 30, "meena": 12})
    assert q.shares_paise["meena"] < q.shares_paise["asha"]
    assert all(q.saving_paise(r) >= 0 for r in q.shares_paise)
    assert q.route_order[0] == "meena"


def test_base_fare_is_shared_too():
    q = quote({"a": 30, "b": 30}, config=FareConfig(base_fare_paise=5000, rate_per_km_paise=3000))
    assert q.total_paise == pytest.approx(95000, abs=10)
    assert abs(q.shares_paise["a"] - q.shares_paise["b"]) <= 1


def test_a_group_that_costs_more_than_separate_cabs_is_not_viable():
    # One rider 30 km east, one 29 km north: sharing means a long dogleg, so both would pay
    # more than riding alone. Matching must reject this group.
    riders = [Rider("east", east(30)), Rider("north", Point(29 / 111.195, 0.0))]
    q = allocate_fares(ORIGIN, riders)
    assert not q.viable
    assert set(q.over_solo) == {"east", "north"}


def test_needs_at_least_one_rider():
    with pytest.raises(ValueError):
        allocate_fares(ORIGIN, [])


def test_rider_ids_must_be_unique():
    with pytest.raises(ValueError):
        allocate_fares(ORIGIN, [Rider("a", east(5)), Rider("a", east(9))])


# ---- Properties: these must hold for ANY group of riders ----
points = st.builds(Point, st.floats(-0.3, 0.3), st.floats(-0.3, 0.3))
groups = st.lists(points, min_size=1, max_size=4)


@settings(max_examples=60, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(groups)
def test_property_shares_add_up_exactly_and_are_never_negative(drops):
    riders = [Rider(f"r{i}", p) for i, p in enumerate(drops)]
    q = allocate_fares(ORIGIN, riders)
    assert sum(q.shares_paise.values()) == q.total_paise
    assert all(share >= 0 for share in q.shares_paise.values())


@settings(max_examples=60, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(groups)
def test_property_order_of_riders_does_not_change_shares(drops):
    riders = [Rider(f"r{i}", p) for i, p in enumerate(drops)]
    forward = allocate_fares(ORIGIN, riders)
    backward = allocate_fares(ORIGIN, list(reversed(riders)))
    assert forward.total_paise == backward.total_paise
    for rider in riders:  # rounding may move a single paisa between tied riders
        assert abs(forward.shares_paise[rider.id] - backward.shares_paise[rider.id]) <= 1


@settings(max_examples=60, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(points, st.integers(2, 4))
def test_property_riders_with_the_same_drop_pay_the_same(point, count):
    q = allocate_fares(ORIGIN, [Rider(f"r{i}", point) for i in range(count)])
    assert max(q.shares_paise.values()) - min(q.shares_paise.values()) <= 1
