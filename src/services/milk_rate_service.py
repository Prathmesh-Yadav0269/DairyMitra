"""Configurable cooperative milk rate calculation service.

Important: No arbitrary cooperative milk prices are hardcoded here. Rates are
resolved either from an explicitly configured cooperative rule in MongoDB
(`milk_rate_configs`) or from an explicitly entered per-collection rate.
"""

from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from src.core.exceptions import ConflictError, ValidationError
from src.core.validators import (
    require_non_empty_str,
    validate_bool,
    validate_decimal_range,
    validate_milk_type,
    validate_non_negative_money,
    validate_rate_per_liter,
    validate_utc_datetime,
)
from src.db.repositories.base import utc_now
from src.db.repositories.rate_config_repo import RateConfigRepository
from src.domain.money import add_money, from_decimal128, multiply_money, to_decimal128
from src.security.permissions import Permission
from src.security.rbac import ActorContext, authorize
from src.services.audit_service import AuditOutcome, AuditService

_MONEY_QUANT = Decimal("0.01")


def round_currency(value: Decimal) -> Decimal:
    """LEGACY_DR03_ROUNDING: existing 2-dp ROUND_HALF_UP helper pending DR-03 decision."""
    return value.quantize(_MONEY_QUANT, rounding=ROUND_HALF_UP)


def to_public_rate_config(doc: dict[str, Any]) -> dict[str, Any]:
    """Convert raw rate config document into public dict with Decimal monetary fields."""
    slabs = [
        {
            **slab,
            "rate_per_liter": from_decimal128(slab["rate_per_liter"], field_name="rate_per_liter"),
        }
        for slab in doc.get("slabs", [])
    ]
    return {
        "id": str(doc["_id"]),
        "config_code": doc["config_code"],
        "milk_type": doc["milk_type"],
        "strategy": doc["strategy"],
        "base_rate": from_decimal128(doc["base_rate"], field_name="base_rate") if doc.get("base_rate") is not None else None,
        "fat_factor": from_decimal128(doc["fat_factor"], field_name="fat_factor") if doc.get("fat_factor") is not None else None,
        "snf_factor": from_decimal128(doc["snf_factor"], field_name="snf_factor") if doc.get("snf_factor") is not None else None,
        "min_rate": from_decimal128(doc["min_rate"], field_name="min_rate") if doc.get("min_rate") is not None else None,
        "slabs": slabs,
        "effective_from": doc.get("effective_from"),
        "is_active": bool(doc.get("is_active", False)),
        "notes": doc.get("notes") or "",
        "created_at": doc.get("created_at"),
    }


