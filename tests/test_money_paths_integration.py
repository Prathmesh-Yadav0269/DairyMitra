"""Real-MongoDB integration tests for Decimal128 persistence and $jsonSchema enforcement."""

from decimal import Decimal
import os
import pytest
from bson import ObjectId
from bson.decimal128 import Decimal128
from pymongo import MongoClient
from pymongo.errors import WriteError

from src.config.settings import Settings
from src.core.exceptions import ValidationError
from src.db.connection import MongoDatabaseManager
from src.services.system_service import build_container


@pytest.fixture
def real_mongo_container(tmp_path):
    uri = os.environ.get("MONGODB_URI", "mongodb://127.0.0.1:27017")
    db_name = f"dairymitra_test_money_paths_{os.getpid()}"
    settings = Settings(
        app_env="test",
        app_name="DairyMitra-MoneyPaths",
        app_secret_key="money-paths-secret-key-at-least-32-chars",
        default_language="en",
        mongodb_uri=uri,
        mongodb_db_name=db_name,
        session_ttl_minutes=60,
        bcrypt_rounds=4,
        password_min_length=8,
        max_failed_login_attempts=5,
        lockout_minutes=15,
        log_level="WARNING",
        model_artifacts_dir=str(tmp_path / "models_store"),
    )
    client = MongoClient(uri, tz_aware=True, serverSelectionTimeoutMS=3000)
    client.admin.command("ping")
    client.drop_database(db_name)
    db_manager = MongoDatabaseManager(settings, client=client)
    container = build_container(settings=settings, db_manager=db_manager, init_indexes=True)
    container.user_service.bootstrap_initial_admin(
        username="admin_mp",
        password="AdminPass123",
        full_name="Money Paths Admin",
        email="admin@moneypaths.local",
    )
    actor = container.auth_service.login("admin_mp", "AdminPass123").actor
    try:
        yield container, actor, client[db_name]
    finally:
        client.drop_database(db_name)
        client.close()


@pytest.mark.integration
def test_schema_validators_reject_float_across_all_monetary_collections(real_mongo_container):
    _, _, db = real_mongo_container
    float_probes = [
        ("milk_rate_configs", {"config_code": "BAD-LIN", "base_rate": 20.0}),
        (
            "milk_rate_configs",
            {"config_code": "BAD-SLAB", "slabs": [{"rate_per_liter": 40.0}]},
        ),
        ("milk_collections", {"collection_ref": "BAD-MC", "total_amount": 400.0}),
        ("milk_sales", {"sale_ref": "BAD-MS", "total_amount": 500.0}),
        ("inventory_items", {"item_code": "BAD-ITM", "unit_cost": 100.0}),
        ("feed_purchases", {"purchase_ref": "BAD-FP", "total_amount": 200.0}),
        ("feed_sales", {"sale_ref": "BAD-FS", "balance_due": 50.0}),
        ("farmer_payments", {"payment_ref": "BAD-FPY", "amount": 100.0}),
        ("financial_transactions", {"transaction_ref": "BAD-FIN", "amount": 100.0}),
    ]
    for coll_name, doc in float_probes:
        with pytest.raises(WriteError):
            db[coll_name].insert_one(doc)


