"""Tests for Phase 2 Farmer Management module and historical preservation."""

import pytest

from src.core.exceptions import ConflictError, NotFoundError, ValidationError
from src.services.system_service import AppContainer


def test_register_farmer_success_and_duplicate_rejected(
    container: AppContainer,
    admin_actor,
) -> None:
    farmer = container.farmer_service.register_farmer(
        admin_actor,
        farmer_code="dm-f-001",
        full_name="Suresh Shinde",
        contact_number="+91 9876543210",
        village="Baramati",
        address="Plot 12, Near Milk Chilling Center",
        milk_types_supplied=["cow", "buffalo"],
    )
    assert farmer["farmer_code"] == "DM-F-001"
    assert farmer["contact_number"] == "+919876543210"
    assert farmer["milk_types_supplied"] == ["COW", "BUFFALO"]
    assert farmer["is_active"] is True

    with pytest.raises(ConflictError):
        container.farmer_service.register_farmer(
            admin_actor,
            farmer_code="DM-F-001",
            full_name="Duplicate Farmer",
            contact_number="9876543211",
            village="Baramati",
            address="Somewhere",
        )


def test_register_farmer_rejects_invalid_inputs(
    container: AppContainer,
    admin_actor,
) -> None:
    with pytest.raises(ValidationError):
        container.farmer_service.register_farmer(
            admin_actor,
            farmer_code="A",  # too short
            full_name="Valid Name",
            contact_number="9876543210",
            village="Pune",
            address="Road 1",
        )

    with pytest.raises(ValidationError):
        container.farmer_service.register_farmer(
            admin_actor,
            farmer_code="DM-F-002",
            full_name="Valid Name",
            contact_number="12345",  # invalid phone
            village="Pune",
            address="Road 1",
        )

    with pytest.raises(ValidationError):
        container.farmer_service.register_farmer(
            admin_actor,
            farmer_code="DM-F-003",
            full_name="Valid Name",
            contact_number="9876543210",
            village="Pune",
            address="Road 1",
            milk_types_supplied=["GOAT"],  # invalid milk type
        )


def test_update_search_and_deactivate_preserves_history(
    container: AppContainer,
    admin_actor,
) -> None:
    f1 = container.farmer_service.register_farmer(
        admin_actor,
        farmer_code="F101",
        full_name="Ramesh Jadhav",
        contact_number="9811111111",
        village="Shirur",
        address="Ward 3",
        milk_types_supplied=["COW"],
    )
    f2 = container.farmer_service.register_farmer(
        admin_actor,
        farmer_code="F102",
        full_name="Anita Kale",
        contact_number="9822222222",
        village="Indapur",
        address="Ward 5",
        milk_types_supplied=["BUFFALO"],
    )

    # Record collection before deactivation
    container.milk_collection_service.record_collection(
        admin_actor,
        farmer_id=f1["id"],
        milk_type="COW",
        quantity_liters="10.00",
        fat_percent="4.2",
        snf_percent="8.5",
        manual_rate="40.00",
    )

    updated = container.farmer_service.update_farmer(
        admin_actor,
        f1["id"],
        village="Shirur East",
        contact_number="9833333333",
    )
    assert updated["village"] == "Shirur East"
    assert updated["contact_number"] == "9833333333"

    # Search by village / query / milk_type
    by_village = container.farmer_service.search_farmers(admin_actor, village="Indapur")
    assert [x["farmer_code"] for x in by_village] == ["F102"]

    by_text = container.farmer_service.search_farmers(admin_actor, query_text="Ramesh")
    assert [x["farmer_code"] for x in by_text] == ["F101"]

    # Deactivate F101: historical collections remain intact
    deactivated = container.farmer_service.set_farmer_active_status(admin_actor, f1["id"], False)
    assert deactivated["is_active"] is False

    history = container.report_service.get_farmer_history(admin_actor, f1["id"])
    assert history["farmer"]["is_active"] is False
    assert history["summary"]["entries"] == 1
    assert history["summary"]["total_quantity_liters"] == 10.0

    # Inactive farmer cannot receive new collection
    with pytest.raises(ValidationError):
        container.milk_collection_service.record_collection(
            admin_actor,
            farmer_id=f1["id"],
            milk_type="COW",
            quantity_liters="5.00",
            fat_percent="4.0",
            snf_percent="8.4",
            manual_rate="40.00",
        )

    with pytest.raises(NotFoundError):
        container.farmer_service.get_farmer(admin_actor, "507f1f77bcf86cd799439011")
