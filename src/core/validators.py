"""Reusable input, type, and format validators."""

from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import re
from typing import Any

from bson import ObjectId

from src.core.exceptions import ValidationError
from src.domain.money import to_decimal

_USERNAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{2,31}$")
_FARMER_CODE_RE = re.compile(r"^[A-Z0-9][A-Z0-9_-]{1,31}$")
_CONTACT_RE = re.compile(r"^\+?[0-9]{10,15}$")
_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
_SUPPORTED_LANGUAGES = {"en", "hi", "mr"}
_MILK_TYPES = {"COW", "BUFFALO", "MIXED"}
_SHIFTS = {"MORNING", "EVENING"}
_BUYER_TYPES = {"RETAIL", "BULK", "UNION", "OTHER"}
_CODE_RE = re.compile(r"^[A-Z0-9][A-Z0-9_-]{1,39}$")
_INVENTORY_CATEGORIES = {
    "CATTLE_FEED",
    "MINERAL_MIXTURE",
    "FODDER",
    "SUPPLEMENT",
    "EQUIPMENT",
    "OTHER",
}
_INVENTORY_UNITS = {"KG", "BAG", "LITER", "UNIT", "TON"}
_PAYMENT_METHODS = {"CASH", "BANK_TRANSFER", "UPI", "CHEQUE", "CREDIT"}
_ACCOUNT_TYPES = {"CASH", "BANK"}
_FINANCE_TX_TYPES = {"INCOME", "EXPENSE"}
_INCOME_CATEGORIES = {
    "MILK_SALE",
    "FEED_SALE",
    "MEMBERSHIP_FEE",
    "SUBSIDY_GRANT",
    "OTHER_INCOME",
}
_EXPENSE_CATEGORIES = {
    "FARMER_PAYMENT",
    "FEED_PURCHASE",
    "SALARY",
    "TRANSPORT",
    "UTILITIES",
    "MAINTENANCE",
    "OTHER_EXPENSE",
}


def require_non_empty_str(
    value: Any,
    field_name: str,
    *,
    min_len: int = 1,
    max_len: int = 255,
) -> str:
    """Validate that value is a non-empty string within length bounds."""
    if not isinstance(value, str):
        raise ValidationError(f"{field_name} must be a text string.", field=field_name)
    cleaned = value.strip()
    if len(cleaned) < min_len:
        raise ValidationError(
            f"{field_name} is required and must be at least {min_len} characters.",
            field=field_name,
        )
    if len(cleaned) > max_len:
        raise ValidationError(
            f"{field_name} must be at most {max_len} characters.",
            field=field_name,
        )
    return cleaned


def validate_username(username: Any) -> str:
    """Normalize and validate username (3-32 lowercase chars: a-z, 0-9, ., _, -)."""
    cleaned = require_non_empty_str(username, "username", min_len=3, max_len=32).lower()
    if not _USERNAME_RE.match(cleaned):
        raise ValidationError(
            "Username must be 3-32 characters, start with a letter or digit, and use only letters, digits, '.', '_', or '-'.",
            field="username",
        )
    return cleaned


def validate_email(email: Any, *, required: bool = False) -> str | None:
    """Validate optional or required email address and normalize to lowercase."""
    if email is None:
        if required:
            raise ValidationError("Email is required.", field="email")
        return None
    if not isinstance(email, str):
        raise ValidationError("Email must be a text string.", field="email")
    cleaned = email.strip().lower()
    if not cleaned:
        if required:
            raise ValidationError("Email is required.", field="email")
        return None
    if len(cleaned) > 254 or not _EMAIL_RE.match(cleaned):
        raise ValidationError("Email address format is invalid.", field="email")
    return cleaned


