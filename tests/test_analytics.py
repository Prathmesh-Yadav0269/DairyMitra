"""Tests for Phase 4 Historical Analytics & Operational Dashboards."""

from src.services.system_service import AppContainer


def test_analytics_handles_empty_database_without_fake_data(
    container: AppContainer,
    admin_actor,
) -> None:
    dash = container.analytics_service.get_dashboard_analytics(admin_actor)
    assert dash["has_sufficient_data"] is False
    assert dash["kpis"]["total_milk_collected_liters"] == 0.0
    assert dash["kpis"]["total_income"] == 0.0
    assert dash["collection_trends"] == []
    assert dash["period_comparison"]["has_sufficient_data"] is False


def test_analytics_aggregations_and_granularities(
    container: AppContainer,
    admin_actor,
) -> None:
    f1 = container.farmer_service.register_farmer(
        admin_actor,
        farmer_code="ANA-F1",
        full_name="Farmer One",
        contact_number="9811000001",
        village="Satara",
        address="Lane 1",
    )
    f2 = container.farmer_service.register_farmer(
        admin_actor,
        farmer_code="ANA-F2",
        full_name="Farmer Two",
        contact_number="9811000002",
        village="Satara",
        address="Lane 2",
    )

    container.milk_collection_service.record_collection(
        admin_actor,
        farmer_id=f1["id"],
        milk_type="COW",
        shift="MORNING",
        quantity_liters="10.00",
        fat_percent="4.00",
        snf_percent="8.50",
        manual_rate="40.00",
        collection_datetime="2026-11-01",
    )
    container.milk_collection_service.record_collection(
        admin_actor,
        farmer_id=f2["id"],
        milk_type="BUFFALO",
        shift="EVENING",
        quantity_liters="20.00",
        fat_percent="7.00",
        snf_percent="9.00",
        manual_rate="60.00",
        collection_datetime="2026-12-02",
    )
    container.milk_sale_service.record_sale(
        admin_actor,
        milk_type="BUFFALO",
        quantity_liters="15.00",
        sale_rate_per_liter="65.00",
        buyer_name="City Dairy",
        sale_datetime="2026-12-02",
    )
    container.finance_service.record_transaction(
        admin_actor,
        tx_type="INCOME",
        category="MILK_SALE",
        account_type="BANK",
        amount="975.00",
        description="City Dairy receipt",
        transaction_datetime="2026-12-02",
    )

    monthly = container.analytics_service.get_dashboard_analytics(
        admin_actor,
        granularity="monthly",
    )
    assert monthly["has_sufficient_data"] is True
    assert monthly["kpis"]["total_milk_collected_liters"] == 30.0
    assert monthly["kpis"]["total_milk_sold_liters"] == 15.0
    assert monthly["kpis"]["avg_fat"] == 6.0
    assert len(monthly["collection_trends"]) == 2
    assert monthly["collection_trends"][0]["period"] == "2026-11"
    assert monthly["collection_trends"][1]["period"] == "2026-12"
    assert len(monthly["shift_comparison"]) == 2
    assert len(monthly["milk_type_analysis"]) == 2
    assert monthly["farmer_production"][0]["farmer_code"] == "ANA-F2"
    assert monthly["period_comparison"]["has_sufficient_data"] is True
    assert monthly["period_comparison"]["change_percent"] == 100.0

    yearly = container.analytics_service.get_dashboard_analytics(
        admin_actor,
        granularity="yearly",
    )
    assert len(yearly["collection_trends"]) == 1
    assert yearly["collection_trends"][0]["period"] == "2026"
