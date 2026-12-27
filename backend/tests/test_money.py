from decimal import Decimal

import pytest

from app.core.money import apply_basis_points, from_paise, to_paise


def test_rupees_convert_to_paise_without_using_float() -> None:
    assert to_paise(Decimal("100.50")) == 10050
    assert to_paise(Decimal("0.10")) == 10
    assert from_paise(10050) == Decimal("100.50")


def test_float_money_is_rejected() -> None:
    with pytest.raises(TypeError):
        to_paise(10.5)  # type: ignore[arg-type]


def test_more_than_two_decimal_places_is_rejected() -> None:
    with pytest.raises(ValueError):
        to_paise(Decimal("1.234"))


def test_negative_money_is_rejected() -> None:
    with pytest.raises(ValueError):
        to_paise(Decimal("-1"))
    with pytest.raises(ValueError):
        from_paise(-1)


def test_boolean_is_not_accepted_as_paise() -> None:
    with pytest.raises(TypeError):
        from_paise(True)  # type: ignore[arg-type]


def test_five_percent_tax_rounds_half_up() -> None:
    assert apply_basis_points(10_000, 500) == 500
    assert apply_basis_points(101, 500) == 5
    assert apply_basis_points(199, 500) == 10
