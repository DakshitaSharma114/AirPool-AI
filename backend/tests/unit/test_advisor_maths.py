import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.modules.advisor.maths import arrival_probability, recommend_wait_or_go


def test_no_arrivals_means_zero_chance():
    assert arrival_probability(0, 10) == 0


def test_no_time_means_zero_chance():
    assert arrival_probability(0.5, 0) == 0


def test_the_design_example_is_about_70_percent():
    assert arrival_probability(0.2, 6) == pytest.approx(0.70, abs=0.01)


def test_negative_inputs_are_refused():
    with pytest.raises(ValueError):
        arrival_probability(-1, 5)


@given(st.floats(0, 5), st.floats(0, 120), st.floats(0, 120))
def test_chance_stays_between_0_and_1_and_never_falls_with_more_time(rate, a, b):
    low, high = sorted((a, b))
    assert 0 <= arrival_probability(rate, low) <= arrival_probability(rate, high) <= 1


def test_wait_when_a_rider_is_likely_and_the_saving_is_large():
    advice = recommend_wait_or_go(30000, rate_per_min=0.2, max_wait_minutes=6)
    assert advice.decision == "wait"
    assert advice.wait_minutes == 6
    assert advice.probability == pytest.approx(0.70, abs=0.01)
    assert advice.expected_saving_paise == pytest.approx(20964, abs=5)  # about ₹210
    assert advice.cost_of_waiting_paise == 3000  # 6 minutes at ₹5
    assert "70%" in advice.reason and "₹300" in advice.reason


def test_picks_the_most_worthwhile_wait_within_the_limit():
    advice = recommend_wait_or_go(30000, rate_per_min=0.2, max_wait_minutes=30)
    assert advice.decision == "wait"
    assert advice.wait_minutes == 12  # beyond this, extra minutes cost more than they gain


def test_go_when_riders_are_rare():
    advice = recommend_wait_or_go(30000, rate_per_min=0.001, max_wait_minutes=20)
    assert advice.decision == "go"
    assert advice.wait_minutes == 0


def test_go_when_an_extra_rider_would_not_save_anything():
    advice = recommend_wait_or_go(0, rate_per_min=1.0, max_wait_minutes=20)
    assert advice.decision == "go"
    assert "not lower your fare" in advice.reason


def test_go_when_the_rider_will_not_wait():
    assert recommend_wait_or_go(30000, 1.0, max_wait_minutes=0).decision == "go"


def test_go_when_time_is_very_valuable():
    advice = recommend_wait_or_go(30000, 0.2, 20, value_of_time_paise_per_min=10_000)
    assert advice.decision == "go"


@given(st.integers(0, 200_000), st.floats(0, 3), st.integers(0, 60), st.integers(0, 5000))
def test_property_waiting_is_only_advised_when_it_pays_off(saving, rate, max_wait, vot):
    advice = recommend_wait_or_go(saving, rate, max_wait, vot)
    assert 0 <= advice.wait_minutes <= max_wait
    if advice.decision == "wait":
        assert advice.wait_minutes >= 1
        assert advice.expected_saving_paise >= advice.cost_of_waiting_paise - 1  # rounding
    else:
        assert advice.wait_minutes == 0