def validate_password_strength(password: Any, *, min_length: int = 8) -> str:
    """Validate password type, length, and basic complexity without altering characters."""
    if not isinstance(password, str):
        raise ValidationError("Password must be a text string.", field="password")
    if len(password) < min_length:
        raise ValidationError(
            f"Password must be at least {min_length} characters long.",
            field="password",
        )
    if len(password) > 128:
        raise ValidationError("Password must be at most 128 characters long.", field="password")
    if not any(ch.isalpha() for ch in password) or not any(ch.isdigit() for ch in password):
        raise ValidationError(
            "Password must contain at least one letter and one digit.",
            field="password",
        )
    return password


def validate_bool(value: Any, field_name: str) -> bool:
    """Validate strict boolean type."""
    if not isinstance(value, bool):
        raise ValidationError(f"{field_name} must be a boolean.", field=field_name)
    return value


def validate_object_id(value: Any, field_name: str = "id") -> ObjectId:
    """Validate and convert string or ObjectId into bson.ObjectId."""
    if isinstance(value, ObjectId):
        return value
    if not isinstance(value, str) or not ObjectId.is_valid(value.strip()):
        raise ValidationError(f"Invalid {field_name} identifier.", field=field_name)
    return ObjectId(value.strip())


def validate_language(language: Any) -> str:
    """Validate preferred language code (en, hi, mr)."""
    cleaned = require_non_empty_str(language, "language", min_len=2, max_len=5).lower()
    if cleaned not in _SUPPORTED_LANGUAGES:
        raise ValidationError(
            "Language must be one of: en, hi, mr.",
            field="language",
        )
    return cleaned


def validate_farmer_code(code: Any) -> str:
    """Normalize and validate cooperative farmer ID code (2-32 chars: A-Z, 0-9, _, -)."""
    cleaned = require_non_empty_str(code, "farmer_code", min_len=2, max_len=32).upper()
    if not _FARMER_CODE_RE.match(cleaned):
        raise ValidationError(
            "Farmer ID must be 2-32 characters using only letters, digits, '_' or '-'.",
            field="farmer_code",
        )
    return cleaned


def validate_contact_number(contact: Any) -> str:
    """Normalize and validate phone number (10-15 digits, optional leading '+')."""
    raw = require_non_empty_str(contact, "contact_number", min_len=10, max_len=20)
    compact = re.sub(r"[\s()-]", "", raw)
    if not _CONTACT_RE.match(compact):
        raise ValidationError(
            "Contact number must contain 10 to 15 digits (optional leading '+').",
            field="contact_number",
        )
    return compact


def validate_optional_contact_number(contact: Any) -> str | None:
    """Validate optional contact number, returning None when blank."""
    if contact is None:
        return None
    if isinstance(contact, str) and not contact.strip():
        return None
    return validate_contact_number(contact)


def validate_milk_type(milk_type: Any) -> str:
    """Validate milk type (COW, BUFFALO, MIXED)."""
    cleaned = require_non_empty_str(milk_type, "milk_type", min_len=3, max_len=16).upper()
    if cleaned not in _MILK_TYPES:
        raise ValidationError("Milk type must be COW, BUFFALO, or MIXED.", field="milk_type")
    return cleaned


def validate_shift(shift: Any) -> str:
    """Validate collection shift (MORNING or EVENING)."""
    cleaned = require_non_empty_str(shift, "shift", min_len=4, max_len=16).upper()
    if cleaned not in _SHIFTS:
        raise ValidationError("Shift must be MORNING or EVENING.", field="shift")
    return cleaned


def validate_buyer_type(buyer_type: Any) -> str:
    """Validate milk sale buyer type."""
    cleaned = require_non_empty_str(buyer_type, "buyer_type", min_len=3, max_len=16).upper()
    if cleaned not in _BUYER_TYPES:
        raise ValidationError(
            "Buyer type must be RETAIL, BULK, UNION, or OTHER.",
            field="buyer_type",
        )
    return cleaned


