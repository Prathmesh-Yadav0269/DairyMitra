"""Idempotent Phase 1 collection initialization and MongoDB index setup."""

from pymongo import ASCENDING, DESCENDING, IndexModel
from pymongo.database import Database
from pymongo.errors import PyMongoError

from src.core.exceptions import DatabaseError
from src.core.logging_config import get_logger

_logger = get_logger("db.indexes")

USERS_COLLECTION = "users"
SESSIONS_COLLECTION = "sessions"
AUDIT_LOGS_COLLECTION = "audit_logs"

FARMERS_COLLECTION = "farmers"
MILK_RATE_CONFIGS_COLLECTION = "milk_rate_configs"
MILK_COLLECTIONS_COLLECTION = "milk_collections"
MILK_SALES_COLLECTION = "milk_sales"

INVENTORY_ITEMS_COLLECTION = "inventory_items"
STOCK_MOVEMENTS_COLLECTION = "stock_movements"
SUPPLIERS_COLLECTION = "suppliers"
FEED_PURCHASES_COLLECTION = "feed_purchases"
FEED_SALES_COLLECTION = "feed_sales"
FARMER_PAYMENTS_COLLECTION = "farmer_payments"
FINANCIAL_TRANSACTIONS_COLLECTION = "financial_transactions"

ML_MODELS_COLLECTION = "ml_models"
ML_FORECASTS_COLLECTION = "ml_forecasts"

PHASE1_COLLECTIONS = (
    USERS_COLLECTION,
    SESSIONS_COLLECTION,
    AUDIT_LOGS_COLLECTION,
)

PHASE2_COLLECTIONS = (
    FARMERS_COLLECTION,
    MILK_RATE_CONFIGS_COLLECTION,
    MILK_COLLECTIONS_COLLECTION,
    MILK_SALES_COLLECTION,
)

PHASE3_COLLECTIONS = (
    INVENTORY_ITEMS_COLLECTION,
    STOCK_MOVEMENTS_COLLECTION,
    SUPPLIERS_COLLECTION,
    FEED_PURCHASES_COLLECTION,
    FEED_SALES_COLLECTION,
    FARMER_PAYMENTS_COLLECTION,
    FINANCIAL_TRANSACTIONS_COLLECTION,
)

PHASE4_COLLECTIONS = (
    ML_MODELS_COLLECTION,
    ML_FORECASTS_COLLECTION,
)


def _ensure_collections_exist(db: Database, names: tuple[str, ...]) -> None:
    """Create requested collections if not yet present."""
    existing = set(db.list_collection_names())
    for name in names:
        if name not in existing:
            db.create_collection(name)


def _create_indexes_idempotent(collection: object, models: list[IndexModel]) -> list[str]:
    """Create missing indexes while reusing equivalent existing key-pattern indexes."""
    existing_by_key: dict[tuple[tuple[str, object], ...], str] = {}
    if hasattr(collection, "index_information"):
        for idx_name, meta in collection.index_information().items():
            key_spec = tuple((k, d) for k, d in meta.get("key", []))
            if key_spec:
                existing_by_key[key_spec] = idx_name

    to_create: list[IndexModel] = []
    result_names: list[str] = []
    for model in models:
        doc = model.document
        key_spec = tuple(doc["key"].items())
        existing_name = existing_by_key.get(key_spec)
        if existing_name is not None and existing_name != doc.get("name"):
            result_names.append(existing_name)
            continue
        to_create.append(model)

    if to_create:
        result_names.extend(collection.create_indexes(to_create))
    return result_names


