"""Tests for Phase 2 Milk Collection, Configurable Rates, Corrections, and Audit."""

from decimal import Decimal
import pytest

from src.core.exceptions import NotFoundError, ValidationError
from src.services.system_service import AppContainer


def _create_sample_farmer(container: AppContainer, admin_actor, code: str = "F201") -> dict:
    return container.farmer_service.register_farmer(
        admin_actor,
        farmer_code=code,
        full_name="Ganesh Kulkarni",
        contact_number="9899999999",
        village="Satara",
        address="Main Road",
        milk_types_supplied=["COW", "BUFFALO"],
    )


def test_collection_requires_configured_rate_or_explicit_rate(
    container: AppContainer,
    admin_actor,
) -> None:
    farmer = _create_sample_farmer(container, admin_actor)

    # Without configured rate rule or manual rate, system must NOT invent an arbitrary rate
    with pytest.raises(ValidationError):
        container.milk_collection_service.record_collection(
            admin_actor,
            farmer_id=farmer["id"],
            milk_type="COW",
            quantity_liters="10",
            fat_percent="4.2",
            snf_percent="8.5",
        )


def test_collection_with_manual_rate_and_decimal_precision(
    container: AppContainer,
    admin_actor,
) -> None:
    farmer = _create_sample_farmer(container, admin_actor)

    entry = container.milk_collection_service.record_collection(
        admin_actor,
        farmer_id=farmer["id"],
        milk_type="COW",
        quantity_liters="12.35",
        fat_percent="4.3",
        snf_percent="8.6",
        shift="EVENING",
        collection_datetime="2026-12-10",
        manual_rate="42.55",
    )
    assert entry["farmer_code"] == "F201"
    assert entry["collection_date"] == "2026-12-10"
    assert entry["shift"] == "EVENING"
    assert entry["rate_source"] == "MANUAL"
    assert entry["rate_per_liter"] == Decimal("42.55")
    # 12.35 * 42.55 = 525.4925 -> 525.49
    assert entry["total_amount"] == Decimal("525.49")


def test_collection_with_configured_linear_and_slab_rules(
    container: AppContainer,
    admin_actor,
) -> None:
    farmer = _create_sample_farmer(container, admin_actor)

    # Configure cooperative linear formula for COW: base 20 + fat*4.5 + snf*1.0
    container.milk_rate_service.configure_linear_rule(
        admin_actor,
        config_code="COW-LIN-2026",
        milk_type="COW",
        base_rate="20.00",
        fat_factor="4.50",
        snf_factor="1.00",
        min_rate="25.00",
    )

    cow_entry = container.milk_collection_service.record_collection(
        admin_actor,
        farmer_id=farmer["id"],
        milk_type="COW",
        quantity_liters="10.00",
        fat_percent="4.00",
        snf_percent="8.50",
    )
    # 20 + (4*4.5) + (8.5*1) = 46.50 -> 10 * 46.50 = 465.00
    assert cow_entry["rate_source"] == "CONFIGURED_LINEAR_FORMULA"
    assert cow_entry["rate_config_code"] == "COW-LIN-2026"
    assert cow_entry["rate_per_liter"] == 46.5
    assert cow_entry["total_amount"] == 465.0

    # Configure slab chart for BUFFALO
    container.milk_rate_service.configure_slab_chart(
        admin_actor,
        config_code="BUF-SLAB-2026",
        milk_type="BUFFALO",
        slabs=[
            {"fat_min": "6.0", "fat_max": "7.5", "snf_min": "8.5", "snf_max": "9.5", "rate_per_liter": "62.00"},
            {"fat_min": "7.51", "fat_max": "10.0", "snf_min": "8.5", "snf_max": "10.0", "rate_per_liter": "68.50"},
        ],
    )
    buf_entry = container.milk_collection_service.record_collection(
        admin_actor,
        farmer_id=farmer["id"],
        milk_type="BUFFALO",
        quantity_liters="8.00",
        fat_percent="7.00",
        snf_percent="9.00",
    )
    assert buf_entry["rate_source"] == "CONFIGURED_SLAB_CHART"
    assert buf_entry["rate_per_liter"] == 62.0
    assert buf_entry["total_amount"] == 496.0


