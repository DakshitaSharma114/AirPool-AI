from fractions import Fraction

import pytest

from app.core.money import format_paise, round_preserving_sum


def test_whole_numbers_are_unchanged():
    assert round_preserving_sum([Fraction(300), Fraction(300), Fraction(300)]) == [300, 300, 300]


def test_leftover_paise_go_to_the_largest_remainders():
    # 100 split three ways: exact thirds, one paise left over after rounding down
    third = Fraction(100, 3)
    assert round_preserving_sum([third, third, third]) == [34, 33, 33]


def test_results_always_add_up_to_the_exact_total():
    values = [Fraction(1, 3), Fraction(2, 3), Fraction(5, 2), Fraction(5, 2)]
    result = round_preserving_sum(values)
    assert sum(result) == 6


def test_rejects_totals_that_are_not_whole():
    with pytest.raises(ValueError):
        round_preserving_sum([Fraction(1, 2), Fraction(1, 3)])


def test_rejects_negative_values():
    with pytest.raises(ValueError):
        round_preserving_sum([Fraction(-1), Fraction(1)])


@pytest.mark.parametrize(
    ("paise", "text"),
    [(30000, "₹300"), (12050, "₹120.50"), (5, "₹0.05"), (0, "₹0"), (-12050, "-₹120.50"),
     (1234567, "₹12,345.67")],
)
def test_format_paise(paise, text):
    assert format_paise(paise) == text