def ensure_phase1_indexes(db: Database) -> dict[str, list[str]]:
    """Create all Phase 1 collections and required indexes idempotently."""
    try:
        _ensure_collections_exist(db, PHASE1_COLLECTIONS)

        user_indexes = [
            IndexModel(
                [("username", ASCENDING)],
                name="uq_users_username",
                unique=True,
            ),
            IndexModel(
                [("email", ASCENDING)],
                name="uq_users_email",
                unique=True,
                partialFilterExpression={"email": {"$type": "string"}},
            ),
            IndexModel(
                [("role", ASCENDING), ("is_active", ASCENDING)],
                name="idx_users_role_active",
            ),
        ]

        session_indexes = [
            IndexModel(
                [("token_hash", ASCENDING)],
                name="uq_sessions_token_hash",
                unique=True,
            ),
            IndexModel(
                [("user_id", ASCENDING), ("is_active", ASCENDING)],
                name="idx_sessions_user_active",
            ),
            IndexModel(
                [("expires_at", ASCENDING)],
                name="ttl_sessions_expires_at",
                expireAfterSeconds=0,
            ),
        ]

        audit_indexes = [
            IndexModel(
                [("timestamp", DESCENDING)],
                name="idx_audit_timestamp_desc",
            ),
            IndexModel(
                [("actor_id", ASCENDING), ("timestamp", DESCENDING)],
                name="idx_audit_actor_ts",
            ),
            IndexModel(
                [("module", ASCENDING), ("action", ASCENDING), ("timestamp", DESCENDING)],
                name="idx_audit_module_action_ts",
            ),
            IndexModel(
                [("outcome", ASCENDING), ("timestamp", DESCENDING)],
                name="idx_audit_outcome_ts",
            ),
        ]

        created = {
            USERS_COLLECTION: _create_indexes_idempotent(db[USERS_COLLECTION], user_indexes),
            SESSIONS_COLLECTION: _create_indexes_idempotent(db[SESSIONS_COLLECTION], session_indexes),
            AUDIT_LOGS_COLLECTION: _create_indexes_idempotent(db[AUDIT_LOGS_COLLECTION], audit_indexes),
        }
        return created
    except PyMongoError as exc:
        _logger.error("Failed ensuring Phase 1 indexes: %s", type(exc).__name__)
        raise DatabaseError("Failed initializing database collections and indexes.") from exc


def ensure_phase2_indexes(db: Database) -> dict[str, list[str]]:
    """Create all Phase 2 collections and required indexes idempotently."""
    try:
        _ensure_collections_exist(db, PHASE2_COLLECTIONS)

        farmer_indexes = [
            IndexModel(
                [("farmer_code", ASCENDING)],
                name="uq_farmers_code",
                unique=True,
            ),
            IndexModel(
                [("is_active", ASCENDING), ("village", ASCENDING)],
                name="idx_farmers_status_village",
            ),
            IndexModel(
                [("full_name", ASCENDING)],
                name="idx_farmers_full_name",
            ),
            IndexModel(
                [("contact_number", ASCENDING)],
                name="idx_farmers_contact",
            ),
        ]

        rate_indexes = [
            IndexModel(
                [("config_code", ASCENDING)],
                name="uq_rate_config_code",
                unique=True,
            ),
            IndexModel(
                [("milk_type", ASCENDING), ("is_active", ASCENDING), ("effective_from", DESCENDING)],
                name="idx_rate_milk_active",
            ),
        ]

        collection_indexes = [
            IndexModel(
                [("collection_ref", ASCENDING)],
                name="uq_milk_collections_ref",
                unique=True,
            ),
            IndexModel(
                [("idempotency_key", ASCENDING)],
                name="uq_milk_collections_idempotency",
                unique=True,
                partialFilterExpression={"idempotency_key": {"$type": "string"}},
            ),
            IndexModel(
                [("farmer_id", ASCENDING), ("collection_datetime", DESCENDING)],
                name="idx_milk_coll_farmer_dt",
            ),
            IndexModel(
                [("collection_date", DESCENDING), ("milk_type", ASCENDING)],
                name="idx_milk_coll_date_type",
            ),
            IndexModel(
                [("status", ASCENDING), ("collection_date", DESCENDING)],
                name="idx_milk_coll_status_date",
            ),
        ]

        sales_indexes = [
            IndexModel(
                [("sale_ref", ASCENDING)],
                name="uq_milk_sales_ref",
                unique=True,
            ),
            IndexModel(
                [("idempotency_key", ASCENDING)],
                name="uq_milk_sales_idempotency",
                unique=True,
                partialFilterExpression={"idempotency_key": {"$type": "string"}},
            ),
            IndexModel(
                [("sale_date", DESCENDING), ("milk_type", ASCENDING)],
                name="idx_milk_sales_date_type",
            ),
            IndexModel(
                [("status", ASCENDING), ("sale_date", DESCENDING)],
                name="idx_milk_sales_status_date",
            ),
        ]

        created = {
            FARMERS_COLLECTION: _create_indexes_idempotent(db[FARMERS_COLLECTION], farmer_indexes),
            MILK_RATE_CONFIGS_COLLECTION: _create_indexes_idempotent(db[MILK_RATE_CONFIGS_COLLECTION], rate_indexes),
            MILK_COLLECTIONS_COLLECTION: _create_indexes_idempotent(db[MILK_COLLECTIONS_COLLECTION], collection_indexes),
            MILK_SALES_COLLECTION: _create_indexes_idempotent(db[MILK_SALES_COLLECTION], sales_indexes),
        }
        return created
    except PyMongoError as exc:
        _logger.error("Failed ensuring Phase 2 indexes: %s", type(exc).__name__)
        raise DatabaseError("Failed initializing Phase 2 database collections and indexes.") from exc