def test_collection_rejects_invalid_quantity_fat_snf_rate_and_missing_farmer(
    container: AppContainer,
    admin_actor,
) -> None:
    farmer = _create_sample_farmer(container, admin_actor)

    with pytest.raises(NotFoundError):
        container.milk_collection_service.record_collection(
            admin_actor,
            farmer_id="507f1f77bcf86cd799439011",
            milk_type="COW",
            quantity_liters="5",
            fat_percent="4.0",
            snf_percent="8.5",
            manual_rate="40",
        )

    for bad_qty in ("0", "-5", "abc", None):
        with pytest.raises(ValidationError):
            container.milk_collection_service.record_collection(
                admin_actor,
                farmer_id=farmer["id"],
                milk_type="COW",
                quantity_liters=bad_qty,
                fat_percent="4.0",
                snf_percent="8.5",
                manual_rate="40",
            )

    for bad_fat in ("0", "-1.2", "18.5", "105"):
        with pytest.raises(ValidationError):
            container.milk_collection_service.record_collection(
                admin_actor,
                farmer_id=farmer["id"],
                milk_type="COW",
                quantity_liters="5",
                fat_percent=bad_fat,
                snf_percent="8.5",
                manual_rate="40",
            )

    for bad_snf in ("1.5", "18.0", "-3"):
        with pytest.raises(ValidationError):
            container.milk_collection_service.record_collection(
                admin_actor,
                farmer_id=farmer["id"],
                milk_type="COW",
                quantity_liters="5",
                fat_percent="4.0",
                snf_percent=bad_snf,
                manual_rate="40",
            )

    with pytest.raises(ValidationError):
        container.milk_collection_service.record_collection(
            admin_actor,
            farmer_id=farmer["id"],
            milk_type="COW",
            quantity_liters="5",
            fat_percent="4.0",
            snf_percent="8.5",
            manual_rate="-10",
        )


def test_collection_correction_voiding_and_audit_trail(
    container: AppContainer,
    admin_actor,
) -> None:
    farmer = _create_sample_farmer(container, admin_actor)
    entry = container.milk_collection_service.record_collection(
        admin_actor,
        farmer_id=farmer["id"],
        milk_type="COW",
        quantity_liters="10.00",
        fat_percent="4.0",
        snf_percent="8.5",
        manual_rate="40.00",
    )

    # Missing/short correction reason rejected
    with pytest.raises(ValidationError):
        container.milk_collection_service.correct_collection(
            admin_actor,
            entry["id"],
            reason="fix",
            quantity_liters="11.00",
        )

    corrected = container.milk_collection_service.correct_collection(
        admin_actor,
        entry["id"],
        reason="Weighing scale recalibration verified",
        quantity_liters="11.00",
        manual_rate="41.00",
    )
    assert corrected["status"] == "CORRECTED"
    assert corrected["total_amount"] == 451.0
    assert len(corrected["correction_history"]) == 1
    assert corrected["correction_history"][0]["total_amount"] == 400.0

    # Voiding preserves record with VOIDED status and blocks further edits
    voided = container.milk_collection_service.correct_collection(
        admin_actor,
        entry["id"],
        reason="Duplicate entry entered in morning shift",
        void_record=True,
    )
    assert voided["status"] == "VOIDED"
    assert len(voided["correction_history"]) == 2

    with pytest.raises(ValidationError):
        container.milk_collection_service.correct_collection(
            admin_actor,
            entry["id"],
            reason="Attempt edit after void",
            quantity_liters="12.00",
        )

    events = container.audit_service.list_events(admin_actor, module="milk_collections", limit=20)
    actions = {e["action"] for e in events}
    assert {"record_milk_collection", "correct_milk_collection", "void_milk_collection"}.issubset(actions)
