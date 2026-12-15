"""Database package for DairyMitra."""

from src.db.connection import MongoDatabaseManager, get_db_manager, reset_db_manager
from src.db.indexes import (
    ensure_all_indexes,
    ensure_phase1_indexes,
    ensure_phase2_indexes,
    ensure_phase3_indexes,
    ensure_phase4_indexes,
)

__all__ = [
    "MongoDatabaseManager",
    "get_db_manager",
    "reset_db_manager",
    "ensure_phase1_indexes",
    "ensure_phase2_indexes",
    "ensure_phase3_indexes",
    "ensure_phase4_indexes",
    "ensure_all_indexes",
]
