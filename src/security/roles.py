"""Centralized user role definitions for DairyMitra."""

from enum import Enum
from typing import Any

from src.core.exceptions import ValidationError


class Role(str, Enum):
    """Approved five-role hierarchy for DairyMitra."""

    ADMIN = "ADMIN"
    MANAGER = "MANAGER"
    ACCOUNTANT = "ACCOUNTANT"
    OPERATOR_STAFF = "OPERATOR_STAFF"
    VIEWER = "VIEWER"


ALL_ROLES: tuple[Role, ...] = tuple(Role)

ROLE_DESCRIPTIONS: dict[Role, str] = {
    Role.ADMIN: "Full system administration, user governance, and security audit access.",
    Role.MANAGER: "Cooperative operations supervision and staff oversight.",
    Role.ACCOUNTANT: "Financial ledger, billing, and farmer settlement operations.",
    Role.OPERATOR_STAFF: "Daily milk collection, quality testing, and plant/inventory floor ops.",
    Role.VIEWER: "Least-privilege read-only access for authorized observers.",
}


def parse_role(value: Any) -> Role:
    """Validate and convert role value into Role enum."""
    if isinstance(value, Role):
        return value
    if not isinstance(value, str):
        raise ValidationError("Role must be a valid role string.", field="role")
    normalized = value.strip().upper()
    try:
        return Role(normalized)
    except ValueError as exc:
        allowed = ", ".join(r.value for r in ALL_ROLES)
        raise ValidationError(
            f"Invalid role '{value}'. Allowed roles: {allowed}.",
            field="role",
        ) from exc
