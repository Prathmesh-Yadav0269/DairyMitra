"""Tests for Phase 3 five-role RBAC, indexes, audit logging, and EN/HI/MR localization."""

import pytest

from src.core.exceptions import AccountInactiveError, AuthenticationError, AuthorizationError
from src.core.i18n import t
from src.db.indexes import PHASE3_COLLECTIONS, ensure_phase3_indexes
from src.security.rbac import ActorContext
from src.security.roles import Role
from src.services.system_service import AppContainer
from tests.fakes import FakeDatabase


def test_phase3_indexes_created(fake_db: FakeDatabase) -> None:
    ensure_phase3_indexes(fake_db)
    assert set(PHASE3_COLLECTIONS).issubset(set(fake_db.list_collection_names()))
    assert fake_db["inventory_items"].index_information()["uq_inventory_item_code"]["unique"] is True
    assert fake_db["suppliers"].index_information()["uq_suppliers_code"]["unique"] is True
    assert fake_db["feed_purchases"].index_information()["uq_feed_purchases_ref"]["unique"] is True
    assert fake_db["feed_sales"].index_information()["uq_feed_sales_ref"]["unique"] is True
    assert fake_db["farmer_payments"].index_information()["uq_farmer_payments_ref"]["unique"] is True
    assert fake_db["financial_transactions"].index_information()["uq_finance_tx_ref"]["unique"] is True


