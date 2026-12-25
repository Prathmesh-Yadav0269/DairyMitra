"""Phase 4 What-If Operational & Financial Simulations Streamlit page."""

import streamlit as st

from src.core.exceptions import DairyMitraError
from src.core.i18n import t
from src.security.permissions import Permission
from src.security.rbac import ActorContext, has_permission, require_authenticated
from src.services.system_service import AppContainer
from src.ui.components import render_page_header
from src.ui.layout import render_safe_error


def render_simulations_page(
    container: AppContainer,
    actor: ActorContext | None,
    lang: str,
) -> None:
    verified = require_authenticated(actor)
    if not has_permission(verified, Permission.SIMULATIONS_RUN):
        st.error(t("no_permission", lang))
        return

    render_page_header(t("simulations_heading", lang), subtitle="Non-persistent what-if scenarios grounded in baseline data.", badge="Read-Only", badge_tone="neutral", icon="🧪")
    st.warning(t("simulation_disclaimer", lang))

    tabs = st.tabs(["Milk Volume & Rate", "Feed Demand & Valuation", "Financial Budget"])

    with tabs[0]:
        with st.form("sim_milk_form"):
            v_chg = st.slider("Milk Volume Change (%)", -50, 100, 10)
            cr_chg = st.slider("Farmer Collection Rate Change (%)", -50, 100, 5)
            sr_chg = st.slider("Milk Sale Rate Change (%)", -50, 100, 5)
            sub_m = st.form_submit_button(t("run_simulation", lang))
        if sub_m:
            try:
                res = container.simulation_service.simulate_milk_economics(
                    verified,
                    volume_change_percent=v_chg,
                    collection_rate_change_percent=cr_chg,
                    sale_rate_change_percent=sr_chg,
                )
                c1, c2 = st.columns(2)
                c1.subheader(t("baseline_actual", lang))
                c1.json(res["baseline"])
                c2.subheader(t("simulated_outcome", lang))
                c2.json(res["simulated"])
                st.caption(res["calculation_method"])
            except DairyMitraError as exc:
                render_safe_error(exc)

    with tabs[1]:
        with st.form("sim_feed_form"):
            d_chg = st.slider("Feed Demand Change (%)", -50, 200, 20)
            p_chg = st.slider("Purchase Price Change (%)", -50, 200, 10)
            days = st.number_input("Planning Horizon (Days)", min_value=1, max_value=365, value=30)
            sub_f = st.form_submit_button(t("run_simulation", lang))
        if sub_f:
            try:
                res = container.simulation_service.simulate_feed_inventory_impact(
                    verified,
                    demand_change_percent=d_chg,
                    purchase_price_change_percent=p_chg,
                    planning_days=int(days),
                )
                m1, m2 = st.columns(2)
                m1.metric("Baseline Valuation", res["baseline_valuation"])
                m2.metric("Simulated Valuation", res["simulated_valuation"])
                st.dataframe(res["item_projections"], use_container_width=True, hide_index=True)
            except DairyMitraError as exc:
                render_safe_error(exc)

    with tabs[2]:
        with st.form("sim_fin_form"):
            inc_chg = st.slider("Income Change (%)", -50, 200, 10)
            exp_chg = st.slider("Operating Expense Change (%)", -50, 200, 15)
            sub_fin = st.form_submit_button(t("run_simulation", lang))
        if sub_fin:
            try:
                res = container.simulation_service.simulate_financial_budget(
                    verified,
                    income_change_percent=inc_chg,
                    expense_change_percent=exp_chg,
                )
                c1, c2 = st.columns(2)
                c1.subheader(t("baseline_actual", lang))
                c1.json(res["baseline"])
                c2.subheader(t("simulated_outcome", lang))
                c2.json(res["simulated"])
            except DairyMitraError as exc:
                render_safe_error(exc)
