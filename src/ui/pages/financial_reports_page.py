"""Phase 3 Financial, Inventory, and Farmer Payment Reports Streamlit page."""

import streamlit as st

from src.core.exceptions import DairyMitraError
from src.core.i18n import t
from src.security.permissions import Permission
from src.security.rbac import ActorContext, has_permission, require_authenticated
from src.services.system_service import AppContainer
from src.ui.components import format_inr, humanize_rows, render_page_header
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

    render_page_header(t("financial_reports_heading", lang), subtitle="Cash/bank summaries, feed stock valuation, and payables reports.", icon="💹")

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
    m1.metric(t("total_income", lang), format_inr(fin["total_income"], decimals=2))
    m2.metric(t("total_expense", lang), format_inr(fin["total_expense"], decimals=2))
    m3.metric(t("net_balance", lang), format_inr(fin["net_balance"], decimals=2))
    m4.metric(t("stock_value", lang), format_inr(inv["total_valuation"], decimals=2))

    m5, m6, m7, m8 = st.columns(4)
    m5.metric("Feed Purchases Total", format_inr(pur["total_amount"], decimals=2))
    m6.metric("Feed Sales Total", format_inr(fs["total_amount"], decimals=2))
    m7.metric("Farmer Payments Paid", format_inr(pay["total_paid"], decimals=2))
    m8.metric("Outstanding Payables", format_inr(pay["total_outstanding_payables"], decimals=2))

    st.subheader(t("low_stock_alert", lang))
    if inv["low_stock_items"]:
        st.dataframe(humanize_rows(inv["low_stock_items"]), use_container_width=True, hide_index=True)
    else:
        st.info("No low-stock items.")

    st.subheader("Income & Expense by Category")
    if fin["by_category"]:
        st.dataframe(humanize_rows(fin["by_category"]), use_container_width=True, hide_index=True)
    else:
        st.info(t("no_records", lang))

    st.subheader("Farmer Outstanding Balances")
    if pay["outstanding_farmers"]:
        bal_rows = [
            {
                "Farmer Code": b.get("farmer_code", ""),
                "Farmer Name": b.get("farmer_name", ""),
                "Milk Earnings (₹)": b.get("gross_milk_earnings", 0.0),
                "Feed Credit (₹)": b.get("feed_credit_dues", 0.0),
                "Paid (₹)": b.get("total_payments_made", 0.0),
                "Net Payable (₹)": b.get("net_payable_balance", 0.0),
            }
            for b in pay["outstanding_farmers"]
        ]
        st.dataframe(bal_rows, use_container_width=True, hide_index=True)
    else:
        st.info("No outstanding farmer balances.")