@pytest.mark.integration
def test_end_to_end_money_paths_persist_decimal128_and_return_decimal(real_mongo_container):
    container, actor, db = real_mongo_container

    farmer = container.farmer_service.register_farmer(
        actor,
        farmer_code="SYN100",
        full_name="Synthetic Farmer",
        contact_number="9876500100",
        village="Synthetic Village",
        address="Synthetic Address",
    )
    rate_cfg = container.milk_rate_service.configure_linear_rule(
        actor,
        config_code="COW-SYN-1",
        milk_type="COW",
        base_rate="20.00",
        fat_factor="5.00",
        snf_factor="1.00",
        min_rate="25.00",
    )
    assert isinstance(rate_cfg["base_rate"], Decimal)

    coll = container.milk_collection_service.record_collection(
        actor,
        farmer_id=farmer["id"],
        milk_type="COW",
        quantity_liters="10.00",
        fat_percent="4.0",
        snf_percent="8.0",
        manual_rate="48.00",
    )
    assert isinstance(coll["total_amount"], Decimal)
    assert coll["total_amount"] == Decimal("480.00")

    msale = container.milk_sale_service.record_sale(
        actor,
        milk_type="COW",
        quantity_liters="5.00",
        sale_rate_per_liter="52.00",
        buyer_name="Dairy Buyer",
    )
    assert isinstance(msale["total_amount"], Decimal)
    assert msale["total_amount"] == Decimal("260.00")

    item = container.inventory_service.register_item(
        actor,
        item_code="FEED-SYN-1",
        name="Synthetic Feed",
        category="CATTLE_FEED",
        unit="BAG",
        initial_stock="10.00",
        unit_cost="500.00",
    )
    assert isinstance(item["unit_cost"], Decimal)
    assert isinstance(item["stock_value"], Decimal)

    sup = container.supplier_service.register_supplier(
        actor,
        supplier_code="SUP-SYN-1",
        name="Synthetic Supplier",
        contact_number="9876500101",
        address="Supplier Addr",
    )
    purchase = container.feed_purchase_service.record_purchase(
        actor,
        supplier_id=sup["id"],
        item_id=item["id"],
        quantity="10.00",
        unit_price="600.00",
        payment_status="PAID",
        payment_method="BANK_TRANSFER",
    )
    assert isinstance(purchase["total_amount"], Decimal)
    assert purchase["total_amount"] == Decimal("6000.00")

    fsale = container.feed_sale_service.record_feed_sale(
        actor,
        farmer_id=farmer["id"],
        item_id=item["id"],
        quantity="1.00",
        unit_price="580.00",
        payment_method="CASH",
        amount_paid="500.00",
    )
    assert isinstance(fsale["balance_due"], Decimal)
    assert fsale["balance_due"] == Decimal("80.00")

    bal = container.farmer_payment_service.get_farmer_balance(actor, farmer["id"])
    assert bal["net_payable_balance"] == Decimal("400.00")

    payment = container.farmer_payment_service.record_payment(
        actor,
        farmer_id=farmer["id"],
        amount="250.00",
        payment_method="CASH",
    )
    assert isinstance(payment["amount"], Decimal)
    assert payment["outstanding_after"] == Decimal("150.00")

    fin = container.finance_service.get_financial_summary(actor)
    assert isinstance(fin["net_balance"], Decimal)

    rpt = container.report_service.get_farmer_payments_report(actor)
    assert rpt["total_paid"] == Decimal("250.00")
    assert rpt["total_outstanding_payables"] == Decimal("150.00")

    # Verify raw BSON Decimal128 in MongoDB (no BSON double on any monetary field)
    assert isinstance(db["milk_rate_configs"].find_one({"config_code": "COW-SYN-1"})["base_rate"], Decimal128)
    assert isinstance(db["milk_collections"].find_one({"collection_ref": coll["collection_ref"]})["total_amount"], Decimal128)
    assert isinstance(db["milk_sales"].find_one({"sale_ref": msale["sale_ref"]})["total_amount"], Decimal128)
    assert isinstance(db["inventory_items"].find_one({"item_code": "FEED-SYN-1"})["unit_cost"], Decimal128)
    assert isinstance(db["feed_purchases"].find_one({"purchase_ref": purchase["purchase_ref"]})["total_amount"], Decimal128)
    assert isinstance(db["feed_sales"].find_one({"sale_ref": fsale["sale_ref"]})["balance_due"], Decimal128)
    assert isinstance(db["farmer_payments"].find_one({"payment_ref": payment["payment_ref"]})["amount"], Decimal128)
    assert db["financial_transactions"].count_documents({"amount": {"$type": "decimal"}}) == 3
    assert db["financial_transactions"].count_documents({"amount": {"$type": "double"}}) == 0


