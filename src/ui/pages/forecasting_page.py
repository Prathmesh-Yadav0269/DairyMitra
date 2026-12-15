"""Phase 4 ML Forecasting & SHAP Explainability Streamlit page."""

import plotly.express as px
import streamlit as st

from src.core.exceptions import DairyMitraError
from src.core.i18n import t
from src.security.permissions import Permission
from src.security.rbac import ActorContext, has_permission, require_authenticated
from src.services.forecasting_service import FORECAST_DOMAINS
from src.services.system_service import AppContainer
from src.ui.layout import render_safe_error


def render_forecasting_page(
    container: AppContainer,
    actor: ActorContext | None,
    lang: str,
) -> None:
    verified = require_authenticated(actor)
    if not has_permission(verified, Permission.FORECASTS_READ):
        st.error(t("no_permission", lang))
        return

    st.header(t("forecasting_heading", lang))
    st.info(t("forecast_disclaimer", lang))

    if has_permission(verified, Permission.FORECASTS_RUN):
        with st.expander(t("run_forecast", lang), expanded=True):
            domain = st.selectbox(t("forecast_domain", lang), options=list(FORECAST_DOMAINS))
            farmer_id = None
            if domain == "FARMER_MILK_SUPPLY":
                try:
                    farmers = container.farmer_service.search_farmers(verified, limit=200)
                except DairyMitraError as exc:
                    render_safe_error(exc)
                    farmers = []
                if farmers:
                    farmer_id = st.selectbox(
                        t("select_farmer", lang),
                        options=[f["id"] for f in farmers],
                        format_func=lambda fid: next(
                            f"{x['farmer_code']} - {x['full_name']}" for x in farmers if x["id"] == fid
                        ),
                    )
                else:
                    st.warning("No registered farmers found.")
            horizon = st.slider(t("horizon_days", lang), min_value=1, max_value=30, value=7)
            reg_model = has_permission(verified, Permission.MODELS_MANAGE) and st.checkbox(
                "Register winning model version in Model Registry",
                value=True,
            )
            if st.button(t("run_forecast", lang)):
                try:
                    res = container.forecasting_service.train_and_forecast(
                        verified,
                        target_domain=domain,
                        horizon_days=horizon,
                        farmer_id=farmer_id,
                        register_model=reg_model,
                    )
                    if res["status"] == "INSUFFICIENT_DATA":
                        st.warning(res["message"])
                    else:
                        st.success(
                            f"{res['forecast_ref']} | Model: {res['model_type']} "
                            f"(v{res.get('model_version') or '-'})"
                        )
                        st.rerun()
                except DairyMitraError as exc:
                    render_safe_error(exc)

    try:
        forecasts = container.forecasting_service.list_forecasts(verified, limit=20)
    except DairyMitraError as exc:
        render_safe_error(exc)
        return

    if not forecasts:
        st.info(t("no_records", lang))
        return

    sel_id = st.selectbox(
        "Select Forecast Run",
        options=[f["id"] for f in forecasts],
        format_func=lambda fid: next(
            f"{x['forecast_ref']} | {x['target_domain']} | {x['model_type']}"
            for x in forecasts
            if x["id"] == fid
        ),
    )
    fc = next(x for x in forecasts if x["id"] == sel_id)

    preds = fc.get("predictions", [])
    if preds:
        fig = px.line(
            preds,
            x="date",
            y=["predicted_value", "lower_95", "upper_95"],
            markers=True,
            title=f"{fc['target_domain']} Forecast ({fc['model_type']})",
        )
        st.plotly_chart(fig, width="stretch")
        st.dataframe(
            [
                {
                    "date": p["date"],
                    "predicted_value": p["predicted_value"],
                    "lower_95": p["lower_95"],
                    "upper_95": p["upper_95"],
                }
                for p in preds
            ],
            width="stretch",
            hide_index=True,
        )

    st.subheader(t("model_evaluation", lang))
    ev = fc.get("evaluation", {})
    c1, c2 = st.columns(2)
    with c1:
        st.caption("ML Candidate Metrics (Chronological Holdout)")
        st.json(ev.get("all_candidates", {}))
    with c2:
        st.caption("Baseline Comparison")
        st.json(ev.get("baselines", {}))
        st.write(f"**Beats Best Baseline:** `{ev.get('beats_baseline')}`")

    st.subheader(t("shap_global_heading", lang))
    st.warning(t("shap_limitation_note", lang))
    global_shap = fc.get("shap_global_importance", [])
    if global_shap:
        fig_shap = px.bar(
            global_shap[:8],
            x="importance_percent",
            y="label",
            orientation="h",
            title="SHAP Global Feature Attribution (%)",
        )
        st.plotly_chart(fig_shap, width="stretch")
        st.dataframe(global_shap, width="stretch", hide_index=True)

    st.subheader(t("shap_local_heading", lang))
    if preds:
        day_choice = st.selectbox("Forecast Date", options=[p["date"] for p in preds])
        chosen = next(p for p in preds if p["date"] == day_choice)
        expl = chosen.get("explanation", {})
        st.caption(f"Model Base Value: `{expl.get('base_value')}` -> Predicted: `{chosen['predicted_value']}`")
        st.dataframe(expl.get("top_factors", []), width="stretch", hide_index=True)
