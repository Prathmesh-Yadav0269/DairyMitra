"""Farmer Payments & Outstanding Balances Streamlit page."""

import streamlit as st

from src.core.exceptions import DairyMitraError
from src.core.i18n import t
from src.security.permissions import Permission
from src.security.rbac import ActorContext, has_permission, require_authenticated
from src.services.system_service import AppContainer
from src.ui.components import format_inr, humanize_rows, render_page_header
from src.ui.layout import render_safe_error
from src.ui.session_state import get_or_create_form_idempotency_key, rotate_form_idempotency_key

_PAY_METHODS = ["CASH", "BANK_TRANSFER", "UPI", "CHEQUE"]


def render_farmer_payments_page(
    container: AppContainer,
    actor: ActorContext | None,
    lang: str,
) -> None:
    verified = require_authenticated(actor)
    if not has_permission(verified, Permission.FARMER_PAYMENTS_READ):
        st.error(t("no_permission", lang))
        return

    render_page_header(t("farmer_payments_heading", lang), subtitle="Settle net farmer milk dues after credit feed deductions.", icon="💳")

    can_create = has_permission(verified, Permission.FARMER_PAYMENTS_CREATE)
    tab_names = ["Outstanding Balances", "Payment History"]
    if can_create:
        tab_names.insert(0, t("record_payment", lang))

    tabs = st.tabs(tab_names)
    idx = 0

    if can_create:
        with tabs[idx]:
            try:
                balances = container.farmer_payment_service.list_outstanding_balances(verified)
            except DairyMitraError as exc:
                render_safe_error(exc)
                balances = []

            payable = [b for b in balances if b["net_payable_balance"] > 0]
            if not payable:
                st.info("No farmers currently have outstanding payable balances.")
            else:
                sel_fid = st.selectbox(
                    t("select_farmer", lang),
                    options=[b["farmer_id"] for b in payable],
                    format_func=lambda fid: next(
                        f"{x['farmer_code']} - {x['farmer_name']} (Due: {x['net_payable_balance']})"
                        for x in payable
                        if x["farmer_id"] == fid
                    ),
                )
                bal = next(b for b in payable if b["farmer_id"] == sel_fid)
                m1, m2, m3, m4 = st.columns(4)
                m1.metric(t("gross_milk_earnings", lang), format_inr(bal["gross_milk_earnings"], decimals=2))
                m2.metric(t("feed_credit_dues", lang), format_inr(bal["feed_credit_dues"], decimals=2))
                m3.metric(t("total_paid", lang), format_inr(bal["total_payments_made"], decimals=2))
                m4.metric(t("net_outstanding", lang), format_inr(bal["net_payable_balance"], decimals=2))

                with st.form("farmer_payment_form", clear_on_submit=False):
                    p_amt = st.number_input(
                        "Payment Amount",
                        min_value=0.01,
                        max_value=float(bal["net_payable_balance"]),
                        value=float(bal["net_payable_balance"]),
                        step=1.0,
                    )
                    p_method = st.selectbox(t("payment_method", lang), options=_PAY_METHODS)
                    p_date = st.date_input(t("payment_date", lang))
                    p_ext = st.text_input("External Ref / UTR / Cheque No.", max_chars=100)
                    p_notes = st.text_input(t("notes_optional", lang), max_chars=300)
                    confirmed = st.checkbox(t("confirm_action", lang))
                    p_sub = st.form_submit_button(t("record_payment", lang))

                if p_sub:
                    if not confirmed:
                        st.warning(t("confirm_action", lang))
                    else:
                        idem_key = get_or_create_form_idempotency_key("farmer_payment_form")
                        try:
                            created = container.farmer_payment_service.record_payment(
                                verified,
                                farmer_id=sel_fid,
                                amount=p_amt,
                                payment_method=p_method,
                                payment_datetime=p_date,
                                external_reference=p_ext or None,
                                notes=p_notes or None,
                                idempotency_key=idem_key,
                            )
                            rotate_form_idempotency_key("farmer_payment_form")
                            st.success(f"{created['payment_ref']} | Paid: {created['amount']}")
                            st.rerun()
                        except DairyMitraError as exc:
                            render_safe_error(exc)
        idx += 1

    with tabs[idx]:
        only_due = st.checkbox("Show only farmers with outstanding balance > 0", value=False)
        try:
            all_bal = container.farmer_payment_service.list_outstanding_balances(
                verified,
                only_with_dues=only_due,
            )
            if not all_bal:
                st.info(t("no_records", lang))
            else:
                bal_rows = [
                    {
                        "Farmer Code": b.get("farmer_code", ""),
                        "Farmer Name": b.get("farmer_name", ""),
                        "Milk Earnings (₹)": b.get("gross_milk_earnings", 0.0),
                        "Feed Credit (₹)": b.get("feed_credit_dues", 0.0),
                        "Paid (₹)": b.get("total_payments_made", 0.0),
                        "Net Payable (₹)": b.get("net_payable_balance", 0.0),
                    }
                    for b in all_bal
                ]
                st.dataframe(bal_rows, use_container_width=True, hide_index=True)
        except DairyMitraError as exc:
            render_safe_error(exc)
    idx += 1

    with tabs[idx]:
        q_text = st.text_input("Search Payment Ref / Farmer", key="fpay_q")
        try:
            payments = container.farmer_payment_service.list_payments(verified, query_text=q_text or None)
        except DairyMitraError as exc:
            render_safe_error(exc)
            payments = []

        if not payments:
            st.info(t("no_records", lang))
        else:
            st.dataframe(humanize_rows(payments), use_container_width=True, hide_index=True)
            if has_permission(verified, Permission.FARMER_PAYMENTS_CORRECT):
                eligible = [p for p in payments if p["status"] != "CANCELLED"]
                if eligible:
                    with st.expander(t("correct_record", lang), expanded=False):
                        sel_pid = st.selectbox(
                            t("payment_ref", lang),
                            options=[p["id"] for p in eligible],
                            format_func=lambda pid: next(
                                f"{x['payment_ref']} ({x['farmer_code']} - {x['amount']})"
                                for x in eligible
                                if x["id"] == pid
                            ),
                        )
                        target = next(x for x in eligible if x["id"] == sel_pid)
                        with st.form(f"corr_fpay_{sel_pid}"):
                            c_amt = st.number_input("Amount", min_value=0.01, value=float(target["amount"]))
                            c_reason = st.text_input(t("correction_reason", lang), max_chars=300)
                            c_cancel = st.checkbox("Cancel payment")
                            confirmed = st.checkbox(t("confirm_action", lang))
                            c_sub = st.form_submit_button(t("save_changes", lang))

                        if c_sub:
                            if not confirmed:
                                st.warning(t("confirm_action", lang))
                            else:
                                try:
                                    container.farmer_payment_service.correct_or_cancel_payment(
                                        verified,
                                        sel_pid,
                                        reason=c_reason,
                                        amount=c_amt,
                                        cancel_payment=c_cancel,
                                    )
                                    st.success(t("save_changes", lang))
                                    st.rerun()
                                except DairyMitraError as exc:
                                    render_safe_error(exc)
