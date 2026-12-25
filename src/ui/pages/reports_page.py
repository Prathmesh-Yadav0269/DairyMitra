"""Operational History and Summaries Streamlit page."""

import streamlit as st

from src.core.exceptions import DairyMitraError
from src.core.i18n import t
from src.security.permissions import Permission
from src.security.rbac import ActorContext, has_permission, require_authenticated
from src.services.system_service import AppContainer
from src.ui.components import render_page_header
from src.ui.layout import render_safe_error


def render_reports_page(
    container: AppContainer,
    actor: ActorContext | None,
    lang: str,
) -> None:
    """Render daily collection, milk-type/FAT/SNF, farmer-wise, and sales summaries."""
    verified = require_authenticated(actor)
    if not has_permission(verified, Permission.REPORTS_READ):
        st.error(t("no_permission", lang))
        return

    render_page_header(t("reports_heading", lang), subtitle="Date-range cooperative intake, sales, and payout summaries.", icon="📋")

    c1, c2 = st.columns(2)
    with c1:
        use_start = st.checkbox(t("start_date", lang), value=False)
        start_date = st.date_input(t("start_date", lang), key="rep_start") if use_start else None
    with c2:
        use_end = st.checkbox(t("end_date", lang), value=False)
        end_date = st.date_input(t("end_date", lang), key="rep_end") if use_end else None

    try:
        overview = container.report_service.get_operations_overview(
            verified,
            start_date=start_date,
            end_date=end_date,
        )
    except DairyMitraError as exc:
        render_safe_error(exc)
        return

    coll = overview["collections"]
    sales = overview["sales"]

    st.subheader(t("collection_vs_sales_summary", lang))
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Collected (L)", coll["overall"]["total_quantity_liters"])
    m2.metric("Collection Value", coll["overall"]["total_amount"])
    m3.metric("Sold (L)", sales["overall"]["total_quantity_liters"])
    m4.metric("Sales Value", sales["overall"]["total_amount"])

    st.subheader(t("daily_collection_summary", lang))
    if coll["daily"]:
        st.dataframe(coll["daily"], use_container_width=True, hide_index=True)
    else:
        st.info(t("no_records", lang))

    st.subheader(t("milk_type_summary", lang))
    if coll["by_milk_type"]:
        st.dataframe(coll["by_milk_type"], use_container_width=True, hide_index=True)
    else:
        st.info(t("no_records", lang))

    st.subheader(t("farmer_wise_summary", lang))
    if coll["by_farmer"]:
        st.dataframe(coll["by_farmer"], use_container_width=True, hide_index=True)
    else:
        st.info(t("no_records", lang))

    st.subheader(t("daily_sales_summary", lang))
    if sales["daily"]:
        st.dataframe(sales["daily"], use_container_width=True, hide_index=True)
    else:
        st.info(t("no_records", lang))