def test_phase3_five_role_rbac_and_audit(
    container: AppContainer,
    admin_actor: ActorContext,
) -> None:
    farmer = container.farmer_service.register_farmer(
        admin_actor,
        farmer_code="DM-F-701",
        full_name="RBAC Farmer",
        contact_number="9870000001",
        village="Satara",
        address="Lane 2",
    )
    container.milk_collection_service.record_collection(
        admin_actor,
        farmer_id=farmer["id"],
        milk_type="COW",
        quantity_liters="10",
        fat_percent="4.0",
        snf_percent="8.5",
        manual_rate="40",
    )
    sup = container.supplier_service.register_supplier(
        admin_actor,
        supplier_code="SUP-RBAC",
        name="RBAC Supplier",
        contact_number="9870000002",
        address="Pune",
    )
    item = container.inventory_service.register_item(
        admin_actor,
        item_code="ITEM-RBAC",
        name="RBAC Feed",
        category="CATTLE_FEED",
        unit="BAG",
        initial_stock="10",
        unit_cost="500",
    )

    actors: dict[Role, ActorContext] = {}
    for role in (Role.MANAGER, Role.ACCOUNTANT, Role.OPERATOR_STAFF, Role.VIEWER):
        uname = f"p3_{role.value.lower()}"
        container.user_service.create_user(
            admin_actor,
            username=uname,
            password="RolePass123",
            full_name=f"{role.value} User",
            role=role,
        )
        actors[role] = container.auth_service.login(uname, "RolePass123").actor

    # Unauthenticated direct calls denied
    with pytest.raises(AuthenticationError):
        container.inventory_service.search_items(None)
    with pytest.raises(AuthenticationError):
        container.farmer_payment_service.list_outstanding_balances(None)
    with pytest.raises(AuthenticationError):
        container.finance_service.get_financial_summary(None)

    # Inactive account denied
    inactive_mgr = ActorContext(
        user_id=actors[Role.MANAGER].user_id,
        username=actors[Role.MANAGER].username,
        full_name=actors[Role.MANAGER].full_name,
        role=Role.MANAGER,
        is_active=False,
    )
    with pytest.raises(AccountInactiveError):
        container.inventory_service.adjust_stock(
            inactive_mgr,
            item["id"],
            quantity_delta="1",
            reason="Should fail",
        )

    # VIEWER: read-only, all Phase 3 writes denied
    viewer = actors[Role.VIEWER]
    assert len(container.inventory_service.search_items(viewer)) == 1
    assert len(container.farmer_payment_service.list_outstanding_balances(viewer)) == 1
    assert container.finance_service.get_financial_summary(viewer)["net_balance"] == 0.0
    with pytest.raises(AuthorizationError):
        container.inventory_service.register_item(
            viewer,
            item_code="DENY-1",
            name="Denied",
            category="OTHER",
            unit="UNIT",
        )
    with pytest.raises(AuthorizationError):
        container.finance_service.record_transaction(
            viewer,
            tx_type="INCOME",
            category="OTHER_INCOME",
            account_type="CASH",
            amount="100",
            description="Denied",
        )

    # OPERATOR_STAFF: can register inventory, record purchases & feed sales; CANNOT adjust stock, pay farmers, or post finance
    op = actors[Role.OPERATOR_STAFF]
    op_sale = container.feed_sale_service.record_feed_sale(
        op,
        farmer_id=farmer["id"],
        item_id=item["id"],
        quantity="1",
        unit_price="550",
        payment_method="CASH",
    )
    assert op_sale["total_amount"] == 550.0
    with pytest.raises(AuthorizationError):
        container.inventory_service.adjust_stock(op, item["id"], quantity_delta="-1", reason="Op cannot adjust")
    with pytest.raises(AuthorizationError):
        container.feed_sale_service.correct_or_cancel_sale(op, op_sale["id"], reason="Op cannot cancel", cancel_sale=True)
    with pytest.raises(AuthorizationError):
        container.farmer_payment_service.record_payment(op, farmer_id=farmer["id"], amount="100", payment_method="CASH")
    with pytest.raises(AuthorizationError):
        container.finance_service.record_transaction(
            op,
            tx_type="EXPENSE",
            category="OTHER_EXPENSE",
            account_type="CASH",
            amount="50",
            description="Op cannot post finance",
        )

    # ACCOUNTANT: can record payments & finance; CANNOT adjust physical stock or manage suppliers/purchases
    acc = actors[Role.ACCOUNTANT]
    pay = container.farmer_payment_service.record_payment(
        acc,
        farmer_id=farmer["id"],
        amount="200",
        payment_method="CASH",
    )
    assert pay["amount"] == 200.0
    with pytest.raises(AuthorizationError):
        container.inventory_service.adjust_stock(acc, item["id"], quantity_delta="1", reason="Accountant cannot adjust stock")
    with pytest.raises(AuthorizationError):
        container.feed_purchase_service.record_purchase(
            acc,
            supplier_id=sup["id"],
            item_id=item["id"],
            quantity="1",
            unit_price="500",
        )

    # MANAGER: can adjust stock & cancel feed sales
    mgr = actors[Role.MANAGER]
    adj = container.inventory_service.adjust_stock(mgr, item["id"], quantity_delta="2", reason="Physical recount surplus")
    assert adj["current_stock"] == 11.0

    # Verify audit trail captured Phase 3 events + denied calls
    events = container.audit_service.list_events(admin_actor, limit=100)
    actions = {(e["module"], e["action"], e["outcome"]) for e in events}
    assert ("inventory", "register_inventory_item", "SUCCESS") in actions
    assert ("feed_sales", "record_feed_sale", "SUCCESS") in actions
    assert ("farmer_payments", "record_farmer_payment", "SUCCESS") in actions
    assert ("inventory", "adjust_inventory_stock", "SUCCESS") in actions
    assert ("finance", "permission_denied:finance:create", "DENIED") in actions


def test_multilingual_phase3_keys_available() -> None:
    keys = (
        "nav_inventory",
        "nav_feed_purchases",
        "nav_feed_sales",
        "nav_farmer_payments",
        "nav_finance",
        "nav_financial_reports",
        "stock_adjustment",
        "net_outstanding",
    )
    for key in keys:
        en_v = t(key, "en")
        hi_v = t(key, "hi")
        mr_v = t(key, "mr")
        assert en_v != key
        assert hi_v != key and hi_v != en_v
        assert mr_v != key and mr_v != en_v