def ensure_phase3_indexes(db: Database) -> dict[str, list[str]]:
    """Create all Phase 3 collections and required indexes idempotently."""
    try:
        _ensure_collections_exist(db, PHASE3_COLLECTIONS)

        inventory_indexes = [
            IndexModel([("item_code", ASCENDING)], name="uq_inventory_item_code", unique=True),
            IndexModel([("category", ASCENDING), ("is_active", ASCENDING)], name="idx_inventory_cat_active"),
            IndexModel([("name", ASCENDING)], name="idx_inventory_name"),
        ]

        movement_indexes = [
            IndexModel([("movement_ref", ASCENDING)], name="uq_stock_movement_ref", unique=True),
            IndexModel([("item_id", ASCENDING), ("movement_datetime", DESCENDING)], name="idx_stock_item_dt"),
            IndexModel([("movement_type", ASCENDING), ("movement_datetime", DESCENDING)], name="idx_stock_type_dt"),
        ]

        supplier_indexes = [
            IndexModel([("supplier_code", ASCENDING)], name="uq_suppliers_code", unique=True),
            IndexModel([("is_active", ASCENDING), ("name", ASCENDING)], name="idx_suppliers_active_name"),
        ]

        purchase_indexes = [
            IndexModel([("purchase_ref", ASCENDING)], name="uq_feed_purchases_ref", unique=True),
            IndexModel(
                [("idempotency_key", ASCENDING)],
                name="uq_feed_purchases_idempotency",
                unique=True,
                partialFilterExpression={"idempotency_key": {"$type": "string"}},
            ),
            IndexModel(
                [("supplier_id", ASCENDING), ("invoice_number", ASCENDING)],
                name="uq_feed_purchases_supplier_invoice",
                unique=True,
                partialFilterExpression={"invoice_number": {"$type": "string"}},
            ),
            IndexModel([("purchase_date", DESCENDING), ("supplier_id", ASCENDING)], name="idx_feed_purchases_date_sup"),
        ]

        feed_sale_indexes = [
            IndexModel([("sale_ref", ASCENDING)], name="uq_feed_sales_ref", unique=True),
            IndexModel(
                [("idempotency_key", ASCENDING)],
                name="uq_feed_sales_idempotency",
                unique=True,
                partialFilterExpression={"idempotency_key": {"$type": "string"}},
            ),
            IndexModel([("farmer_id", ASCENDING), ("sale_datetime", DESCENDING)], name="idx_feed_sales_farmer_dt"),
            IndexModel([("sale_date", DESCENDING), ("status", ASCENDING)], name="idx_feed_sales_date_status"),
        ]

        payment_indexes = [
            IndexModel([("payment_ref", ASCENDING)], name="uq_farmer_payments_ref", unique=True),
            IndexModel(
                [("idempotency_key", ASCENDING)],
                name="uq_farmer_payments_idempotency",
                unique=True,
                partialFilterExpression={"idempotency_key": {"$type": "string"}},
            ),
            IndexModel([("farmer_id", ASCENDING), ("payment_datetime", DESCENDING)], name="idx_farmer_payments_farmer_dt"),
            IndexModel([("payment_date", DESCENDING), ("status", ASCENDING)], name="idx_farmer_payments_date_status"),
        ]

        finance_indexes = [
            IndexModel([("transaction_ref", ASCENDING)], name="uq_finance_tx_ref", unique=True),
            IndexModel(
                [("idempotency_key", ASCENDING)],
                name="uq_finance_tx_idempotency",
                unique=True,
                partialFilterExpression={"idempotency_key": {"$type": "string"}},
            ),
            IndexModel(
                [("source_module", ASCENDING), ("source_id", ASCENDING)],
                name="uq_finance_source_link",
                unique=True,
                partialFilterExpression={"source_id": {"$type": "string"}},
            ),
            IndexModel([("tx_type", ASCENDING), ("transaction_date", DESCENDING)], name="idx_finance_type_date"),
            IndexModel([("account_type", ASCENDING), ("transaction_date", DESCENDING)], name="idx_finance_account_date"),
        ]

        return {
            INVENTORY_ITEMS_COLLECTION: _create_indexes_idempotent(db[INVENTORY_ITEMS_COLLECTION], inventory_indexes),
            STOCK_MOVEMENTS_COLLECTION: _create_indexes_idempotent(db[STOCK_MOVEMENTS_COLLECTION], movement_indexes),
            SUPPLIERS_COLLECTION: _create_indexes_idempotent(db[SUPPLIERS_COLLECTION], supplier_indexes),
            FEED_PURCHASES_COLLECTION: _create_indexes_idempotent(db[FEED_PURCHASES_COLLECTION], purchase_indexes),
            FEED_SALES_COLLECTION: _create_indexes_idempotent(db[FEED_SALES_COLLECTION], feed_sale_indexes),
            FARMER_PAYMENTS_COLLECTION: _create_indexes_idempotent(db[FARMER_PAYMENTS_COLLECTION], payment_indexes),
            FINANCIAL_TRANSACTIONS_COLLECTION: _create_indexes_idempotent(db[FINANCIAL_TRANSACTIONS_COLLECTION], finance_indexes),
        }
    except PyMongoError as exc:
        _logger.error("Failed ensuring Phase 3 indexes: %s", type(exc).__name__)
        raise DatabaseError("Failed initializing Phase 3 database collections and indexes.") from exc


