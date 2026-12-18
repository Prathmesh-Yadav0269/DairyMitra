"""Tests for Phase 2 Milk Sales Management, Independence, Corrections, and Audit."""

from decimal import Decimal
import pytest

from src.core.exceptions import ValidationError
from src.services.system_service import AppContainer


def test_record_sale_independent_of_collections_and_calculates_amount(
    container: AppContainer,
    admin_actor,
) -> None:
    # No milk collections exist yet; recording a sale still works independently
    sale = container.milk_sale_service.record_sale(
        admin_actor,
        milk_type="BUFFALO",
        quantity_liters="15.50",
        sale_rate_per_liter="64.25",
        buyer_name="Shree Dairy Parlour",
        buyer_type="BULK",
        buyer_contact="9812345678",
        sale_datetime="2026-12-10",
    )
    assert sale["sale_ref"].startswith("MS-20261210-")
    assert sale["status"] == "RECORDED"
    # 15.50 * 64.25 = 995.875 -> 995.88
    assert sale["total_amount"] == Decimal("995.88")

    listed = container.milk_sale_service.list_sales(admin_actor, query_text="Shree")
    assert len(listed) == 1
    assert listed[0]["id"] == sale["id"]


def test_sale_rejects_invalid_quantity_or_rate(
    container: AppContainer,
    admin_actor,
) -> None:
    for bad_qty in ("0", "-10", "xyz"):
        with pytest.raises(ValidationError):
            container.milk_sale_service.record_sale(
                admin_actor,
                milk_type="COW",
                quantity_liters=bad_qty,
                sale_rate_per_liter="50.00",
                buyer_name="Walk-in Customer",
            )

    for bad_rate in ("0", "-5", "abc"):
        with pytest.raises(ValidationError):
            container.milk_sale_service.record_sale(
                admin_actor,
                milk_type="COW",
                quantity_liters="5.00",
                sale_rate_per_liter=bad_rate,
                buyer_name="Walk-in Customer",
            )


def test_sale_correction_cancellation_and_audit(
    container: AppContainer,
    admin_actor,
) -> None:
    sale = container.milk_sale_service.record_sale(
        admin_actor,
        milk_type="COW",
        quantity_liters="10.00",
        sale_rate_per_liter="50.00",
        buyer_name="Local Booth",
        buyer_type="RETAIL",
    )

    corrected = container.milk_sale_service.correct_sale(
        admin_actor,
        sale["id"],
        reason="Buyer requested updated crate quantity",
        quantity_liters="12.00",
        sale_rate_per_liter="52.00",
    )
    assert corrected["status"] == "CORRECTED"
    assert corrected["total_amount"] == 624.0
    assert len(corrected["correction_history"]) == 1

    cancelled = container.milk_sale_service.correct_sale(
        admin_actor,
        sale["id"],
        reason="Order cancelled before dispatch",
        cancel_sale=True,
    )
    assert cancelled["status"] == "CANCELLED"
    assert len(cancelled["correction_history"]) == 2

    with pytest.raises(ValidationError):
        container.milk_sale_service.correct_sale(
            admin_actor,
            sale["id"],
            reason="Cannot edit after cancel",
            quantity_liters="8.00",
        )

    events = container.audit_service.list_events(admin_actor, module="milk_sales", limit=20)
    actions = {e["action"] for e in events}
    assert {"record_milk_sale", "correct_milk_sale", "cancel_milk_sale"}.issubset(actions)
