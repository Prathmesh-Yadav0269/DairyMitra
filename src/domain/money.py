"""Pure Decimal money domain and MongoDB Decimal128 boundary conversions.

Notes:
- All money arithmetic uses Python `decimal.Decimal` under an explicit
  34-digit IEEE 754 decimal128-compatible context with strict traps
  (`InvalidOperation`, `DivisionByZero`, `Overflow`, `Underflow`,
  `Inexact`, `Rounded`).
- Unintended precision loss and repeating/inexact divisions are rejected
  explicitly with `ValidationError` rather than silently rounded.
- Binary `float` inputs and non-finite values (`NaN`, `Infinity`, `sNaN`)
  are rejected explicitly.
- Commercial rounding policy (DR-03) remains unresolved and is NOT invented
  or hardcoded here.
"""

from collections.abc import Iterable
from decimal import (
    Context,
    Decimal,
    DecimalException,
    DivisionByZero,
    Inexact,
    InvalidOperation,
    Overflow,
    ROUND_HALF_EVEN,
    Rounded,
    Underflow,
    localcontext,
)
from typing import Any, TypeAlias

from bson.decimal128 import Decimal128

from src.core.exceptions import ValidationError

MoneyInput: TypeAlias = Decimal | int | str | Decimal128

# Explicit 34-digit decimal128-aligned arithmetic context.
# `Inexact` and `Rounded` are trapped so no operation silently rounds or loses precision;
# `rounding` is only a required Context attribute and is never used as a business rule.
MONEY_CONTEXT = Context(
    prec=34,
    rounding=ROUND_HALF_EVEN,
    Emin=-6143,
    Emax=6144,
    capitals=1,
    clamp=1,
    traps=[InvalidOperation, DivisionByZero, Overflow, Underflow, Inexact, Rounded],
)


def _normalize_zero(value: Decimal) -> Decimal:
    """Clear negative sign on zero while preserving decimal scale."""
    if value.is_zero() and value.is_signed():
        return -value
    return value


def to_decimal(value: Any, *, field_name: str = "amount") -> Decimal:
    """Convert safe boundary input (Decimal, int, str, Decimal128) to exact Decimal.

    Explicitly rejects binary float, bool, None, non-finite values, invalid text,
    and values exceeding IEEE 754 decimal128 precision (34 digits) or exponent bounds.
    """
    if isinstance(value, bool) or value is None:
        raise ValidationError(f"{field_name} must be a valid decimal value.", field=field_name)
    if isinstance(value, float):
        raise ValidationError(
            f"{field_name} must not be a binary float; pass Decimal, int, or decimal string.",
            field=field_name,
        )

    if isinstance(value, Decimal128):
        dec = value.to_decimal()
    elif isinstance(value, Decimal):
        dec = value
    elif isinstance(value, int):
        dec = Decimal(value)
    elif isinstance(value, str):
        cleaned = value.strip()
        if not cleaned:
            raise ValidationError(f"{field_name} must not be empty.", field=field_name)
        try:
            dec = Decimal(cleaned)
        except InvalidOperation as exc:
            raise ValidationError(f"{field_name} is not a valid decimal number.", field=field_name) from exc
    else:
        raise ValidationError(f"{field_name} has unsupported type for money.", field=field_name)

    if not dec.is_finite():
        raise ValidationError(f"{field_name} must be a finite decimal number.", field=field_name)

    normalized = _normalize_zero(dec)
    try:
        validated = MONEY_CONTEXT.create_decimal(normalized)
    except (DecimalException, ValueError) as exc:
        raise ValidationError(
            f"{field_name} exceeds supported 34-digit Decimal128 precision or exponent bounds.",
            field=field_name,
        ) from exc

    return _normalize_zero(validated)


def to_decimal128(value: Any, *, field_name: str = "amount") -> Decimal128:
    """Convert a safe money input into BSON Decimal128 without altering its value."""
    dec = to_decimal(value, field_name=field_name)
    try:
        d128 = Decimal128(dec)
    except (DecimalException, ValueError) as exc:
        raise ValidationError(
            f"{field_name} cannot be represented as MongoDB Decimal128.",
            field=field_name,
        ) from exc
    if d128.to_decimal() != dec:
        raise ValidationError(
            f"{field_name} cannot be represented in MongoDB Decimal128 without precision loss.",
            field=field_name,
        )
    return d128


