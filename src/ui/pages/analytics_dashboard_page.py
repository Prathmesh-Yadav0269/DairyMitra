"""Phase 4 Historical Analytics & Operational Dashboards Streamlit page."""

import plotly.express as px
import streamlit as st

from src.core.exceptions import DairyMitraError
from src.core.i18n import t
from src.security.permissions import Permission
from src.security.rbac import ActorContext, has_permission, require_authenticated
from src.services.system_service import AppContainer
from src.ui.components import render_empty_state, render_page_header, style_plotly_figure
from src.ui.layout import render_safe_error


def render_analytics_dashboard_page(
    container: AppContainer,
    actor: ActorContext | None,
    lang: str,
) -> None:
    verified = require_authenticated(actor)
    if not has_permission(verified, Permission.ANALYTICS_READ):
        st.error(t("no_permission", lang))
        return

    render_page_header(
        t("analytics_heading", lang),
        subtitle="Historical cooperative performance across milk intake, quality, feed, and finance.",
        badge="Actual Records Only",
        badge_tone="success",
        icon="📊",
    )

    f1, f2, f3, f4 = st.columns(4)
    with f1:
        use_s = st.checkbox(t("start_date", lang), value=False, key="ana_us")
        start_d = st.date_input(t("start_date", lang), key="ana_s") if use_s else None
    with f2:
        use_e = st.checkbox(t("end_date", lang), value=False, key="ana_ue")
        end_d = st.date_input(t("end_date", lang), key="ana_e") if use_e else None
    with f3:
        gran = st.selectbox(t("granularity", lang), options=["daily", "weekly", "monthly", "yearly"])
    with f4:
        m_type = st.selectbox(t("milk_type", lang), options=["ALL", "COW", "BUFFALO", "MIXED"], key="ana_m")

    try:
        data = container.analytics_service.get_dashboard_analytics(
            verified,
            start_date=start_d,
            end_date=end_d,
            granularity=gran,
            milk_type=None if m_type == "ALL" else m_type,
        )
    except DairyMitraError as exc:
        render_safe_error(exc)
        return

    kpis = data["kpis"]
    r1 = st.columns(4)
    r1[0].metric("Active Farmers", f"{kpis['active_farmers']} / {kpis['total_farmers']}")
    r1[1].metric("Milk Collected (L)", kpis["total_milk_collected_liters"])
    r1[2].metric("Avg FAT / SNF", f"{kpis['avg_fat']}% / {kpis['avg_snf']}%")
    r1[3].metric("Milk Sold (L)", kpis["total_milk_sold_liters"])

    r2 = st.columns(4)
    r2[0].metric("Inventory Valuation", kpis["inventory_valuation"])
    r2[1].metric("Low Stock Alerts", kpis["low_stock_count"])
    r2[2].metric("Outstanding Farmer Dues", kpis["outstanding_farmer_dues"])
    r2[3].metric("Net Financial Surplus", kpis["net_surplus"])

    if not data["has_sufficient_data"]:
        st.info(t("insufficient_data_notice", lang))
        return

    if data["period_comparison"].get("has_sufficient_data"):
        comp = data["period_comparison"]
        st.caption(
            f"Period Comparison: Early Avg {comp['early_window_avg_liters']} L -> "
            f"Recent Avg {comp['recent_window_avg_liters']} L ({comp['change_percent']:+.1f}%)"
        )

    tabs = st.tabs(
        [
            "Milk Trends & Quality",
            t("farmer_production", lang),
            t("feed_consumption_trends", lang),
            t("financial_performance", lang),
        ]
    )

    with tabs[0]:
        if data["collection_trends"]:
            fig = px.line(
                data["collection_trends"],
                x="period",
                y="liters",
                markers=True,
                title="Milk Collection Volume Trend (Actual)",
            )
            st.plotly_chart(style_plotly_figure(fig), use_container_width=True)
            fig_q = px.line(
                data["collection_trends"],
                x="period",
                y=["avg_fat", "avg_snf"],
                markers=True,
                title="FAT% and SNF% Quality Trend",
            )
            st.plotly_chart(style_plotly_figure(fig_q), use_container_width=True)
        c_left, c_right = st.columns(2)
        with c_left:
            st.subheader(t("shift_comparison", lang))
            st.dataframe(data["shift_comparison"], use_container_width=True, hide_index=True)
        with c_right:
            st.subheader(t("milk_type_analysis", lang))
            st.dataframe(data["milk_type_analysis"], use_container_width=True, hide_index=True)

        if data["milk_sales_trends"]:
            fig_ms = px.bar(
                data["milk_sales_trends"],
                x="period",
                y="liters",
                title="Milk Sales Volume Trend (Actual)",
            )
            st.plotly_chart(style_plotly_figure(fig_ms), use_container_width=True)

    with tabs[1]:
        st.subheader(t("farmer_production", lang))
        if data["farmer_production"]:
            st.dataframe(data["farmer_production"], use_container_width=True, hide_index=True)
        else:
            st.info(t("no_records", lang))

    with tabs[2]:
        st.subheader(t("feed_consumption_trends", lang))
        if data["feed_trends"]:
            st.dataframe(data["feed_trends"], use_container_width=True, hide_index=True)
        else:
            st.info(t("no_records", lang))
        if data["low_stock_items"]:
            st.warning(t("low_stock_alert", lang))
            st.dataframe(data["low_stock_items"], use_container_width=True, hide_index=True)

    with tabs[3]:
        st.subheader(t("financial_performance", lang))
        if data["financial_trends"]:
            fig_fin = px.bar(
                data["financial_trends"],
                x="period",
                y=["income", "expense"],
                barmode="group",
                title="Income vs Expense Trend",
            )
            st.plotly_chart(style_plotly_figure(fig_fin), use_container_width=True)
            st.dataframe(data["financial_trends"], use_container_width=True, hide_index=True)
        if data["payment_trends"]:
            st.subheader("Farmer Payment Trends")
            st.dataframe(data["payment_trends"], use_container_width=True, hide_index=True)

    if st.button("Generate AI Analytics Summary", key="explain_analytics_btn"):
        summary_res = container.rag_service.summarize_operational_result(
            verified,
            kind="analytics",
            payload=data,
            preferred_language=lang,
        )
        st.info(summary_res["summary"])
