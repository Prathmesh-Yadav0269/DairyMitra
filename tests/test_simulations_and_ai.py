"""Tests for Phase 4 What-If Simulations and Grounded AI Decision Support."""

from datetime import date, timedelta

from src.services.system_service import AppContainer


def test_what_if_simulations_never_modify_production_data(
    container: AppContainer,
    admin_actor,
) -> None:
    farmer = container.farmer_service.register_farmer(
        admin_actor,
        farmer_code="SIM-F1",
        full_name="Sim Farmer",
        contact_number="9888000001",
        village="Satara",
        address="Road 1",
    )
    item = container.inventory_service.register_item(
        admin_actor,
        item_code="SIM-FEED-01",
        name="Sim Feed",
        category="CATTLE_FEED",
        unit="BAG",
        min_stock_level="15",
        initial_stock="10",
        unit_cost="1000",
    )
    container.milk_collection_service.record_collection(
        admin_actor,
        farmer_id=farmer["id"],
        milk_type="COW",
        quantity_liters="100.00",
        fat_percent="4.2",
        snf_percent="8.5",
        manual_rate="40.00",
        collection_datetime="2026-12-10",
    )
    container.milk_sale_service.record_sale(
        admin_actor,
        milk_type="COW",
        quantity_liters="100.00",
        sale_rate_per_liter="50.00",
        buyer_name="Dairy Buyer",
        sale_datetime="2026-12-10",
    )
    container.feed_sale_service.record_feed_sale(
        admin_actor,
        farmer_id=farmer["id"],
        item_id=item["id"],
        quantity="2.00",
        unit_price="1100.00",
        payment_method="CASH",
        sale_datetime="2026-12-10",
    )

    sim_milk = container.simulation_service.simulate_milk_economics(
        admin_actor,
        volume_change_percent="20.0",
        collection_rate_change_percent="10.0",
        sale_rate_change_percent="10.0",
    )
    assert sim_milk["is_hypothetical"] is True
    assert sim_milk["production_data_modified"] is False
    assert sim_milk["baseline"]["farmer_payout"] == 4000.0
    assert sim_milk["simulated"]["farmer_payout"] == 5280.0
    assert sim_milk["simulated"]["milk_sale_revenue"] == 6600.0

    sim_feed = container.simulation_service.simulate_feed_inventory_impact(
        admin_actor,
        demand_change_percent="50.0",
        purchase_price_change_percent="10.0",
        planning_days=10,
    )
    assert sim_feed["is_hypothetical"] is True
    assert sim_feed["baseline_valuation"] == 8000.0
    assert sim_feed["simulated_valuation"] == 8800.0
    assert sim_feed["item_projections"][0]["projected_shortfall"] == 22.0

    sim_fin = container.simulation_service.simulate_financial_budget(
        admin_actor,
        income_change_percent="10.0",
        expense_change_percent="0.0",
    )
    assert sim_fin["baseline"]["total_income"] == 2200.0
    assert sim_fin["simulated"]["total_income"] == 2420.0

    # Confirm actual production records were completely untouched by simulations
    assert container.inventory_service.get_item(admin_actor, item["id"])["current_stock"] == 8.0
    assert len(container.milk_collection_service.list_collections(admin_actor)) == 1
    assert len(container.milk_sale_service.list_sales(admin_actor)) == 1


def test_ai_recommendations_grounded_and_advisory_only(
    container: AppContainer,
    admin_actor,
) -> None:
    farmer = container.farmer_service.register_farmer(
        admin_actor,
        farmer_code="AI-F1",
        full_name="AI Farmer",
        contact_number="9877000001",
        village="Kolhapur",
        address="Lane 5",
    )
    # Low-stock item
    container.inventory_service.register_item(
        admin_actor,
        item_code="AI-LOW-01",
        name="Low Stock Feed",
        category="CATTLE_FEED",
        unit="BAG",
        min_stock_level="20",
        initial_stock="5",
        unit_cost="1000",
    )
    # Seed drop in milk supply and FAT% between early and recent days
    base = date(2026, 12, 1)
    for d in range(4):
        container.milk_collection_service.record_collection(
            admin_actor,
            farmer_id=farmer["id"],
            milk_type="COW",
            quantity_liters="40.00",
            fat_percent="4.80",
            snf_percent="8.50",
            manual_rate="45.00",
            collection_datetime=(base + timedelta(days=d)).isoformat(),
        )
    for d in range(4, 8):
        container.milk_collection_service.record_collection(
            admin_actor,
            farmer_id=farmer["id"],
            milk_type="COW",
            quantity_liters="20.00",
            fat_percent="4.00",
            snf_percent="8.40",
            manual_rate="45.00",
            collection_datetime=(base + timedelta(days=d)).isoformat(),
        )
    # Add an expense creating negative cashflow and unpaid dues > net balance
    container.finance_service.record_transaction(
        admin_actor,
        tx_type="EXPENSE",
        category="UTILITIES",
        account_type="CASH",
        amount="500.00",
        description="Plant power bill",
        transaction_datetime="2026-12-08",
    )

    advice = container.ai_decision_service.get_recommendations(admin_actor)
    assert advice["advisory_only"] is True
    assert advice["auto_execution_enabled"] is False
    categories = {r["category"] for r in advice["recommendations"]}
    assert "INVENTORY_REPLENISHMENT" in categories
    assert "MILK_COLLECTION_TREND" in categories
    assert "MILK_QUALITY_ALERT" in categories
    assert "FARMER_SUPPLY_DROP" in categories
    assert "FINANCIAL_ANOMALY" in categories
    assert all(r["requires_human_approval"] is True for r in advice["recommendations"])
