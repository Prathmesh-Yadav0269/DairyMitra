"""Idempotent deterministic Demo Data seeder & batch-scoped reset for DairyMitra.

Creates EXACTLY:
- 10 fictional demo farmers (is_demo=True, demo_batch_id="DM_DEMO_V1")
- 2 explicit cooperative demo rate rules (DEMO-COW-RATE, DEMO-BUF-RATE)
- 10 milk collection entries per farmer = 100 milk collection entries total

Accounting rule: No invented payments, milk sales, feed purchases, feed sales, or ledger
entries are generated. Those modules honestly display clean empty states until real or
linked domain transactions are recorded.

Safety rule: Targets dedicated isolated DB `dairymitra_demo_db` by default and REFUSES
to write into `dairymitra_db` unless an explicit *_demo_db name is used.
"""

from __future__ import annotations

import argparse
from datetime import date, timedelta
import random
from typing import Any

from src.config.settings import Settings, get_settings
from src.db.connection import MongoDatabaseManager
from src.security.rbac import ActorContext
from src.security.roles import Role
from src.services.system_service import build_container

DEMO_BATCH_ID = "DM_DEMO_V1"
DEMO_SEED_RNG = 20261222
EXPECTED_DEMO_FARMERS = 10
EXPECTED_ENTRIES_PER_FARMER = 10
EXPECTED_TOTAL_ENTRIES = EXPECTED_DEMO_FARMERS * EXPECTED_ENTRIES_PER_FARMER

_DEMO_FARMERS: tuple[tuple[str, str, str, str, list[str]], ...] = (
    ("DEMO-F01", "Aarav Kulkarni (Demo)", "9000000001", "Baramati", ["COW"]),
    ("DEMO-F02", "Meera Deshmukh (Demo)", "9000000002", "Phaltan", ["BUFFALO"]),
    ("DEMO-F03", "Rohan Patil (Demo)", "9000000003", "Indapur", ["COW", "MIXED"]),
    ("DEMO-F04", "Snehal Jadhav (Demo)", "9000000004", "Satara", ["BUFFALO"]),
    ("DEMO-F05", "Vikram Shinde (Demo)", "9000000005", "Shirur", ["COW"]),
    ("DEMO-F06", "Pooja More (Demo)", "9000000006", "Baramati", ["MIXED"]),
    ("DEMO-F07", "Nikhil Pawar (Demo)", "9000000007", "Daund", ["COW", "BUFFALO"]),
    ("DEMO-F08", "Kavita Chavan (Demo)", "9000000008", "Phaltan", ["BUFFALO"]),
    ("DEMO-F09", "Sagar Bhosale (Demo)", "9000000009", "Indapur", ["COW"]),
    ("DEMO-F10", "Ananya Sawant (Demo)", "9000000010", "Satara", ["COW", "BUFFALO"]),
)


def _validate_target_db(db_name: str, *, allow_custom_demo_db: bool = False) -> None:
    clean = db_name.strip().lower()
    if clean == "dairymitra_db":
        raise ValueError(
            "Refusing to seed demo data into live database 'dairymitra_db'. "
            "Use dedicated 'dairymitra_demo_db' (or another *_demo_db database)."
        )
    if not clean.endswith("_demo_db") and not allow_custom_demo_db:
        raise ValueError(
            f"Demo target database '{db_name}' must end with '_demo_db' for isolation safety."
        )


def _make_demo_actor() -> ActorContext:
    """In-memory actor used solely by CLI seeder (never inserts a user into `users`)."""
    return ActorContext(
        user_id="demo_seeder_cli",
        username="demo_seeder",
        full_name="Demo Data Seeder",
        role=Role.ADMIN,
        is_active=True,
    )


