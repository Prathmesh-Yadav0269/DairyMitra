"""Unit tests for pure Decimal money domain and Decimal128 boundary."""

from decimal import Decimal
import pytest
from bson.decimal128 import Decimal128

from src.core.exceptions import ValidationError
from src.domain.money import (
    add_money,
    compare_money,
    divide_money,
    format_money_str,
    from_decimal128,
    multiply_money,
    require_non_negative,
    require_positive,
    subtract_money,
    sum_money,
    to_decimal,
    to_decimal128,
)


def test_to_decimal_accepts_safe_types_and_preserves_precision():
    assert to_decimal(Decimal("12.345")) == Decimal("12.345")
    assert to_decimal(42) == Decimal("42")
    assert to_decimal("  100.50 ") == Decimal("100.50")
    assert to_decimal("-0.00") == Decimal("0.00")
    assert not to_decimal("-0.00").is_signed()
    assert to_decimal(Decimal128("99.995")) == Decimal("99.995")


@pytest.mark.parametrize(
    "bad_value",
    [
        0.1,
        100.0,
        -0.5,
        float("nan"),
        float("inf"),
        float("-inf"),
        True,
        False,
        None,
        "",
        "   ",
        "abc",
        "12.34.56",
        Decimal("NaN"),
        Decimal("sNaN"),
        Decimal("Infinity"),
        Decimal("-Infinity"),
        "1" * 35,
        Decimal("1" * 35),
        Decimal("1." + "0" * 35),
        Decimal("1e6145"),
        Decimal("1e-6177"),
        object(),
    ],
)
def test_to_decimal_rejects_floats_bools_non_finite_and_excess_precision(bad_value):
    with pytest.raises(ValidationError):
        to_decimal(bad_value, field_name="test_amount")


def test_decimal128_round_trip_and_boundaries():
    d128 = to_decimal128("12345678901234.5678")
    assert isinstance(d128, Decimal128)
    assert from_decimal128(d128) == Decimal("12345678901234.5678")

    zero_d128 = to_decimal128("-0.00")
    assert from_decimal128(zero_d128) == Decimal("0.00")
    assert not from_decimal128(zero_d128).is_signed()

    max_34 = "9" * 34
    assert from_decimal128(to_decimal128(max_34)) == Decimal(max_34)
    assert from_decimal128(to_decimal128("1e6144")) == Decimal("1e6144")
    assert from_decimal128(to_decimal128("1e-6143")) == Decimal("1e-6143")
    assert from_decimal128(to_decimal128("1e-6176")) == Decimal("1e-6176")


@pytest.mark.parametrize(
    "bad_db_val",
    [
        10.5,
        10,
        "10.50",
        Decimal("10.50"),
        None,
        True,
        Decimal128("NaN"),
        Decimal128("Infinity"),
        Decimal128("-Infinity"),
    ],
)
def test_from_decimal128_rejects_non_decimal128_and_non_finite(bad_db_val):
    with pytest.raises(ValidationError):
        from_decimal128(bad_db_val, field_name="db_amount")


@pytest.mark.parametrize(
    "bad_d128_input",
    [
        12.34,
        "1" * 35,
        Decimal("1." + "0" * 35),
        Decimal("1e6145"),
        Decimal("1e-6177"),
    ],
)
def test_to_decimal128_rejects_float_and_unrepresentable_precision(bad_d128_input):
    with pytest.raises(ValidationError):
        to_decimal128(bad_d128_input)


def test_exact_decimal_arithmetic_avoids_float_error_and_silent_rounding():
    assert add_money("0.1", "0.2") == Decimal("0.3")
    assert add_money("10.125", "0.004") == Decimal("10.129")
    assert subtract_money("100.00", "33.335") == Decimal("66.665")
    assert multiply_money("19.99", "3") == Decimal("59.97")
    assert divide_money("10.00", "4") == Decimal("2.5")
    assert divide_money("1", "2") == Decimal("0.5")
    assert divide_money("100", "8") == Decimal("12.5")
    assert sum_money([]) == Decimal("0")
    assert sum_money(["0.10", "0.20", Decimal("0.30")]) == Decimal("0.60")
    assert compare_money("10.0", "10.00") == 0
    assert compare_money("9.99", "10.00") == -1


def test_arithmetic_rejects_precision_loss_beyond_34_digits():
    max_34 = Decimal("1" * 34)
    with pytest.raises(ValidationError):
        add_money(max_34, "0.1")
    with pytest.raises(ValidationError):
        subtract_money(max_34, "0.1")
    with pytest.raises(ValidationError):
        multiply_money("1" * 20, "1" * 20)
    with pytest.raises(ValidationError):
        sum_money([max_34, "0.5", "0.5"])


@pytest.mark.parametrize(
    "numerator,divisor",
    [
        ("1", "3"),
        ("10.00", "3"),
        ("10", "7"),
        ("2", "3"),
    ],
)
def test_inexact_and_repeating_division_explicitly_rejected(numerator, divisor):
    with pytest.raises(ValidationError, match="inexact"):
        divide_money(numerator, divisor)


def test_divide_by_zero_and_sign_guards():
    with pytest.raises(ValidationError):
        divide_money("10.00", "0")
    assert require_non_negative("0.00") == Decimal("0.00")
    with pytest.raises(ValidationError):
        require_non_negative("-0.01")
    assert require_positive("0.01") == Decimal("0.01")
    with pytest.raises(ValidationError):
        require_positive("0.00")


def test_format_money_str_avoids_scientific_notation():
    assert format_money_str(Decimal("1E+2")) == "100"
    assert format_money_str("400.50") == "400.50"
    assert format_money_str("-0.00") == "0.00"
