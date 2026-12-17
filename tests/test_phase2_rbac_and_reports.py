"""Tests for Phase 2 five-role RBAC, operational summaries, indexes, and i18n."""

import pytest

from src.core.exceptions import AccountInactiveError, AuthenticationError, AuthorizationError
from src.core.i18n import t
from src.db.indexes import (
    FARMERS_COLLECTION,
    MILK_COLLECTIONS_COLLECTION,
    MILK_RATE_CONFIGS_COLLECTION,
    MILK_SALES_COLLECTION,
    ensure_phase2_indexes,
)
from src.security.permissions import Permission
from src.security.rbac import ActorContext, has_permission
from src.security.roles import Role
from src.services.system_service import AppContainer
from tests.fakes import FakeDatabase


def test_phase2_indexes_created_and_enforced(fake_db: FakeDatabase) -> None:
    ensure_phase2_indexes(fake_db)
    collections = set(fake_db.list_collection_names())
    assert {
        FARMERS_COLLECTION,
        MILK_RATE_CONFIGS_COLLECTION,
        MILK_COLLECTIONS_COLLECTION,
        MILK_SALES_COLLECTION,
    }.issubset(collections)

    assert fake_db[FARMERS_COLLECTION].index_information()["uq_farmers_code"]["unique"] is True
    assert fake_db[MILK_COLLECTIONS_COLLECTION].index_information()["uq_milk_collections_ref"]["unique"] is True
    assert fake_db[MILK_SALES_COLLECTION].index_information()["uq_milk_sales_ref"]["unique"] is True


def test_phase2_five_role_rbac_and_direct_service_enforcement(
    container: AppContainer,
    admin_actor: ActorContext,
) -> None:
    # Seed baseline farmer/collection/sale via admin
    farmer = container.farmer_service.register_farmer(
        admin_actor,
        farmer_code="F301",
        full_name="Base Farmer",
        contact_number="9800000001",
        village="Kolhapur",
        address="Lane 1",
    )
    coll = container.milk_collection_service.record_collection(
        admin_actor,
        farmer_id=farmer["id"],
        milk_type="COW",
        quantity_liters="10",
        fat_percent="4.0",
        snf_percent="8.5",
        manual_rate="40",
    )
    sale = container.milk_sale_service.record_sale(
        admin_actor,
        milk_type="COW",
        quantity_liters="5",
        sale_rate_per_liter="50",
        buyer_name="Buyer One",
    )

    actors: dict[Role, ActorContext] = {}
    for role in (Role.MANAGER, Role.ACCOUNTANT, Role.OPERATOR_STAFF, Role.VIEWER):
        uname = f"p2_{role.value.lower()}"
        container.user_service.create_user(
            admin_actor,
            username=uname,
            password="RolePass123",
            full_name=f"{role.value} User",
            role=role,
        )
        actors[role] = container.auth_service.login(uname, "RolePass123").actor

    # Unauthenticated direct service calls fail
    with pytest.raises(AuthenticationError):
        container.farmer_service.search_farmers(None)
    with pytest.raises(AuthenticationError):
        container.milk_collection_service.list_collections(None)
    with pytest.raises(AuthenticationError):
        container.milk_sale_service.list_sales(None)
    with pytest.raises(AuthenticationError):
        container.report_service.get_operations_overview(None)

    # Inactive account rejected even with ADMIN role
    inactive_admin = ActorContext(
        user_id=admin_actor.user_id,
        username=admin_actor.username,
        full_name=admin_actor.full_name,
        role=Role.ADMIN,
        is_active=False,
    )
    with pytest.raises(AccountInactiveError):
        container.farmer_service.register_farmer(
            inactive_admin,
            farmer_code="F999",
            full_name="Blocked",
            contact_number="9800000009",
            village="Pune",
            address="Road 9",
        )

    # VIEWER: read-only access, all mutations denied
    viewer = actors[Role.VIEWER]
    assert len(container.farmer_service.search_farmers(viewer)) == 1
    assert len(container.milk_collection_service.list_collections(viewer)) == 1
    assert len(container.milk_sale_service.list_sales(viewer)) == 1
    assert container.report_service.get_operations_overview(viewer)["collections"]["overall"]["entries"] == 1

    with pytest.raises(AuthorizationError):
        container.farmer_service.register_farmer(
            viewer,
            farmer_code="F302",
            full_name="Denied",
            contact_number="9800000002",
            village="Pune",
            address="Road 2",
        )
    with pytest.raises(AuthorizationError):
        container.milk_collection_service.record_collection(
            viewer,
            farmer_id=farmer["id"],
            milk_type="COW",
            quantity_liters="5",
            fat_percent="4.0",
            snf_percent="8.5",
            manual_rate="40",
        )
    with pytest.raises(AuthorizationError):
        container.milk_sale_service.record_sale(
            viewer,
            milk_type="COW",
            quantity_liters="2",
            sale_rate_per_liter="50",
            buyer_name="Denied Buyer",
        )

    # OPERATOR_STAFF: can register/update farmer, record collections & sales; CANNOT deactivate/correct/manage rates
    op = actors[Role.OPERATOR_STAFF]
    op_farmer = container.farmer_service.register_farmer(
        op,
        farmer_code="F303",
        full_name="Op Farmer",
        contact_number="9800000003",
        village="Sangli",
        address="Road 3",
    )
    assert op_farmer["farmer_code"] == "F303"
    with pytest.raises(AuthorizationError):
        container.farmer_service.set_farmer_active_status(op, farmer["id"], False)
    with pytest.raises(AuthorizationError):
        container.milk_collection_service.correct_collection(
            op,
            coll["id"],
            reason="Operator should not correct",
            quantity_liters="12",
        )
    with pytest.raises(AuthorizationError):
        container.milk_rate_service.configure_linear_rule(
            op,
            config_code="OP-DENIED",
            milk_type="COW",
            base_rate="20",
            fat_factor="4",
            snf_factor="1",
        )

    # ACCOUNTANT: can read collections/farmers/reports & record sales; CANNOT create farmers/collections/correct
    acc = actors[Role.ACCOUNTANT]
    assert has_permission(acc, Permission.MILK_SALES_CREATE) is True
    assert has_permission(acc, Permission.MILK_COLLECTION_CREATE) is False
    with pytest.raises(AuthorizationError):
        container.milk_collection_service.record_collection(
            acc,
            farmer_id=farmer["id"],
            milk_type="COW",
            quantity_liters="5",
            fat_percent="4.0",
            snf_percent="8.5",
            manual_rate="40",
        )
    with pytest.raises(AuthorizationError):
        container.milk_sale_service.correct_sale(
            acc,
            sale["id"],
            reason="Accountant cannot override sales",
            quantity_liters="6",
        )

    # MANAGER: can manage rates, deactivate farmers, and correct records
    mgr = actors[Role.MANAGER]
    corrected = container.milk_collection_service.correct_collection(
        mgr,
        coll["id"],
        reason="Manager verified slip quantity",
        quantity_liters="12",
    )
    assert corrected["quantity_liters"] == 12.0


