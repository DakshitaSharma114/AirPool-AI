from fractions import Fraction

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.modules.pricing.shapley import shapley_values


def road_cost(kms: dict[str, int]):
    """Riders on one straight road: the cab only drives as far as the farthest rider (₹30/km)."""
    return lambda group: 3000 * max((kms[p] for p in group), default=0)


def test_same_drop_splits_equally():
    kms = {"a": 30, "b": 30, "c": 30}
    shares = shapley_values(list(kms), road_cost(kms))
    assert shares == {"a": 30000, "b": 30000, "c": 30000}


def test_early_drop_pays_less():
    kms = {"asha": 30, "ravi": 30, "meena": 12}
    shares = shapley_values(list(kms), road_cost(kms))
    assert shares == {"asha": 39000, "ravi": 39000, "meena": 12000}


def test_single_rider_pays_the_whole_fare():
    assert shapley_values(["a"], road_cost({"a": 20})) == {"a": 60000}


def test_shares_are_exact_fractions():
    kms = {"a": 10, "b": 20, "c": 30}
    shares = shapley_values(list(kms), road_cost(kms))
    assert all(isinstance(v, Fraction) for v in shares.values())
    assert sum(shares.values()) == 90000


def test_too_many_players_are_refused():
    with pytest.raises(ValueError):
        shapley_values(list("abcdefg"), lambda g: len(g))


def test_duplicate_players_are_refused():
    with pytest.raises(ValueError):
        shapley_values(["a", "a"], lambda g: len(g))


@given(st.dictionaries(st.sampled_from("abcdef"), st.integers(1, 60), min_size=1, max_size=5))
def test_on_a_road_shares_add_up_and_never_exceed_solo(kms):
    cost = road_cost(kms)
    shares = shapley_values(list(kms), cost)
    assert sum(shares.values()) == cost(frozenset(kms))
    assert all(0 <= shares[p] <= 3000 * kms[p] for p in kms)
