"""Tests for Phase 3 Feed Sales, Atomic Stock Deduction, and Cancellation Restoration."""

from unittest.mock import patch

import pytest

from src.core.exceptions import ConflictError, DatabaseError, ValidationError
from src.services.system_service import AppContainer


def _setup_farmer_and_feed(container: AppContainer, admin_actor) -> tuple[dict, dict]:
    farmer = container.farmer_service.register_farmer(
        admin_actor,
        farmer_code="DM-F-501",
        full_name="Tukaram More",
        contact_number="9850000001",
        village="Baramati",
        address="Ward 1",
    )
    item = container.inventory_service.register_item(
        admin_actor,
        item_code="FEED-SALE-01",
        name="Sugras Cattle Feed",
        category="CATTLE_FEED",
        unit="BAG",
        min_stock_level="5",
        initial_stock="20",
        unit_cost="1000",
    )
    return farmer, item


def test_feed_sale_deducts_stock_and_records_partial_credit_and_cash(
    container: AppContainer,
    admin_actor,
) -> None:
    farmer, item = _setup_farmer_and_feed(container, admin_actor)

    # Partial payment sale: 5 bags @ 1100 = 5500; paid 2000 cash, 3500 credit due
    sale = container.feed_sale_service.record_feed_sale(
        admin_actor,
        farmer_id=farmer["id"],
        item_id=item["id"],
        quantity="5.00",
        unit_price="1100.00",
        payment_method="CASH",
        amount_paid="2000.00",
        sale_datetime="2026-12-11",
        idempotency_key="fs-idem-001",
    )
    assert sale["total_amount"] == 5500.0
    assert sale["amount_paid"] == 2000.0
    assert sale["balance_due"] == 3500.0
    assert sale["payment_status"] == "PARTIAL"

    # Stock deducted: 20 - 5 = 15
    assert container.inventory_service.get_item(admin_actor, item["id"])["current_stock"] == 15.0

    # Finance recorded cash income of 2000
    fin = container.finance_service.get_financial_summary(admin_actor)
    assert fin["total_income"] == 2000.0
    assert fin["cash_balance"] == 2000.0

    # Duplicate idempotency rejected without deducting stock again
    with pytest.raises(ConflictError):
        container.feed_sale_service.record_feed_sale(
            admin_actor,
            farmer_id=farmer["id"],
            item_id=item["id"],
            quantity="5.00",
            unit_price="1100.00",
            idempotency_key="fs-idem-001",
        )
    assert container.inventory_service.get_item(admin_actor, item["id"])["current_stock"] == 15.0


def test_feed_sale_rejects_insufficient_stock_and_compensates_on_db_failure(
    container: AppContainer,
    admin_actor,
) -> None:
    farmer, item = _setup_farmer_and_feed(container, admin_actor)

    # Requesting 25 when only 20 available
    with pytest.raises(ValidationError):
        container.feed_sale_service.record_feed_sale(
            admin_actor,
            farmer_id=farmer["id"],
            item_id=item["id"],
            quantity="25.00",
            unit_price="1100.00",
            payment_method="CREDIT",
        )
    assert container.inventory_service.get_item(admin_actor, item["id"])["current_stock"] == 20.0

    # Simulate failure after stock deduction -> stock must be restored via compensation
    with patch.object(
        container.feed_sale_service._sales,
        "create",
        side_effect=DatabaseError("Simulated insert error"),
    ):
        with pytest.raises(DatabaseError):
            container.feed_sale_service.record_feed_sale(
                admin_actor,
                farmer_id=farmer["id"],
                item_id=item["id"],
                quantity="4.00",
                unit_price="1100.00",
                payment_method="CREDIT",
            )
    assert container.inventory_service.get_item(admin_actor, item["id"])["current_stock"] == 20.0


def test_feed_sale_correction_and_cancellation_restores_stock_and_reverses_finance(
    container: AppContainer,
    admin_actor,
) -> None:
    farmer, item = _setup_farmer_and_feed(container, admin_actor)

    sale = container.feed_sale_service.record_feed_sale(
        admin_actor,
        farmer_id=farmer["id"],
        item_id=item["id"],
        quantity="6.00",
        unit_price="1100.00",
        payment_method="UPI",
    )
    assert container.inventory_service.get_item(admin_actor, item["id"])["current_stock"] == 14.0
    assert container.finance_service.get_financial_summary(admin_actor)["bank_balance"] == 6600.0

    # Correct quantity down 6 -> 4 (restores 2 bags; paid reduced to 4400)
    corrected = container.feed_sale_service.correct_or_cancel_sale(
        admin_actor,
        sale["id"],
        reason="Farmer took 4 bags instead of 6",
        quantity="4.00",
        amount_paid="4400.00",
    )
    assert corrected["status"] == "CORRECTED"
    assert container.inventory_service.get_item(admin_actor, item["id"])["current_stock"] == 16.0
    assert container.finance_service.get_financial_summary(admin_actor)["bank_balance"] == 4400.0

    # Cancel sale -> restores remaining 4 bags to 20 and cancels linked finance income
    cancelled = container.feed_sale_service.correct_or_cancel_sale(
        admin_actor,
        sale["id"],
        reason="Sale returned same day",
        cancel_sale=True,
    )
    assert cancelled["status"] == "CANCELLED"
    assert container.inventory_service.get_item(admin_actor, item["id"])["current_stock"] == 20.0
    assert container.finance_service.get_financial_summary(admin_actor)["bank_balance"] == 0.0