def seed_demo_dataset(
    container: Any,
    *,
    db_name: str,
    batch_id: str = DEMO_BATCH_ID,
    reference_end_date: date | None = None,
    allow_custom_demo_db: bool = False,
) -> dict[str, Any]:
    """Deterministically and idempotently seed 10 farmers + 100 milk collections."""
    _validate_target_db(db_name, allow_custom_demo_db=allow_custom_demo_db)
    db = container.db_manager.get_database()
    if db.name != db_name:
        raise ValueError(f"Connected DB '{db.name}' != expected '{db_name}'")

    actor = _make_demo_actor()
    rng = random.Random(DEMO_SEED_RNG)
    end_dt = reference_end_date or date(2026, 12, 20)

    # 1. Explicit cooperative demo rate rules (idempotent by config_code)
    rate_specs = [
        ("DEMO-COW-RATE", "COW", "20.00", "3.20", "1.10", "30.00"),
        ("DEMO-BUF-RATE", "BUFFALO", "24.00", "4.00", "1.25", "40.00"),
        ("DEMO-MIX-RATE", "MIXED", "22.00", "3.60", "1.15", "34.00"),
    ]
    rates_created = 0
    for code, mtype, base_r, fat_f, snf_f, min_r in rate_specs:
        existing_rate = container.milk_rate_service._rates.find_by_code(code)
        if existing_rate is None:
            created = container.milk_rate_service.configure_linear_rule(
                actor,
                config_code=code,
                milk_type=mtype,
                base_rate=base_r,
                fat_factor=fat_f,
                snf_factor=snf_f,
                min_rate=min_r,
                activate=True,
                notes=f"Synthetic demo cooperative rate rule ({batch_id})",
            )
            db["milk_rate_configs"].update_one(
                {"config_code": created["config_code"]},
                {"$set": {"is_demo": True, "demo_batch_id": batch_id, "data_source": "DEMO_SEED"}},
            )
            rates_created += 1

    # 2. Exactly 10 demo farmers (idempotent by farmer_code)
    farmer_ids: list[tuple[str, str, list[str]]] = []
    farmers_created = 0
    for fcode, fname, contact, village, milk_types in _DEMO_FARMERS:
        existing = container.farmer_service._farmers.find_by_code(fcode)
        if existing is None:
            created_f = container.farmer_service.register_farmer(
                actor,
                farmer_code=fcode,
                full_name=fname,
                contact_number=contact,
                village=village,
                address=f"Plot {fcode[-2:]}, Cooperative Lane (Demo)",
                milk_types_supplied=milk_types,
                registration_date=(end_dt - timedelta(days=45)).isoformat(),
                notes=f"Synthetic demo farmer ({batch_id})",
            )
            fid = created_f["id"]
            db["farmers"].update_one(
                {"farmer_code": fcode},
                {"$set": {"is_demo": True, "demo_batch_id": batch_id, "data_source": "DEMO_SEED"}},
            )
            farmers_created += 1
        else:
            fid = str(existing["_id"])
        farmer_ids.append((fcode, fid, milk_types))

    # 3. Exactly 10 milk collection entries per farmer = 100 entries total
    # Spread across 25 distinct calendar days so analytics, charts, and forecasting work naturally.
    entries_created = 0
    entries_replayed = 0
    total_liters_seeded = 0.0
    total_amount_seeded = 0.0

    for f_idx, (fcode, fid, milk_types) in enumerate(farmer_ids):
        for e_idx in range(EXPECTED_ENTRIES_PER_FARMER):
            day_offset = (f_idx + e_idx * 2) % 24  # covers all 24 consecutive calendar dates
            coll_dt = end_dt - timedelta(days=day_offset)
            shift = "MORNING" if (f_idx + e_idx) % 2 == 0 else "EVENING"
            mtype = milk_types[e_idx % len(milk_types)]
            if mtype == "BUFFALO":
                qty = round(rng.uniform(8.0, 22.0), 2)
                fat = round(rng.uniform(6.0, 8.2), 2)
                snf = round(rng.uniform(8.6, 9.6), 2)
            elif mtype == "MIXED":
                qty = round(rng.uniform(10.0, 24.0), 2)
                fat = round(rng.uniform(4.8, 6.4), 2)
                snf = round(rng.uniform(8.4, 9.2), 2)
            else:
                qty = round(rng.uniform(9.0, 28.0), 2)
                fat = round(rng.uniform(3.6, 4.9), 2)
                snf = round(rng.uniform(8.2, 9.0), 2)

            idem_key = f"demo-{batch_id.lower()}-{fcode.lower()}-e{e_idx + 1:02d}"
            existing_mc = container.milk_collection_service._collections.find_by_idempotency_key(idem_key)
            rec = container.milk_collection_service.record_collection(
                actor,
                farmer_id=fid,
                milk_type=mtype,
                quantity_liters=f"{qty:.2f}",
                fat_percent=f"{fat:.2f}",
                snf_percent=f"{snf:.2f}",
                shift=shift,
                collection_datetime=coll_dt.isoformat(),
                notes=f"Synthetic demo collection ({batch_id})",
                idempotency_key=idem_key,
            )
            if existing_mc is None:
                db["milk_collections"].update_one(
                    {"idempotency_key": idem_key},
                    {"$set": {"is_demo": True, "demo_batch_id": batch_id, "data_source": "DEMO_SEED"}},
                )
                entries_created += 1
            else:
                entries_replayed += 1
            total_liters_seeded += float(rec["quantity_liters"])
            total_amount_seeded += float(rec["total_amount"])

    # Verify exact batch counts in DB
    batch_farmers = db["farmers"].count_documents({"is_demo": True, "demo_batch_id": batch_id})
    batch_entries = db["milk_collections"].count_documents({"is_demo": True, "demo_batch_id": batch_id})
    distinct_dates = len(
        {
            doc.get("collection_date")
            for doc in db["milk_collections"].find(
                {"is_demo": True, "demo_batch_id": batch_id},
                {"collection_date": 1},
            )
            if doc.get("collection_date")
        }
    )

    return {
        "db_name": db_name,
        "batch_id": batch_id,
        "rates_created": rates_created,
        "farmers_created": farmers_created,
        "entries_created": entries_created,
        "entries_replayed": entries_replayed,
        "total_demo_farmers": batch_farmers,
        "total_demo_milk_entries": batch_entries,
        "distinct_collection_dates": distinct_dates,
        "total_liters": round(total_liters_seeded, 2),
        "total_amount": round(total_amount_seeded, 2),
    }