@pytest.mark.integration
def test_legacy_float_bypassed_doc_rejected_on_service_read_in_real_mongodb(real_mongo_container):
    container, actor, db = real_mongo_container
    db["financial_transactions"].insert_one(
        {
            "transaction_ref": "FIN-LEGACY-1",
            "tx_type": "INCOME",
            "category": "OTHER_INCOME",
            "account_type": "CASH",
            "amount": 123.45,
            "transaction_datetime": "2026-01-01T00:00:00Z",
            "transaction_date": "2026-01-01",
            "description": "Legacy float row",
            "source_module": "manual",
            "status": "RECORDED",
            "recorded_by_id": actor.user_id,
            "recorded_by_username": actor.username,
        },
        bypass_document_validation=True,
    )
    with pytest.raises(ValidationError):
        container.finance_service.list_transactions(actor)


@pytest.mark.integration
def test_slab_chart_and_corrections_persist_decimal128_in_real_mongodb(real_mongo_container):
    container, actor, db = real_mongo_container

    slab_cfg = container.milk_rate_service.configure_slab_chart(
        actor,
        config_code="BUF-SLAB-1",
        milk_type="BUFFALO",
        slabs=[
            {
                "fat_min": "6.0",
                "fat_max": "8.0",
                "snf_min": "8.5",
                "snf_max": "9.5",
                "rate_per_liter": "65.50",
            }
        ],
    )
    assert isinstance(slab_cfg["slabs"][0]["rate_per_liter"], Decimal)
    raw_slab_doc = db["milk_rate_configs"].find_one({"config_code": "BUF-SLAB-1"})
    assert isinstance(raw_slab_doc["slabs"][0]["rate_per_liter"], Decimal128)

    farmer = container.farmer_service.register_farmer(
        actor,
        farmer_code="SYN200",
        full_name="Correction Farmer",
        contact_number="9876500200",
        village="Synthetic Village",
        address="Synthetic Address",
    )
    coll = container.milk_collection_service.record_collection(
        actor,
        farmer_id=farmer["id"],
        milk_type="BUFFALO",
        quantity_liters="10.00",
        fat_percent="7.0",
        snf_percent="9.0",
    )
    assert coll["total_amount"] == Decimal("655.00")

    corrected_coll = container.milk_collection_service.correct_collection(
        actor,
        coll["id"],
        reason="Scale recalibration check",
        quantity_liters="12.00",
    )
    assert corrected_coll["total_amount"] == Decimal("786.00")
    assert corrected_coll["correction_history"][0]["total_amount"] == Decimal("655.00")

    pay = container.farmer_payment_service.record_payment(
        actor,
        farmer_id=farmer["id"],
        amount="500.00",
        payment_method="CASH",
    )
    corrected_pay = container.farmer_payment_service.correct_or_cancel_payment(
        actor,
        pay["id"],
        reason="Receipt amount typo fix",
        amount="400.00",
    )
    assert corrected_pay["amount"] == Decimal("400.00")
    assert corrected_pay["outstanding_after"] == Decimal("386.00")
    assert corrected_pay["correction_history"][0]["amount"] == Decimal("500.00")

    raw_pay = db["farmer_payments"].find_one({"payment_ref": pay["payment_ref"]})
    assert isinstance(raw_pay["amount"], Decimal128)
    assert isinstance(raw_pay["outstanding_after"], Decimal128)
    assert isinstance(raw_pay["correction_history"][0]["amount"], Decimal128)


