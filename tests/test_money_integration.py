"""Real-MongoDB integration tests for Decimal128 persistence and aggregation."""

from decimal import Decimal
import os
import pytest
from bson.decimal128 import Decimal128
from pymongo import MongoClient
from pymongo.errors import WriteError

from src.domain.money import from_decimal128, to_decimal128


@pytest.fixture
def real_mongo_db():
    uri = os.environ.get("MONGODB_URI", "mongodb://127.0.0.1:27017")
    db_name = f"dairymitra_test_money_{os.getpid()}"
    client = MongoClient(uri, tz_aware=True, serverSelectionTimeoutMS=3000)
    client.admin.command("ping")
    client.drop_database(db_name)
    db = client[db_name]
    try:
        yield db
    finally:
        client.drop_database(db_name)
        client.close()


@pytest.mark.integration
def test_decimal128_round_trip_and_bson_type_in_real_mongodb(real_mongo_db):
    col = real_mongo_db["money_probe"]
    samples = [
        ("p1", "0.01"),
        ("p2", "0.10"),
        ("p3", "0.20"),
        ("p4", "12345678901234.5678"),
        ("p5", "-50.25"),
        ("p6", "0.00"),
    ]
    col.insert_many([{"key": k, "amount": to_decimal128(v)} for k, v in samples])

    decimal_docs = list(col.find({"amount": {"$type": "decimal"}}))
    assert len(decimal_docs) == len(samples)
    assert col.count_documents({"amount": {"$type": "double"}}) == 0

    for key, expected_str in samples:
        doc = col.find_one({"key": key})
        assert doc is not None
        assert isinstance(doc["amount"], Decimal128)
        assert not isinstance(doc["amount"], float)
        assert from_decimal128(doc["amount"]) == Decimal(expected_str)


@pytest.mark.integration
def test_decimal128_sum_aggregation_in_real_mongodb(real_mongo_db):
    col = real_mongo_db["money_agg_probe"]
    col.insert_many(
        [
            {"group": "g1", "amount": to_decimal128("0.10")},
            {"group": "g1", "amount": to_decimal128("0.20")},
            {"group": "g1", "amount": to_decimal128("100.055")},
        ]
    )
    res = list(
        col.aggregate(
            [
                {"$match": {"group": "g1"}},
                {"$group": {"_id": "$group", "total": {"$sum": "$amount"}}},
            ]
        )
    )
    assert len(res) == 1
    assert isinstance(res[0]["total"], Decimal128)
    assert from_decimal128(res[0]["total"]) == Decimal("100.355")


@pytest.mark.integration
def test_json_schema_decimal_rejects_float_in_real_mongodb(real_mongo_db):
    real_mongo_db.create_collection(
        "money_schema_probe",
        validator={
            "$jsonSchema": {
                "bsonType": "object",
                "required": ["amount"],
                "properties": {"amount": {"bsonType": "decimal"}},
            }
        },
    )
    col = real_mongo_db["money_schema_probe"]
    col.insert_one({"amount": to_decimal128("400.00")})
    with pytest.raises(WriteError):
        col.insert_one({"amount": 400.0})
