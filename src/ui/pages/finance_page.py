"""Financial Management (Income, Expenses, Cash & Bank Balances) Streamlit page."""

import streamlit as st

from src.core.exceptions import DairyMitraError
from src.core.i18n import t
from src.security.permissions import Permission
from src.security.rbac import ActorContext, has_permission, require_authenticated
from src.services.system_service import AppContainer
from src.ui.components import format_inr, humanize_rows, render_page_header
from src.ui.layout import render_safe_error

_INCOME_CATS = ["MILK_SALE", "FEED_SALE", "MEMBERSHIP_FEE", "SUBSIDY_GRANT", "OTHER_INCOME"]
_EXPENSE_CATS = ["FARMER_PAYMENT", "FEED_PURCHASE", "SALARY", "TRANSPORT", "UTILITIES", "MAINTENANCE", "OTHER_EXPENSE"]


def render_finance_page(container: AppContainer, actor: ActorContext | None, lang: str) -> None:
    verified = require_authenticated(actor)
    if not has_permission(verified, Permission.FINANCE_READ):
        st.error(t("no_permission", lang))
        return

    render_page_header(t("finance_heading", lang), subtitle="Cash and bank income/expense ledger with audit-safe corrections.", icon="📒")

    try:
        summary = container.finance_service.get_financial_summary(verified)
        m1, m2, m3, m4, m5 = st.columns(5)
        m1.metric(t("total_income", lang), format_inr(summary["total_income"], decimals=2))
        m2.metric(t("total_expense", lang), format_inr(summary["total_expense"], decimals=2))
        m3.metric(t("net_balance", lang), format_inr(summary["net_balance"], decimals=2))
        m4.metric(t("cash_balance", lang), format_inr(summary["cash_balance"], decimals=2))
        m5.metric(t("bank_balance", lang), format_inr(summary["bank_balance"], decimals=2))
    except DairyMitraError as exc:
        render_safe_error(exc)

    can_create = has_permission(verified, Permission.FINANCE_CREATE)
    tab_names = ["Ledger History"]
    if can_create:
        tab_names.insert(0, t("record_transaction", lang))

    tabs = st.tabs(tab_names)
    idx = 0

    if can_create:
        with tabs[idx]:
            tx_type = st.selectbox(t("tx_type", lang), options=["INCOME", "EXPENSE"], key="fin_tx_type")
            cats = _INCOME_CATS if tx_type == "INCOME" else _EXPENSE_CATS
            with st.form("finance_tx_form", clear_on_submit=True):
                c1, c2 = st.columns(2)
                with c1:
                    category = st.selectbox(t("category", lang), options=cats)
                    account_type = st.selectbox(t("account_type", lang), options=["CASH", "BANK"])
                    amount = st.number_input("Amount", min_value=0.01, step=1.0, value=1.0)
                with c2:
                    tx_date = st.date_input("Date")
                    ext_ref = st.text_input("External Reference (optional)", max_chars=100)
                    desc = st.text_input(t("description", lang), max_chars=300)
                sub = st.form_submit_button(t("record_transaction", lang))

            if sub:
                try:
                    created = container.finance_service.record_transaction(
                        verified,
                        tx_type=tx_type,
                        category=category,
                        account_type=account_type,
                        amount=amount,
                        description=desc,
                        transaction_datetime=tx_date,
                        external_reference=ext_ref or None,
                    )
                    st.success(f"{created['transaction_ref']} | {created['tx_type']} {created['amount']}")
                    st.rerun()
                except DairyMitraError as exc:
                    render_safe_error(exc)
        idx += 1

    with tabs[idx]:
        f1, f2, f3 = st.columns(3)
        with f1:
            q_text = st.text_input("Search Ref / Description", key="fin_q")
        with f2:
            t_filter = st.selectbox(t("tx_type", lang), options=["ALL", "INCOME", "EXPENSE"], key="fin_tf")
        with f3:
            a_filter = st.selectbox(t("account_type", lang), options=["ALL", "CASH", "BANK"], key="fin_af")

        try:
            txs = container.finance_service.list_transactions(
                verified,
                tx_type=None if t_filter == "ALL" else t_filter,
                account_type=None if a_filter == "ALL" else a_filter,
                query_text=q_text or None,
            )
        except DairyMitraError as exc:
            render_safe_error(exc)
            txs = []

        if not txs:
            st.info(t("no_records", lang))
        else:
            st.dataframe(humanize_rows(txs), use_container_width=True, hide_index=True)

            if has_permission(verified, Permission.FINANCE_CORRECT):
                manual_eligible = [
                    x for x in txs if x["source_module"] == "manual" and x["status"] != "CANCELLED"
                ]
                if manual_eligible:
                    with st.expander(t("correct_record", lang), expanded=False):
                        sel_tid = st.selectbox(
                            "Transaction Ref",
                            options=[x["id"] for x in manual_eligible],
                            format_func=lambda tid: next(
                                f"{x['transaction_ref']} ({x['tx_type']} {x['amount']})"
                                for x in manual_eligible
                                if x["id"] == tid
                            ),
                        )
                        target = next(x for x in manual_eligible if x["id"] == sel_tid)
                        with st.form(f"corr_fin_{sel_tid}"):
                            c_amt = st.number_input("Amount", min_value=0.01, value=float(target["amount"]))
                            c_desc = st.text_input(t("description", lang), value=target["description"])
                            c_reason = st.text_input(t("correction_reason", lang), max_chars=300)
                            c_cancel = st.checkbox("Cancel transaction")
                            confirmed = st.checkbox(t("confirm_action", lang))
                            c_sub = st.form_submit_button(t("save_changes", lang))

                        if c_sub:
                            if not confirmed:
                                st.warning(t("confirm_action", lang))
                            else:
                                try:
                                    container.finance_service.correct_transaction(
                                        verified,
                                        sel_tid,
                                        reason=c_reason,
                                        amount=c_amt,
                                        description=c_desc,
                                        cancel_tx=c_cancel,
                                    )
                                    st.success(t("save_changes", lang))
                                    st.rerun()
                                except DairyMitraError as exc:
                                    render_safe_error(exc)
