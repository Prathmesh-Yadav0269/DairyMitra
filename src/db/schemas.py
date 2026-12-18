"""MongoDB $jsonSchema validators enforcing Decimal128 on monetary fields."""

from typing import Any

from pymongo.database import Database


def _decimal_fields_schema(
    fields: tuple[str, ...],
    *,
    history_fields: tuple[str, ...] = (),
) -> dict[str, Any]:
    """Build a $jsonSchema requiring BSON decimal (Decimal128) on named fields."""
    properties: dict[str, Any] = {field: {"bsonType": "decimal"} for field in fields}
    if history_fields:
        properties["correction_history"] = {
            "bsonType": "array",
            "items": {
                "bsonType": "object",
                "properties": {field: {"bsonType": "decimal"} for field in history_fields},
            },
        }
    return {
        "$jsonSchema": {
            "bsonType": "object",
            "properties": properties,
        }
    }


MONEY_COLLECTION_VALIDATORS: dict[str, dict[str, Any]] = {
    "milk_rate_configs": {
        "$jsonSchema": {
            "bsonType": "object",
            "properties": {
                "base_rate": {"bsonType": "decimal"},
                "fat_factor": {"bsonType": "decimal"},
                "snf_factor": {"bsonType": "decimal"},
                "min_rate": {"bsonType": "decimal"},
                "slabs": {
                    "bsonType": "array",
                    "items": {
                        "bsonType": "object",
                        "properties": {
                            "rate_per_liter": {"bsonType": "decimal"},
                        },
                    },
                },
            },
        }
    },
    "milk_collections": _decimal_fields_schema(
        ("rate_per_liter", "total_amount"),
        history_fields=("rate_per_liter", "total_amount"),
    ),
    "milk_sales": _decimal_fields_schema(
        ("sale_rate_per_liter", "total_amount"),
        history_fields=("sale_rate_per_liter", "total_amount"),
    ),
    "inventory_items": _decimal_fields_schema(("unit_cost",)),
    "feed_purchases": _decimal_fields_schema(("unit_price", "total_amount")),
    "feed_sales": _decimal_fields_schema(
        ("unit_price", "total_amount", "amount_paid", "balance_due"),
        history_fields=("unit_price", "total_amount", "amount_paid", "balance_due"),
    ),
    "farmer_payments": _decimal_fields_schema(
        ("amount", "outstanding_before", "outstanding_after"),
        history_fields=("amount", "outstanding_after"),
    ),
    "financial_transactions": _decimal_fields_schema(
        ("amount",),
        history_fields=("amount",),
    ),
}


def apply_money_schema_validators(
    db: Any,
    collection_names: tuple[str, ...],
) -> None:
    """Apply Decimal128 $jsonSchema validators on real MongoDB collections.

    Uses `validationLevel="strict"` so any write of BSON double (`float`) to a
    monetary field is rejected by MongoDB. Skipped on in-memory FakeDatabase.
    """
    if not isinstance(db, Database):
        return
    existing = set(db.list_collection_names())
    for name in collection_names:
        validator = MONEY_COLLECTION_VALIDATORS.get(name)
        if validator is None:
            continue
        if name not in existing:
            db.create_collection(name, validator=validator, validationLevel="strict")
            existing.add(name)
        else:
            db.command(
                {
                    "collMod": name,
                    "validator": validator,
                    "validationLevel": "strict",
                }
            )
