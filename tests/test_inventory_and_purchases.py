"""Tests for Phase 3 Feed Inventory, Suppliers, Feed Purchases, and Stock Adjustments."""

from unittest.mock import patch

import pytest

from src.core.exceptions import ConflictError, DatabaseError, ValidationError
from src.services.system_service import AppContainer


def test_inventory_creation_valuation_low_stock_and_updates(
    container: AppContainer,
    admin_actor,
) -> None:
    item = container.inventory_service.register_item(
        admin_actor,
        item_code="feed-001",
        name="High Protein Cattle Feed",
        category="CATTLE_FEED",
        unit="BAG",
        min_stock_level="10.00",
        initial_stock="8.00",
        unit_cost="1200.00",
    )
    assert item["item_code"] == "FEED-001"
    assert item["current_stock"] == 8.0
    assert item["stock_value"] == 9600.0
    assert item["is_low_stock"] is True

    with pytest.raises(ConflictError):
        container.inventory_service.register_item(
            admin_actor,
            item_code="FEED-001",
            name="Duplicate",
            category="CATTLE_FEED",
            unit="BAG",
        )

    low_list = container.inventory_service.search_items(admin_actor, low_stock_only=True)
    assert len(low_list) == 1

    updated = container.inventory_service.update_item(
        admin_actor,
        item["id"],
        min_stock_level="5.00",
    )
    assert updated["is_low_stock"] is False


def test_supplier_purchase_weighted_cost_and_duplicate_prevention(
    container: AppContainer,
    admin_actor,
) -> None:
    sup = container.supplier_service.register_supplier(
        admin_actor,
        supplier_code="SUP-01",
        name="Sahyadri Agro Feeds",
        contact_number="9876500001",
        address="MIDC Baramati",
    )
    item = container.inventory_service.register_item(
        admin_actor,
        item_code="FEED-002",
        name="Mineral Mixture",
        category="MINERAL_MIXTURE",
        unit="KG",
        min_stock_level="20",
        initial_stock="10",
        unit_cost="100.00",
    )

    purchase = container.feed_purchase_service.record_purchase(
        admin_actor,
        supplier_id=sup["id"],
        item_id=item["id"],
        quantity="10.00",
        unit_price="140.00",
        invoice_number="INV-2026-01",
        payment_status="PAID",
        payment_method="BANK_TRANSFER",
        purchase_datetime="2026-12-11",
        idempotency_key="pur-idem-001",
    )
    assert purchase["total_amount"] == 1400.0

    # Stock: 10 + 10 = 20; Weighted cost: (10*100 + 10*140)/20 = 120.00
    after_item = container.inventory_service.get_item(admin_actor, item["id"])
    assert after_item["current_stock"] == 20.0
    assert after_item["unit_cost"] == 120.0
    assert after_item["stock_value"] == 2400.0

    # Duplicate idempotency key rejected without changing stock
    with pytest.raises(ConflictError):
        container.feed_purchase_service.record_purchase(
            admin_actor,
            supplier_id=sup["id"],
            item_id=item["id"],
            quantity="5.00",
            unit_price="140.00",
            invoice_number="INV-2026-02",
            idempotency_key="pur-idem-001",
        )
    assert container.inventory_service.get_item(admin_actor, item["id"])["current_stock"] == 20.0

    # Duplicate supplier + invoice number rejected without changing stock
    with pytest.raises(ConflictError):
        container.feed_purchase_service.record_purchase(
            admin_actor,
            supplier_id=sup["id"],
            item_id=item["id"],
            quantity="5.00",
            unit_price="140.00",
            invoice_number="INV-2026-01",
        )
    assert container.inventory_service.get_item(admin_actor, item["id"])["current_stock"] == 20.0

    # Linked expense posted to finance
    fin = container.finance_service.get_financial_summary(admin_actor)
    assert fin["total_expense"] == 1400.0
    assert fin["bank_balance"] == -1400.0


def test_stock_adjustments_and_failure_rollback(
    container: AppContainer,
    admin_actor,
) -> None:
    sup = container.supplier_service.register_supplier(
        admin_actor,
        supplier_code="SUP-02",
        name="Kisan Feed Corp",
        contact_number="9876500002",
        address="Pune",
    )
    item = container.inventory_service.register_item(
        admin_actor,
        item_code="FEED-003",
        name="Dry Fodder Bale",
        category="FODDER",
        unit="UNIT",
        initial_stock="5.00",
        unit_cost="200.00",
    )

    # Negative adjustment exceeding stock rejected
    with pytest.raises(ValidationError):
        container.inventory_service.adjust_stock(
            admin_actor,
            item["id"],
            quantity_delta="-6.00",
            reason="Spoiled bales removed",
        )

    # Valid negative adjustment
    adj = container.inventory_service.adjust_stock(
        admin_actor,
        item["id"],
        quantity_delta="-2.00",
        reason="Moisture damage inspection",
    )
    assert adj["current_stock"] == 3.0

    # Failure during linked finance posting rolls back both purchase and stock!
    with patch.object(
        container.finance_service,
        "record_linked_entry",
        side_effect=DatabaseError("Simulated ledger failure"),
    ):
        with pytest.raises(DatabaseError):
            container.feed_purchase_service.record_purchase(
                admin_actor,
                supplier_id=sup["id"],
                item_id=item["id"],
                quantity="10.00",
                unit_price="220.00",
                payment_status="PAID",
                payment_method="CASH",
            )

    still_item = container.inventory_service.get_item(admin_actor, item["id"])
    assert still_item["current_stock"] == 3.0
    assert still_item["unit_cost"] == 200.0
    assert len(container.feed_purchase_service.list_purchases(admin_actor)) == 0