def validate_decimal_range(
    value: Any,
    field_name: str,
    *,
    min_value: Decimal,
    max_value: Decimal,
    allow_zero: bool = False,
    scale: int = 2,
) -> Decimal:
    """Validate numeric input via Decimal without float rounding artifacts."""
    if isinstance(value, bool) or value is None:
        raise ValidationError(f"{field_name} must be a valid number.", field=field_name)
    try:
        dec = Decimal(str(value).strip()) if isinstance(value, str) else Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValidationError(f"{field_name} must be a valid number.", field=field_name) from exc

    if not dec.is_finite():
        raise ValidationError(f"{field_name} must be a finite number.", field=field_name)
    if not allow_zero and dec <= 0:
        raise ValidationError(f"{field_name} must be greater than zero.", field=field_name)
    if dec < min_value or dec > max_value:
        raise ValidationError(
            f"{field_name} must be between {min_value} and {max_value}.",
            field=field_name,
        )
    quant = Decimal("1").scaleb(-scale)
    return dec.quantize(quant, rounding=ROUND_HALF_UP)


def validate_fat_percent(fat: Any) -> Decimal:
    """Validate milk FAT percentage within physical dairy bounds (0.50% - 15.00%)."""
    return validate_decimal_range(
        fat,
        "fat_percent",
        min_value=Decimal("0.50"),
        max_value=Decimal("15.00"),
        scale=2,
    )


def validate_snf_percent(snf: Any) -> Decimal:
    """Validate milk SNF percentage within physical dairy bounds (4.00% - 15.00%)."""
    return validate_decimal_range(
        snf,
        "snf_percent",
        min_value=Decimal("4.00"),
        max_value=Decimal("15.00"),
        scale=2,
    )


def validate_quantity_liters(quantity: Any) -> Decimal:
    """Validate milk quantity in liters (> 0 and <= 100000)."""
    return validate_decimal_range(
        quantity,
        "quantity_liters",
        min_value=Decimal("0.01"),
        max_value=Decimal("100000.00"),
        scale=2,
    )


def validate_money_range(
    value: Any,
    field_name: str,
    *,
    min_value: Decimal,
    max_value: Decimal,
    allow_zero: bool = False,
) -> Decimal:
    """Validate monetary input via shared Decimal domain (rejects float and non-finite)."""
    dec = to_decimal(value, field_name=field_name)
    if not allow_zero and dec <= 0:
        raise ValidationError(f"{field_name} must be greater than zero.", field=field_name)
    if dec < min_value or dec > max_value:
        raise ValidationError(
            f"{field_name} must be between {min_value} and {max_value}.",
            field=field_name,
        )
    return dec


def validate_rate_per_liter(rate: Any) -> Decimal:
    """Validate positive per-liter milk rate (> 0 and <= 10000) without float conversion."""
    return validate_money_range(
        rate,
        "rate_per_liter",
        min_value=Decimal("0.01"),
        max_value=Decimal("10000.00"),
    )


def validate_utc_datetime(value: Any, field_name: str = "datetime") -> datetime:
    """Validate and normalize date/datetime to timezone-aware UTC datetime."""
    if isinstance(value, datetime):
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day, tzinfo=timezone.utc)
    if isinstance(value, str) and value.strip():
        try:
            parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
            return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)
        except ValueError as exc:
            raise ValidationError(f"{field_name} has invalid date/time format.", field=field_name) from exc
    raise ValidationError(f"{field_name} must be a valid date or datetime.", field=field_name)


def validate_date_str(value: Any, field_name: str = "date") -> str:
    """Validate YYYY-MM-DD date string or date/datetime object."""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, str) and value.strip():
        try:
            return date.fromisoformat(value.strip()).isoformat()
        except ValueError as exc:
            raise ValidationError(f"{field_name} must be in YYYY-MM-DD format.", field=field_name) from exc
    raise ValidationError(f"{field_name} must be a valid date.", field=field_name)


def validate_code(value: Any, field_name: str) -> str:
    """Normalize and validate uppercase identifier codes (2-40 chars)."""
    cleaned = require_non_empty_str(value, field_name, min_len=2, max_len=40).upper()
    if not _CODE_RE.match(cleaned):
        raise ValidationError(
            f"{field_name} must be 2-40 characters using only letters, digits, '_' or '-'.",
            field=field_name,
        )
    return cleaned