def test_operational_summaries_exclude_voided_and_cancelled_records(
    container: AppContainer,
    admin_actor: ActorContext,
) -> None:
    f1 = container.farmer_service.register_farmer(
        admin_actor,
        farmer_code="F401",
        full_name="Farmer One",
        contact_number="9811110001",
        village="Nashik",
        address="A1",
    )
    f2 = container.farmer_service.register_farmer(
        admin_actor,
        farmer_code="F402",
        full_name="Farmer Two",
        contact_number="9811110002",
        village="Nashik",
        address="A2",
    )

    c1 = container.milk_collection_service.record_collection(
        admin_actor,
        farmer_id=f1["id"],
        milk_type="COW",
        quantity_liters="10.00",
        fat_percent="4.00",
        snf_percent="8.50",
        collection_datetime="2026-12-10",
        manual_rate="40.00",
    )
    c2 = container.milk_collection_service.record_collection(
        admin_actor,
        farmer_id=f2["id"],
        milk_type="BUFFALO",
        quantity_liters="20.00",
        fat_percent="7.00",
        snf_percent="9.00",
        collection_datetime="2026-12-10",
        manual_rate="60.00",
    )
    c_void = container.milk_collection_service.record_collection(
        admin_actor,
        farmer_id=f1["id"],
        milk_type="COW",
        quantity_liters="50.00",
        fat_percent="4.00",
        snf_percent="8.50",
        collection_datetime="2026-12-10",
        manual_rate="40.00",
    )
    container.milk_collection_service.correct_collection(
        admin_actor,
        c_void["id"],
        reason="Duplicate test entry",
        void_record=True,
    )

    s1 = container.milk_sale_service.record_sale(
        admin_actor,
        milk_type="BUFFALO",
        quantity_liters="15.00",
        sale_rate_per_liter="65.00",
        buyer_name="Dairy Mart",
        sale_datetime="2026-12-10",
    )
    s_cancel = container.milk_sale_service.record_sale(
        admin_actor,
        milk_type="COW",
        quantity_liters="10.00",
        sale_rate_per_liter="50.00",
        buyer_name="Cancelled Order",
        sale_datetime="2026-12-10",
    )
    container.milk_sale_service.correct_sale(
        admin_actor,
        s_cancel["id"],
        reason="Cancelled by customer",
        cancel_sale=True,
    )

    overview = container.report_service.get_operations_overview(
        admin_actor,
        start_date="2026-12-10",
        end_date="2026-12-10",
    )
    coll_overall = overview["collections"]["overall"]
    assert coll_overall["entries"] == 2
    assert overview["collections"]["voided_count"] == 1
    assert coll_overall["total_quantity_liters"] == 30.0
    assert coll_overall["total_amount"] == 1600.0
    # Weighted avg FAT: (10*4 + 20*7) / 30 = 180/30 = 6.0
    assert coll_overall["weighted_avg_fat"] == 6.0

    assert len(overview["collections"]["by_milk_type"]) == 2
    assert len(overview["collections"]["by_farmer"]) == 2

    sales_overall = overview["sales"]["overall"]
    assert sales_overall["entries"] == 1
    assert overview["sales"]["cancelled_count"] == 1
    assert sales_overall["total_quantity_liters"] == 15.0
    assert sales_overall["total_amount"] == 975.0


def test_multilingual_phase2_keys_available() -> None:
    for key in ("nav_farmers", "nav_milk_collections", "nav_milk_sales", "nav_reports", "register_farmer"):
        en_val = t(key, "en")
        hi_val = t(key, "hi")
        mr_val = t(key, "mr")
        assert en_val != key
        assert hi_val != key and hi_val != en_val
        assert mr_val != key and mr_val != en_val