@pytest.mark.integration
def test_nested_correction_history_validators_reject_float_and_accept_decimal128_in_real_mongodb(
    real_mongo_container,
):
    container, actor, db = real_mongo_container

    # Negative: every monetary field inside correction_history across all 5 collections must reject BSON double
    nested_float_probes = [
        ("milk_collections", {"collection_ref": "NH-MC-1", "correction_history": [{"rate_per_liter": 40.0}]}),
        ("milk_collections", {"collection_ref": "NH-MC-2", "correction_history": [{"total_amount": 400.0}]}),
        ("milk_sales", {"sale_ref": "NH-MS-1", "correction_history": [{"sale_rate_per_liter": 50.0}]}),
        ("milk_sales", {"sale_ref": "NH-MS-2", "correction_history": [{"total_amount": 500.0}]}),
        ("feed_sales", {"sale_ref": "NH-FS-1", "correction_history": [{"unit_price": 300.0}]}),
        ("feed_sales", {"sale_ref": "NH-FS-2", "correction_history": [{"total_amount": 600.0}]}),
        ("feed_sales", {"sale_ref": "NH-FS-3", "correction_history": [{"amount_paid": 200.0}]}),
        ("feed_sales", {"sale_ref": "NH-FS-4", "correction_history": [{"balance_due": 400.0}]}),
        ("farmer_payments", {"payment_ref": "NH-FPY-1", "correction_history": [{"amount": 100.0}]}),
        ("farmer_payments", {"payment_ref": "NH-FPY-2", "correction_history": [{"outstanding_after": 50.0}]}),
        ("financial_transactions", {"transaction_ref": "NH-FIN-1", "correction_history": [{"amount": 250.0}]}),
    ]
    for coll_name, doc in nested_float_probes:
        with pytest.raises(WriteError):
            db[coll_name].insert_one(doc)

    # Positive: service corrections on milk_sales, feed_sales, and financial_transactions persist Decimal128 in correction_history
    msale = container.milk_sale_service.record_sale(
        actor,
        milk_type="COW",
        quantity_liters="10.00",
        sale_rate_per_liter="50.00",
        buyer_name="Nested Test Buyer",
    )
    container.milk_sale_service.correct_sale(
        actor,
        msale["id"],
        reason="Rate correction check",
        sale_rate_per_liter="52.00",
    )
    raw_ms = db["milk_sales"].find_one({"sale_ref": msale["sale_ref"]})
    assert isinstance(raw_ms["correction_history"][0]["sale_rate_per_liter"], Decimal128)
    assert isinstance(raw_ms["correction_history"][0]["total_amount"], Decimal128)

    farmer = container.farmer_service.register_farmer(
        actor,
        farmer_code="SYN201",
        full_name="Feed Correction Farmer",
        contact_number="9876500201",
        village="Synthetic Village",
        address="Synthetic Address",
    )
    item = container.inventory_service.register_item(
        actor,
        item_code="FEED-NH-1",
        name="Feed NH",
        category="CATTLE_FEED",
        unit="BAG",
        initial_stock="20.00",
        unit_cost="400.00",
    )
    fsale = container.feed_sale_service.record_feed_sale(
        actor,
        farmer_id=farmer["id"],
        item_id=item["id"],
        quantity="2.00",
        unit_price="450.00",
        payment_method="CASH",
        amount_paid="500.00",
    )
    container.feed_sale_service.correct_or_cancel_sale(
        actor,
        fsale["id"],
        reason="Price adjustment check",
        unit_price="460.00",
    )
    raw_fs = db["feed_sales"].find_one({"sale_ref": fsale["sale_ref"]})
    assert isinstance(raw_fs["correction_history"][0]["unit_price"], Decimal128)
    assert isinstance(raw_fs["correction_history"][0]["total_amount"], Decimal128)
    assert isinstance(raw_fs["correction_history"][0]["amount_paid"], Decimal128)
    assert isinstance(raw_fs["correction_history"][0]["balance_due"], Decimal128)

    fin = container.finance_service.record_transaction(
        actor,
        tx_type="INCOME",
        category="OTHER_INCOME",
        account_type="CASH",
        amount="300.00",
        description="Manual income NH test",
    )
    container.finance_service.correct_transaction(
        actor,
        fin["id"],
        reason="Manual amount fix",
        amount="350.00",
    )
    raw_fin = db["financial_transactions"].find_one({"transaction_ref": fin["transaction_ref"]})
    assert isinstance(raw_fin["correction_history"][0]["amount"], Decimal128)