def from_decimal128(value: Any, *, field_name: str = "amount") -> Decimal:
    """Convert a BSON Decimal128 persistence value into a finite Decimal."""
    if not isinstance(value, Decimal128):
        raise ValidationError(
            f"{field_name} must be a BSON Decimal128 value.",
            field=field_name,
        )
    dec = value.to_decimal()
    if not dec.is_finite():
        raise ValidationError(f"{field_name} must be a finite Decimal128 value.", field=field_name)
    return _normalize_zero(dec)


def add_money(left: Any, right: Any, *, field_name: str = "amount") -> Decimal:
    """Add two money values using exact Decimal arithmetic (raises on precision loss)."""
    a = to_decimal(left, field_name=field_name)
    b = to_decimal(right, field_name=field_name)
    try:
        with localcontext(MONEY_CONTEXT):
            return _normalize_zero(a + b)
    except (DecimalException, ValueError) as exc:
        raise ValidationError(
            f"{field_name} addition exceeds supported 34-digit exact precision.",
            field=field_name,
        ) from exc


def subtract_money(left: Any, right: Any, *, field_name: str = "amount") -> Decimal:
    """Subtract right from left using exact Decimal arithmetic (raises on precision loss)."""
    a = to_decimal(left, field_name=field_name)
    b = to_decimal(right, field_name=field_name)
    try:
        with localcontext(MONEY_CONTEXT):
            return _normalize_zero(a - b)
    except (DecimalException, ValueError) as exc:
        raise ValidationError(
            f"{field_name} subtraction exceeds supported 34-digit exact precision.",
            field=field_name,
        ) from exc


def sum_money(values: Iterable[Any], *, field_name: str = "amount") -> Decimal:
    """Sum an iterable of money values using exact Decimal arithmetic (raises on precision loss)."""
    total = Decimal("0")
    try:
        with localcontext(MONEY_CONTEXT):
            for item in values:
                total = total + to_decimal(item, field_name=field_name)
    except (DecimalException, ValueError) as exc:
        raise ValidationError(
            f"{field_name} summation exceeds supported 34-digit exact precision.",
            field=field_name,
        ) from exc
    return _normalize_zero(total)


def multiply_money(amount: Any, factor: Any, *, field_name: str = "amount") -> Decimal:
    """Multiply a money value by a decimal factor using exact Decimal arithmetic."""
    a = to_decimal(amount, field_name=field_name)
    b = to_decimal(factor, field_name=field_name)
    try:
        with localcontext(MONEY_CONTEXT):
            return _normalize_zero(a * b)
    except (DecimalException, ValueError) as exc:
        raise ValidationError(
            f"{field_name} multiplication exceeds supported 34-digit exact precision.",
            field=field_name,
        ) from exc


def divide_money(amount: Any, divisor: Any, *, field_name: str = "amount") -> Decimal:
    """Divide a money value by a non-zero decimal divisor when result is exact.

    Inexact or repeating decimal quotients (e.g. 1 / 3) raise `ValidationError`
    rather than silently applying an unapproved rounding rule.
    """
    a = to_decimal(amount, field_name=field_name)
    b = to_decimal(divisor, field_name=field_name)
    if b.is_zero():
        raise ValidationError(f"{field_name} divisor must not be zero.", field=field_name)
    try:
        with localcontext(MONEY_CONTEXT):
            return _normalize_zero(a / b)
    except (Inexact, Rounded) as exc:
        raise ValidationError(
            f"{field_name} division produces an inexact result; an explicit rounding policy is required.",
            field=field_name,
        ) from exc
    except (DecimalException, ValueError) as exc:
        raise ValidationError(f"{field_name} division failed.", field=field_name) from exc


def compare_money(left: Any, right: Any, *, field_name: str = "amount") -> int:
    """Compare two money values (-1 if left < right, 0 if equal, 1 if left > right)."""
    a = to_decimal(left, field_name=field_name)
    b = to_decimal(right, field_name=field_name)
    if a < b:
        return -1
    if a > b:
        return 1
    return 0


def require_non_negative(value: Any, *, field_name: str = "amount") -> Decimal:
    """Validate that a money value is >= 0."""
    dec = to_decimal(value, field_name=field_name)
    if dec < 0:
        raise ValidationError(f"{field_name} must not be negative.", field=field_name)
    return dec


def require_positive(value: Any, *, field_name: str = "amount") -> Decimal:
    """Validate that a money value is > 0."""
    dec = to_decimal(value, field_name=field_name)
    if dec <= 0:
        raise ValidationError(f"{field_name} must be greater than zero.", field=field_name)
    return dec


def format_money_str(value: Any, *, field_name: str = "amount") -> str:
    """Format a finite money value as a plain decimal string without scientific notation."""
    dec = to_decimal(value, field_name=field_name)
    return format(dec, "f")