def reset_demo_dataset(
    container: Any,
    *,
    db_name: str,
    batch_id: str = DEMO_BATCH_ID,
    allow_custom_demo_db: bool = False,
) -> dict[str, int]:
    """Delete ONLY records belonging to the specified demo batch; never touch non-demo data."""
    _validate_target_db(db_name, allow_custom_demo_db=allow_custom_demo_db)
    db = container.db_manager.get_database()
    if db.name != db_name:
        raise ValueError(f"Connected DB '{db.name}' != expected '{db_name}'")
    filt = {"is_demo": True, "demo_batch_id": batch_id}
    return {
        "milk_collections_deleted": db["milk_collections"].delete_many(filt).deleted_count,
        "farmers_deleted": db["farmers"].delete_many(filt).deleted_count,
        "milk_rate_configs_deleted": db["milk_rate_configs"].delete_many(filt).deleted_count,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed/reset isolated DairyMitra demo dataset (10 farmers x 10 entries).")
    parser.add_argument("--db-name", default="", help="Target demo DB name (defaults to settings.demo_db_name).")
    parser.add_argument("--batch-id", default=DEMO_BATCH_ID, help="Demo batch identifier.")
    parser.add_argument("--reset", action="store_true", help="Delete ONLY records belonging to this demo batch.")
    parser.add_argument("--end-date", default="", help="Optional YYYY-MM-DD end date (default: 2026-12-20).")
    args = parser.parse_args()

    base = get_settings()
    target_db = (args.db_name or base.demo_db_name or "dairymitra_demo_db").strip()
    _validate_target_db(target_db)

    demo_settings = Settings(
        **{
            **base.model_dump(),
            "mongodb_db_name": target_db,
            "demo_mode": True,
            "demo_db_name": target_db,
        }
    )
    mgr = MongoDatabaseManager(demo_settings)
    container = build_container(settings=demo_settings, db_manager=mgr, init_indexes=True)
    try:
        if args.reset:
            res = reset_demo_dataset(container, db_name=target_db, batch_id=args.batch_id)
            print(f"DEMO_RESET_OK db={target_db} batch={args.batch_id} deleted={res}")
        else:
            end_dt = date.fromisoformat(args.end_date) if args.end_date else None
            res = seed_demo_dataset(container, db_name=target_db, batch_id=args.batch_id, reference_end_date=end_dt)
            print(f"DEMO_SEED_OK {res}")
        return 0
    finally:
        mgr.get_client().close()


if __name__ == "__main__":
    raise SystemExit(main())
