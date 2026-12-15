"""Phase 5 End-to-End Business Workflow and Performance Integration Tests."""

from datetime import date, timedelta
from unittest.mock import patch

import pytest

from src.core.exceptions import ConflictError, ValidationError
from src.services.system_service import AppContainer


def test_e2e_workflows_a_through_e_and_batched_balance_perf(
    container: AppContainer,
    admin_actor,
) -> None:
    # --- Workflow A: Farmer and Milk Operations ---
    farmer = container.farmer_service.register_farmer(
        admin_actor,
        farmer_code="E2E-F-001",
        full_name="Mahesh Deshpande",
        contact_number="9812345670",
        village="Baramati",
        address="Plot 8",
        milk_types_supplied=["COW", "BUFFALO"],
    )
    container.milk_rate_service.configure_linear_rule(
        admin_actor,
        config_code="E2E-COW-RATE",
        milk_type="COW",
        base_rate="20.00",
        fat_factor="4.50",
        snf_factor="1.00",
        min_rate="25.00",
    )
    # Rate = 20 + 4.0*4.5 + 8.5*1.0 = 46.50 -> 10 L = 465.00
    coll = container.milk_collection_service.record_collection(
        admin_actor,
        farmer_id=farmer["id"],
        milk_type="COW",
        quantity_liters="10.00",
        fat_percent="4.00",
        snf_percent="8.50",
        collection_datetime="2026-11-01",
    )
    assert coll["total_amount"] == 465.0

    # Correct collection with reason -> 12 L @ 46.50 = 558.00
    corrected = container.milk_collection_service.correct_collection(
        admin_actor,
        coll["id"],
        reason="Verified digital scale weight",
        quantity_liters="12.00",
    )
    assert corrected["total_amount"] == 558.0

    msale = container.milk_sale_service.record_sale(
        admin_actor,
        milk_type="COW",
        quantity_liters="10.00",
        sale_rate_per_liter="54.00",
        buyer_name="Taluka Union",
        buyer_type="UNION",
        sale_datetime="2026-11-01",
    )
    assert msale["total_amount"] == 540.0

    ops_overview = container.report_service.get_operations_overview(admin_actor)
    assert ops_overview["collections"]["overall"]["total_amount"] == 558.0
    assert ops_overview["sales"]["overall"]["total_amount"] == 540.0

    # --- Workflow B: Inventory and Feed Operations ---
    item = container.inventory_service.register_item(
        admin_actor,
        item_code="E2E-FEED-01",
        name="Balanced Cattle Feed",
        category="CATTLE_FEED",
        unit="BAG",
        min_stock_level="5",
        initial_stock="0",
        unit_cost="0",
    )
    sup = container.supplier_service.register_supplier(
        admin_actor,
        supplier_code="E2E-SUP-01",
        name="Baramati Feed Mill",
        contact_number="9822001122",
        address="MIDC",
    )
    container.feed_purchase_service.record_purchase(
        admin_actor,
        supplier_id=sup["id"],
        item_id=item["id"],
        quantity="20.00",
        unit_price="1000.00",
        invoice_number="E2E-INV-1",
        payment_status="CREDIT",
        purchase_datetime="2026-11-01",
    )
    assert container.inventory_service.get_item(admin_actor, item["id"])["current_stock"] == 20.0

    # Credit feed sale of 1 bag @ 200 -> stock 19; farmer feed credit due = 200.00
    fsale_credit = container.feed_sale_service.record_feed_sale(
        admin_actor,
        farmer_id=farmer["id"],
        item_id=item["id"],
        quantity="1.00",
        unit_price="200.00",
        payment_method="CREDIT",
        sale_datetime="2026-11-01",
    )
    assert container.inventory_service.get_item(admin_actor, item["id"])["current_stock"] == 19.0

    # Insufficient stock rejected
    with pytest.raises(ValidationError):
        container.feed_sale_service.record_feed_sale(
            admin_actor,
            farmer_id=farmer["id"],
            item_id=item["id"],
            quantity="50.00",
            unit_price="200.00",
            payment_method="CASH",
        )

    # Second sale cancelled -> stock restored back to 19
    fsale_cancel = container.feed_sale_service.record_feed_sale(
        admin_actor,
        farmer_id=farmer["id"],
        item_id=item["id"],
        quantity="4.00",
        unit_price="200.00",
        payment_method="CASH",
        sale_datetime="2026-11-01",
    )
    assert container.inventory_service.get_item(admin_actor, item["id"])["current_stock"] == 15.0
    container.feed_sale_service.correct_or_cancel_sale(
        admin_actor,
        fsale_cancel["id"],
        reason="Cancelled order before loading",
        cancel_sale=True,
    )
    assert container.inventory_service.get_item(admin_actor, item["id"])["current_stock"] == 19.0

    # --- Workflow C: Farmer Payments ---
    # Net due = 558.00 (milk) - 200.00 (credit feed) = 358.00
    bal = container.farmer_payment_service.get_farmer_balance(admin_actor, farmer["id"])
    assert bal["net_payable_balance"] == 358.0

    p1 = container.farmer_payment_service.record_payment(
        admin_actor,
        farmer_id=farmer["id"],
        amount="200.00",
        payment_method="CASH",
        payment_datetime="2026-11-02",
        idempotency_key="e2e-pay-1",
    )
    assert p1["outstanding_after"] == 158.0

    with pytest.raises(ConflictError):
        container.farmer_payment_service.record_payment(
            admin_actor,
            farmer_id=farmer["id"],
            amount="158.00",
            payment_method="CASH",
            idempotency_key="e2e-pay-1",
        )
    with pytest.raises(ValidationError):
        container.farmer_payment_service.record_payment(
            admin_actor,
            farmer_id=farmer["id"],
            amount="200.00",
            payment_method="CASH",
        )

    p2 = container.farmer_payment_service.record_payment(
        admin_actor,
        farmer_id=farmer["id"],
        amount="158.00",
        payment_method="BANK_TRANSFER",
        payment_datetime="2026-11-02",
    )
    assert p2["outstanding_after"] == 0.0
    assert container.farmer_payment_service.get_farmer_balance(admin_actor, farmer["id"])["net_payable_balance"] == 0.0

    # --- Workflow D: Financial Management ---
    inc = container.finance_service.record_transaction(
        admin_actor,
        tx_type="INCOME",
        category="MILK_SALE",
        account_type="BANK",
        amount="2000.00",
        description="Union settlement",
        transaction_datetime="2026-11-02",
    )
    exp = container.finance_service.record_transaction(
        admin_actor,
        tx_type="EXPENSE",
        category="TRANSPORT",
        account_type="CASH",
        amount="300.00",
        description="Milk van fuel",
        transaction_datetime="2026-11-02",
    )
    container.finance_service.correct_transaction(
        admin_actor,
        exp["id"],
        reason="Updated fuel receipt",
        amount="250.00",
    )
    fin_summary = container.finance_service.get_financial_summary(admin_actor)
    # Cash out: 200 (p1) + 250 (fuel) = -450; Bank: +2000 - 158 (p2) = 1842
    assert fin_summary["cash_balance"] == -450.0
    assert fin_summary["bank_balance"] == 1842.0
    assert fin_summary["net_balance"] == 1392.0

    # --- Workflow E: Intelligence & AI ---
    # Add 18 more days (19 distinct days total) so ML forecasting runs end-to-end
    start_d = date(2026, 11, 2)
    for idx in range(18):
        d_str = (start_d + timedelta(days=idx)).isoformat()
        container.milk_collection_service.record_collection(
            admin_actor,
            farmer_id=farmer["id"],
            milk_type="COW",
            quantity_liters=f"{15.0 + (idx % 5) * 2.0:.2f}",
            fat_percent="4.20",
            snf_percent="8.50",
            collection_datetime=d_str,
        )

    analytics = container.analytics_service.get_dashboard_analytics(admin_actor, granularity="daily")
    assert analytics["has_sufficient_data"] is True

    fc = container.forecasting_service.train_and_forecast(
        admin_actor,
        target_domain="MILK_COLLECTION_VOLUME",
        horizon_days=5,
        register_model=True,
    )
    assert fc["status"] == "COMPLETED"
    assert fc["model_version"] == 1
    assert len(fc["shap_global_importance"]) == 12

    sim = container.simulation_service.simulate_milk_economics(
        admin_actor,
        volume_change_percent="10.0",
        collection_rate_change_percent="5.0",
    )
    assert sim["is_hypothetical"] is True
    assert sim["production_data_modified"] is False

    ai = container.ai_decision_service.get_recommendations(admin_actor)
    assert ai["advisory_only"] is True
    assert ai["recommendation_count"] >= 1

    # --- Performance Check: O(1) batched queries for list_outstanding_balances ---
    for i in range(5):
        container.farmer_service.register_farmer(
            admin_actor,
            farmer_code=f"PERF-F-{i}",
            full_name=f"Perf Farmer {i}",
            contact_number=f"980000100{i}",
            village="Satara",
            address="Lane",
        )
    with patch.object(
        container.farmer_payment_service._collections,
        "search",
        wraps=container.farmer_payment_service._collections.search,
    ) as spy_coll:
        balances = container.farmer_payment_service.list_outstanding_balances(admin_actor)
        assert len(balances) == 6
        assert spy_coll.call_count == 1  # Batched single query instead of 6 queries!
