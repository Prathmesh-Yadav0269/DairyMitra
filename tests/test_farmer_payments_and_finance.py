"""Tests for Phase 3 Farmer Payments, Financial Management, and Reports."""

import pytest

from src.core.exceptions import ConflictError, ValidationError
from src.services.system_service import AppContainer


def test_farmer_dues_partial_and_full_payments_and_overpayment_rejected(
    container: AppContainer,
    admin_actor,
) -> None:
    farmer = container.farmer_service.register_farmer(
        admin_actor,
        farmer_code="DM-F-601",
        full_name="Prakash Pawar",
        contact_number="9860000001",
        village="Indapur",
        address="Main Lane",
    )
    item = container.inventory_service.register_item(
        admin_actor,
        item_code="FEED-PAY-01",
        name="Feed Bag",
        category="CATTLE_FEED",
        unit="BAG",
        initial_stock="10",
        unit_cost="500",
    )

    # 20 L @ 50 = 1000 milk earnings
    container.milk_collection_service.record_collection(
        admin_actor,
        farmer_id=farmer["id"],
        milk_type="COW",
        quantity_liters="20.00",
        fat_percent="4.2",
        snf_percent="8.5",
        manual_rate="50.00",
        collection_datetime="2026-12-10",
    )
    # 1 bag @ 300 on CREDIT -> 300 feed credit due -> Net payable = 700.00
    container.feed_sale_service.record_feed_sale(
        admin_actor,
        farmer_id=farmer["id"],
        item_id=item["id"],
        quantity="1.00",
        unit_price="300.00",
        payment_method="CREDIT",
        sale_datetime="2026-12-10",
    )

    bal = container.farmer_payment_service.get_farmer_balance(admin_actor, farmer["id"])
    assert bal["gross_milk_earnings"] == 1000.0
    assert bal["feed_credit_dues"] == 300.0
    assert bal["net_payable_balance"] == 700.0

    # Overpayment > 700 rejected
    with pytest.raises(ValidationError):
        container.farmer_payment_service.record_payment(
            admin_actor,
            farmer_id=farmer["id"],
            amount="750.00",
            payment_method="CASH",
        )

    # Partial payment of 400
    p1 = container.farmer_payment_service.record_payment(
        admin_actor,
        farmer_id=farmer["id"],
        amount="400.00",
        payment_method="CASH",
        payment_datetime="2026-12-11",
        idempotency_key="fpay-001",
    )
    assert p1["payment_scope"] == "PARTIAL"
    assert p1["outstanding_before"] == 700.0
    assert p1["outstanding_after"] == 300.0

    # Duplicate idempotency rejected
    with pytest.raises(ConflictError):
        container.farmer_payment_service.record_payment(
            admin_actor,
            farmer_id=farmer["id"],
            amount="300.00",
            payment_method="CASH",
            idempotency_key="fpay-001",
        )

    # Full settlement of remaining 300 via Bank Transfer
    p2 = container.farmer_payment_service.record_payment(
        admin_actor,
        farmer_id=farmer["id"],
        amount="300.00",
        payment_method="BANK_TRANSFER",
        payment_datetime="2026-12-11",
        external_reference="UTR-998877",
    )
    assert p2["payment_scope"] == "FULL"
    assert p2["outstanding_after"] == 0.0

    # Further payment rejected when balance is 0
    with pytest.raises(ValidationError):
        container.farmer_payment_service.record_payment(
            admin_actor,
            farmer_id=farmer["id"],
            amount="10.00",
            payment_method="CASH",
        )

    # Cancelling p2 restores 300 outstanding balance & cancels linked bank expense
    container.farmer_payment_service.correct_or_cancel_payment(
        admin_actor,
        p2["id"],
        reason="Bank transfer bounced",
        cancel_payment=True,
    )
    bal_after = container.farmer_payment_service.get_farmer_balance(admin_actor, farmer["id"])
    assert bal_after["net_payable_balance"] == 300.0


def test_finance_manual_transactions_balances_and_reports(
    container: AppContainer,
    admin_actor,
) -> None:
    inc = container.finance_service.record_transaction(
        admin_actor,
        tx_type="INCOME",
        category="MILK_SALE",
        account_type="BANK",
        amount="5000.00",
        description="Union bulk milk settlement",
        transaction_datetime="2026-12-10",
        idempotency_key="fin-001",
    )
    exp = container.finance_service.record_transaction(
        admin_actor,
        tx_type="EXPENSE",
        category="UTILITIES",
        account_type="CASH",
        amount="800.00",
        description="Chilling plant electricity",
        transaction_datetime="2026-12-11",
    )
    assert inc["tx_type"] == "INCOME"
    assert exp["tx_type"] == "EXPENSE"

    with pytest.raises(ConflictError):
        container.finance_service.record_transaction(
            admin_actor,
            tx_type="INCOME",
            category="MILK_SALE",
            account_type="BANK",
            amount="5000.00",
            description="Duplicate submit",
            idempotency_key="fin-001",
        )

    # Date filter respected
    dec10 = container.finance_service.get_financial_summary(
        admin_actor,
        start_date="2026-12-10",
        end_date="2026-12-10",
    )
    assert dec10["total_income"] == 5000.0
    assert dec10["total_expense"] == 0.0
    assert dec10["bank_balance"] == 5000.0

    # Correct expense 800 -> 650
    corrected = container.finance_service.correct_transaction(
        admin_actor,
        exp["id"],
        reason="Corrected electricity bill after rebate",
        amount="650.00",
    )
    assert corrected["status"] == "CORRECTED"
    assert len(corrected["correction_history"]) == 1

    full_report = container.report_service.get_financial_report(admin_actor)
    assert full_report["finance"]["total_income"] == 5000.0
    assert full_report["finance"]["total_expense"] == 650.0
    assert full_report["finance"]["net_balance"] == 4350.0
    assert full_report["finance"]["bank_balance"] == 5000.0
    assert full_report["finance"]["cash_balance"] == -650.0