def validate_inventory_category(category: Any) -> str:
    cleaned = require_non_empty_str(category, "category", min_len=2, max_len=32).upper()
    if cleaned not in _INVENTORY_CATEGORIES:
        raise ValidationError(
            f"Category must be one of: {', '.join(sorted(_INVENTORY_CATEGORIES))}.",
            field="category",
        )
    return cleaned


def validate_inventory_unit(unit: Any) -> str:
    cleaned = require_non_empty_str(unit, "unit", min_len=1, max_len=16).upper()
    if cleaned not in _INVENTORY_UNITS:
        raise ValidationError(
            f"Unit must be one of: {', '.join(sorted(_INVENTORY_UNITS))}.",
            field="unit",
        )
    return cleaned


def validate_non_negative_decimal(
    value: Any,
    field_name: str,
    *,
    max_value: Decimal = Decimal("10000000.00"),
    scale: int = 2,
) -> Decimal:
    """Validate non-negative Decimal (>= 0)."""
    return validate_decimal_range(
        value,
        field_name,
        min_value=Decimal("0.00"),
        max_value=max_value,
        allow_zero=True,
        scale=scale,
    )


def validate_non_negative_money(
    value: Any,
    field_name: str,
    *,
    max_value: Decimal = Decimal("100000000.00"),
) -> Decimal:
    """Validate non-negative monetary Decimal (>= 0) without float conversion."""
    return validate_money_range(
        value,
        field_name,
        min_value=Decimal("0.00"),
        max_value=max_value,
        allow_zero=True,
    )


def validate_positive_amount(
    value: Any,
    field_name: str = "amount",
    *,
    max_value: Decimal = Decimal("100000000.00"),
) -> Decimal:
    """Validate positive monetary Decimal (> 0) without float conversion."""
    return validate_money_range(
        value,
        field_name,
        min_value=Decimal("0.01"),
        max_value=max_value,
        allow_zero=False,
    )


def validate_payment_method(method: Any, *, allow_credit: bool = True) -> str:
    cleaned = require_non_empty_str(method, "payment_method", min_len=3, max_len=24).upper()
    allowed = _PAYMENT_METHODS if allow_credit else (_PAYMENT_METHODS - {"CREDIT"})
    if cleaned not in allowed:
        raise ValidationError(
            f"Payment method must be one of: {', '.join(sorted(allowed))}.",
            field="payment_method",
        )
    return cleaned


def validate_account_type(account_type: Any) -> str:
    cleaned = require_non_empty_str(account_type, "account_type", min_len=4, max_len=16).upper()
    if cleaned not in _ACCOUNT_TYPES:
        raise ValidationError("Account type must be CASH or BANK.", field="account_type")
    return cleaned


def validate_finance_tx_type(tx_type: Any) -> str:
    cleaned = require_non_empty_str(tx_type, "tx_type", min_len=6, max_len=16).upper()
    if cleaned not in _FINANCE_TX_TYPES:
        raise ValidationError("Transaction type must be INCOME or EXPENSE.", field="tx_type")
    return cleaned


def validate_finance_category(tx_type: str, category: Any) -> str:
    cleaned = require_non_empty_str(category, "category", min_len=3, max_len=40).upper()
    allowed = _INCOME_CATEGORIES if tx_type == "INCOME" else _EXPENSE_CATEGORIES
    if cleaned not in allowed:
        raise ValidationError(
            f"Category for {tx_type} must be one of: {', '.join(sorted(allowed))}.",
            field="category",
        )
    return cleaned


def validate_optional_idempotency_key(key: Any) -> str | None:
    if key is None:
        return None
    if isinstance(key, str) and not key.strip():
        return None
    return require_non_empty_str(key, "idempotency_key", min_len=4, max_len=120)
