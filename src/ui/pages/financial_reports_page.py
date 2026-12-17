"""Phase 3 Financial, Inventory, and Farmer Payment Reports Streamlit page."""

import streamlit as st

from src.core.exceptions import DairyMitraError
from src.core.i18n import t
from src.security.permissions import Permission
from src.security.rbac import ActorContext, has_permission, require_authenticated
from src.services.system_service import AppContainer
from src.ui.layout import render_safe_error


def render_financial_reports_page(
    container: AppContainer,
    actor: ActorContext | None,
    lang: str,
) -> None:
    verified = require_authenticated(actor)
    if not (
        has_permission(verified, Permission.REPORTS_READ)
        and has_permission(verified, Permission.FINANCE_READ)
    ):
        st.error(t("no_permission", lang))
        return

    st.header(t("financial_reports_heading", lang))

    c1, c2 = st.columns(2)
    with c1:
        use_start = st.checkbox(t("start_date", lang), value=False, key="frep_use_s")
        start_date = st.date_input(t("start_date", lang), key="frep_s") if use_start else None
    with c2:
        use_end = st.checkbox(t("end_date", lang), value=False, key="frep_use_e")
        end_date = st.date_input(t("end_date", lang), key="frep_e") if use_end else None

    try:
        report = container.report_service.get_financial_report(
            verified,
            start_date=start_date,
            end_date=end_date,
        )
    except DairyMitraError as exc:
        render_safe_error(exc)
        return

    fin = report["finance"]
    inv = report["inventory"]
    pur = report["feed_purchases"]
    fs = report["feed_sales"]
    pay = report["farmer_payments"]

    m1, m2, m3, m4 = st.columns(4)
    m1.metric(t("total_income", lang), fin["total_income"])
    m2.metric(t("total_expense", lang), fin["total_expense"])
    m3.metric(t("net_balance", lang), fin["net_balance"])
    m4.metric(t("stock_value", lang), inv["total_valuation"])

    m5, m6, m7, m8 = st.columns(4)
    m5.metric("Feed Purchases Total", pur["total_amount"])
    m6.metric("Feed Sales Total", fs["total_amount"])
    m7.metric("Farmer Payments Paid", pay["total_paid"])
    m8.metric("Outstanding Payables", pay["total_outstanding_payables"])

    st.subheader(t("low_stock_alert", lang))
    if inv["low_stock_items"]:
        st.dataframe(inv["low_stock_items"], use_container_width=True, hide_index=True)
    else:
        st.info("No low-stock items.")

    st.subheader("Income & Expense by Category")
    if fin["by_category"]:
        st.dataframe(fin["by_category"], use_container_width=True, hide_index=True)
    else:
        st.info(t("no_records", lang))

    st.subheader("Farmer Outstanding Balances")
    if pay["outstanding_farmers"]:
        st.dataframe(pay["outstanding_farmers"], use_container_width=True, hide_index=True)
    else:
        st.info("No outstanding farmer balances.")
