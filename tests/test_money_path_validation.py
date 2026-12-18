"""Unit tests for monetary boundary rejection of floats/non-finite/legacy-double across services."""

from decimal import Decimal
import pytest

from src.core.exceptions import ValidationError
from src.services.system_service import AppContainer


@pytest.mark.parametrize("bad_money", [42.5, float("nan"), float("inf"), True, "1" * 35])
def test_migrated_services_reject_float_bool_non_finite_and_excess_precision(
    container: AppContainer,
    admin_actor,
    bad_money,
):
    farmer = container.farmer_service.register_farmer(
        admin_actor,
        farmer_code="FM01",
        full_name="Test Farmer",
        contact_number="9876543210",
        village="Test Village",
        address="Test Address",
    )
    item = container.inventory_service.register_item(
        admin_actor,
        item_code="ITM01",
        name="Feed A",
        category="CATTLE_FEED",
        unit="BAG",
        initial_stock="10.00",
        unit_cost="500.00",
    )
    sup = container.supplier_service.register_supplier(
        admin_actor,
        supplier_code="SUP01",
        name="Test Supplier",
        contact_number="9876543211",
        address="Supplier Address",
    )

    with pytest.raises(ValidationError):
        container.milk_rate_service.configure_linear_rule(
            admin_actor,
            config_code="R-BAD",
            milk_type="COW",
            base_rate=bad_money,
            fat_factor="5.00",
            snf_factor="1.00",
        )
    with pytest.raises(ValidationError):
        container.milk_collection_service.record_collection(
            admin_actor,
            farmer_id=farmer["id"],
            milk_type="COW",
            quantity_liters="10.00",
            fat_percent="4.0",
            snf_percent="8.5",
            manual_rate=bad_money,
        )
    with pytest.raises(ValidationError):
        container.milk_sale_service.record_sale(
            admin_actor,
            milk_type="COW",
            quantity_liters="10.00",
            sale_rate_per_liter=bad_money,
            buyer_name="Buyer A",
        )
    with pytest.raises(ValidationError):
        container.inventory_service.register_item(
            admin_actor,
            item_code="ITM-BAD",
            name="Feed Bad",
            category="CATTLE_FEED",
            unit="BAG",
            unit_cost=bad_money,
        )
    with pytest.raises(ValidationError):
        container.feed_purchase_service.record_purchase(
            admin_actor,
            supplier_id=sup["id"],
            item_id=item["id"],
            quantity="2.00",
            unit_price=bad_money,
            payment_status="CREDIT",
        )
    with pytest.raises(ValidationError):
        container.feed_sale_service.record_feed_sale(
            admin_actor,
            farmer_id=farmer["id"],
            item_id=item["id"],
            quantity="1.00",
            unit_price=bad_money,
            payment_method="CREDIT",
        )
    with pytest.raises(ValidationError):
        container.finance_service.record_transaction(
            admin_actor,
            tx_type="INCOME",
            category="OTHER_INCOME",
            account_type="CASH",
            amount=bad_money,
            description="Bad money test",
        )


def test_legacy_float_record_rejected_on_read(container: AppContainer, admin_actor, fake_db):
    from bson import ObjectId

    farmer = container.farmer_service.register_farmer(
        admin_actor,
        farmer_code="FM02",
        full_name="Legacy Test",
        contact_number="9876543212",
        village="Test Village",
        address="Test Address",
    )
    fake_db["milk_collections"].insert_one(
        {
            "_id": ObjectId(),
            "collection_ref": "MC-LEGACY-1",
            "farmer_id": ObjectId(farmer["id"]),
            "farmer_code": "FM02",
            "farmer_name": "Legacy Test",
            "collection_datetime": "2026-01-01T00:00:00Z",
            "collection_date": "2026-01-01",
            "shift": "MORNING",
            "milk_type": "COW",
            "quantity_liters": 10.0,
            "fat_percent": 4.0,
            "snf_percent": 8.0,
            "rate_per_liter": 40.0,
            "total_amount": 400.0,
            "rate_source": "MANUAL",
            "operator_id": admin_actor.user_id,
            "operator_username": admin_actor.username,
            "status": "RECORDED",
        }
    )
    with pytest.raises(ValidationError):
        container.milk_collection_service.list_collections(admin_actor)
    with pytest.raises(ValidationError):
        container.farmer_payment_service.get_farmer_balance(admin_actor, farmer["id"])