class MilkRateService:
    """Manages cooperative rate configurations and performs rate calculations."""

    def __init__(
        self,
        *,
        rate_repo: RateConfigRepository,
        audit_service: AuditService,
    ) -> None:
        self._rates = rate_repo
        self._audit = audit_service

    def configure_linear_rule(
        self,
        actor: ActorContext | None,
        *,
        config_code: str,
        milk_type: str,
        base_rate: Any,
        fat_factor: Any,
        snf_factor: Any,
        min_rate: Any = "0.01",
        effective_from: Any = None,
        activate: bool = True,
        notes: str | None = None,
    ) -> dict[str, Any]:
        """Configure a cooperative linear FAT/SNF rate rule in MongoDB."""
        verified_actor = authorize(
            actor,
            Permission.MILK_RATES_MANAGE,
            audit_service=self._audit,
            module="milk_rates",
        )
        clean_code = require_non_empty_str(config_code, "config_code", min_len=2, max_len=40).upper()
        clean_milk = validate_milk_type(milk_type)
        clean_base = validate_non_negative_money(
            base_rate,
            "base_rate",
            max_value=Decimal("5000.00"),
        )
        clean_fat_factor = validate_non_negative_money(
            fat_factor,
            "fat_factor",
            max_value=Decimal("500.00"),
        )
        clean_snf_factor = validate_non_negative_money(
            snf_factor,
            "snf_factor",
            max_value=Decimal("500.00"),
        )
        clean_min = validate_rate_per_liter(min_rate)
        clean_active = validate_bool(activate, "activate")
        clean_eff = (
            validate_utc_datetime(effective_from, "effective_from")
            if effective_from is not None
            else utc_now()
        )
        clean_notes = (
            require_non_empty_str(notes, "notes", min_len=1, max_len=300)
            if isinstance(notes, str) and notes.strip()
            else ""
        )

        if self._rates.find_by_code(clean_code) is not None:
            raise ConflictError(f"Rate rule code '{clean_code}' already exists.")

        if clean_active:
            self._rates.deactivate_for_milk_type(clean_milk)

        created = self._rates.create(
            {
                "config_code": clean_code,
                "milk_type": clean_milk,
                "strategy": "CONFIGURED_LINEAR_FORMULA",
                "base_rate": to_decimal128(clean_base, field_name="base_rate"),
                "fat_factor": to_decimal128(clean_fat_factor, field_name="fat_factor"),
                "snf_factor": to_decimal128(clean_snf_factor, field_name="snf_factor"),
                "min_rate": to_decimal128(clean_min, field_name="min_rate"),
                "slabs": [],
                "effective_from": clean_eff,
                "is_active": clean_active,
                "notes": clean_notes,
                "created_by": verified_actor.user_id,
            }
        )
        public = to_public_rate_config(created)
        self._audit.safe_log_event(
            actor_id=verified_actor.user_id,
            actor_username=verified_actor.username,
            actor_role=verified_actor.role.value,
            action="configure_rate_rule",
            module="milk_rates",
            resource_id=public["id"],
            outcome=AuditOutcome.SUCCESS,
            metadata={
                "config_code": clean_code,
                "milk_type": clean_milk,
                "strategy": "CONFIGURED_LINEAR_FORMULA",
                "is_active": clean_active,
            },
        )
        return public

    def configure_slab_chart(
        self,
        actor: ActorContext | None,
        *,
        config_code: str,
        milk_type: str,
        slabs: list[dict[str, Any]],
        effective_from: Any = None,
        activate: bool = True,
        notes: str | None = None,
    ) -> dict[str, Any]:
        """Configure a cooperative FAT/SNF rate chart with explicit range slabs."""
        verified_actor = authorize(
            actor,
            Permission.MILK_RATES_MANAGE,
            audit_service=self._audit,
            module="milk_rates",
        )
        clean_code = require_non_empty_str(config_code, "config_code", min_len=2, max_len=40).upper()
        clean_milk = validate_milk_type(milk_type)
        clean_active = validate_bool(activate, "activate")
        clean_eff = (
            validate_utc_datetime(effective_from, "effective_from")
            if effective_from is not None
            else utc_now()
        )
        clean_notes = (
            require_non_empty_str(notes, "notes", min_len=1, max_len=300)
            if isinstance(notes, str) and notes.strip()
            else ""
        )

        if not isinstance(slabs, list) or not slabs:
            raise ValidationError("At least one rate slab must be provided.", field="slabs")

        normalized_slabs: list[dict[str, Any]] = []
        for idx, slab in enumerate(slabs):
            if not isinstance(slab, dict):
                raise ValidationError(f"Slab {idx + 1} must be an object.", field="slabs")
            fat_min = validate_decimal_range(
                slab.get("fat_min"),
                "fat_min",
                min_value=Decimal("0.50"),
                max_value=Decimal("15.00"),
            )
            fat_max = validate_decimal_range(
                slab.get("fat_max"),
                "fat_max",
                min_value=Decimal("0.50"),
                max_value=Decimal("15.00"),
            )
            snf_min = validate_decimal_range(
                slab.get("snf_min"),
                "snf_min",
                min_value=Decimal("4.00"),
                max_value=Decimal("15.00"),
            )
            snf_max = validate_decimal_range(
                slab.get("snf_max"),
                "snf_max",
                min_value=Decimal("4.00"),
                max_value=Decimal("15.00"),
            )
            rate = validate_rate_per_liter(slab.get("rate_per_liter"))
            if fat_min > fat_max:
                raise ValidationError("Slab fat_min cannot exceed fat_max.", field="slabs")
            if snf_min > snf_max:
                raise ValidationError("Slab snf_min cannot exceed snf_max.", field="slabs")
            normalized_slabs.append(
                {
                    "fat_min": float(fat_min),
                    "fat_max": float(fat_max),
                    "snf_min": float(snf_min),
                    "snf_max": float(snf_max),
                    "rate_per_liter": to_decimal128(rate, field_name="rate_per_liter"),
                }
            )

        if self._rates.find_by_code(clean_code) is not None:
            raise ConflictError(f"Rate rule code '{clean_code}' already exists.")

        if clean_active:
            self._rates.deactivate_for_milk_type(clean_milk)

        created = self._rates.create(
            {
                "config_code": clean_code,
                "milk_type": clean_milk,
                "strategy": "CONFIGURED_SLAB_CHART",
                "slabs": normalized_slabs,
                "effective_from": clean_eff,
                "is_active": clean_active,
                "notes": clean_notes,
                "created_by": verified_actor.user_id,
            }
        )
        public = to_public_rate_config(created)
        self._audit.safe_log_event(
            actor_id=verified_actor.user_id,
            actor_username=verified_actor.username,
            actor_role=verified_actor.role.value,
            action="configure_rate_chart",
            module="milk_rates",
            resource_id=public["id"],
            outcome=AuditOutcome.SUCCESS,
            metadata={
                "config_code": clean_code,
                "milk_type": clean_milk,
                "slab_count": len(normalized_slabs),
                "is_active": clean_active,
            },
        )
        return public

    def list_rate_configs(
        self,
        actor: ActorContext | None,
        *,
        milk_type: str | None = None,
        is_active: bool | None = None,
    ) -> list[dict[str, Any]]:
        """List configured rate rules and charts."""
        authorize(actor, Permission.MILK_RATES_READ, audit_service=self._audit, module="milk_rates")
        clean_milk = validate_milk_type(milk_type) if milk_type else None
        clean_active = validate_bool(is_active, "is_active") if is_active is not None else None
        docs = self._rates.list_configs(milk_type=clean_milk, is_active=clean_active)
        return [to_public_rate_config(doc) for doc in docs]

    def get_active_rate_config(
        self,
        actor: ActorContext | None,
        milk_type: str,
    ) -> dict[str, Any] | None:
        """Return active cooperative rate config for a milk type, or None."""
        authorize(actor, Permission.MILK_RATES_READ, audit_service=self._audit, module="milk_rates")
        clean_milk = validate_milk_type(milk_type)
        doc = self._rates.find_active_for_milk_type(clean_milk)
        return to_public_rate_config(doc) if doc is not None else None

    def resolve_applicable_rate(
        self,
        *,
        milk_type: str,
        fat_percent: Decimal,
        snf_percent: Decimal,
        manual_rate: Any = None,
    ) -> tuple[Decimal, str, str | None]:
        """Resolve applicable rate using explicit manual rate or active cooperative config."""
        if manual_rate is not None and str(manual_rate).strip() != "":
            return validate_rate_per_liter(manual_rate), "MANUAL", None

        config = self._rates.find_active_for_milk_type(milk_type)
        if config is None:
            raise ValidationError(
                f"No active cooperative rate chart is configured for {milk_type}. "
                "Configure a rate rule or enter an explicit applicable rate.",
                field="rate_per_liter",
            )

        strategy = config.get("strategy")
        if strategy == "CONFIGURED_LINEAR_FORMULA":
            base = from_decimal128(config["base_rate"], field_name="base_rate")
            fat_f = from_decimal128(config["fat_factor"], field_name="fat_factor")
            snf_f = from_decimal128(config["snf_factor"], field_name="snf_factor")
            min_r = from_decimal128(config["min_rate"], field_name="min_rate")
            raw_computed = add_money(
                add_money(base, multiply_money(fat_percent, fat_f)),
                multiply_money(snf_percent, snf_f),
            )
            # LEGACY_DR03_ROUNDING: existing 2-dp rounding preserved until DR-03 is resolved.
            computed = round_currency(raw_computed)
            final_rate = max(min_r, computed)
            return round_currency(final_rate), strategy, config["config_code"]

        if strategy == "CONFIGURED_SLAB_CHART":
            for slab in config.get("slabs", []):
                if (
                    Decimal(str(slab["fat_min"])) <= fat_percent <= Decimal(str(slab["fat_max"]))
                    and Decimal(str(slab["snf_min"])) <= snf_percent <= Decimal(str(slab["snf_max"]))
                ):
                    return (
                        round_currency(from_decimal128(slab["rate_per_liter"], field_name="rate_per_liter")),
                        strategy,
                        config["config_code"],
                    )
            raise ValidationError(
                f"FAT {fat_percent}% / SNF {snf_percent}% did not match any slab in active chart '{config['config_code']}'.",
                field="rate_per_liter",
            )

        raise ValidationError("Configured rate strategy is unsupported.", field="rate_per_liter")

    @staticmethod
    def calculate_amount(quantity_liters: Decimal, rate_per_liter: Decimal) -> Decimal:
        """Compute total monetary amount (LEGACY_DR03_ROUNDING preserved pending DR-03)."""
        return round_currency(multiply_money(quantity_liters, rate_per_liter))