def ensure_phase4_indexes(db: Database) -> dict[str, list[str]]:
    """Create all Phase 4 ML registry and forecast collections/indexes idempotently."""
    try:
        _ensure_collections_exist(db, PHASE4_COLLECTIONS)

        model_indexes = [
            IndexModel(
                [("model_name", ASCENDING), ("version", ASCENDING)],
                name="uq_ml_model_name_version",
                unique=True,
            ),
            IndexModel(
                [("model_name", ASCENDING), ("is_active", ASCENDING), ("created_at", DESCENDING)],
                name="idx_ml_model_active",
            ),
            IndexModel(
                [("target_domain", ASCENDING), ("status", ASCENDING)],
                name="idx_ml_model_domain_status",
            ),
        ]

        forecast_indexes = [
            IndexModel([("forecast_ref", ASCENDING)], name="uq_ml_forecast_ref", unique=True),
            IndexModel([("target_domain", ASCENDING), ("generated_at", DESCENDING)], name="idx_ml_forecast_domain_dt"),
            IndexModel([("model_id", ASCENDING), ("generated_at", DESCENDING)], name="idx_ml_forecast_model_dt"),
        ]

        return {
            ML_MODELS_COLLECTION: _create_indexes_idempotent(db[ML_MODELS_COLLECTION], model_indexes),
            ML_FORECASTS_COLLECTION: _create_indexes_idempotent(db[ML_FORECASTS_COLLECTION], forecast_indexes),
        }
    except PyMongoError as exc:
        _logger.error("Failed ensuring Phase 4 indexes: %s", type(exc).__name__)
        raise DatabaseError("Failed initializing Phase 4 database collections and indexes.") from exc


def ensure_all_indexes(db: Database) -> dict[str, list[str]]:
    """Initialize all active phases' collections and indexes."""
    summary = ensure_phase1_indexes(db)
    summary.update(ensure_phase2_indexes(db))
    summary.update(ensure_phase3_indexes(db))
    summary.update(ensure_phase4_indexes(db))
    return summary
