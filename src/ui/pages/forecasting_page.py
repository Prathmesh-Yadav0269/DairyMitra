"""Phase 4 ML Forecasting & SHAP Explainability Streamlit page."""

from typing import Any

import plotly.express as px
import streamlit as st

from src.core.exceptions import DairyMitraError
from src.core.i18n import t
from src.security.permissions import Permission
from src.security.rbac import ActorContext, has_permission, require_authenticated
from src.services.forecasting_service import FORECAST_DOMAINS
from src.services.system_service import AppContainer
from src.ui.components import render_empty_state, render_page_header, style_plotly_figure
from src.ui.layout import render_safe_error

_SYN_BENCH_KEY = "dm_syn_forecast_result"


def _render_forecast_details(
    container: AppContainer,
    verified: ActorContext,
    fc: dict[str, Any],
    lang: str,
    *,
    key_prefix: str,
) -> None:
    """Render forecast chart, candidate CV comparison, SHAP explanations, and AI summary."""
    preds = fc.get("predictions", [])
    domain_label = fc.get("target_domain", "")
    model_label = fc.get("model_type") or fc.get("selected_model", "")
    if preds:
        fig = px.line(
            preds,
            x="date",
            y=["predicted_value", "lower_95", "upper_95"],
            markers=True,
            title=f"{domain_label} Forecast ({model_label})",
        )
        st.plotly_chart(style_plotly_figure(fig), use_container_width=True)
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
            use_container_width=True,
            hide_index=True,
        )

    st.subheader(t("model_evaluation", lang))
    if fc.get("confidence_warning"):
        st.warning(f"Confidence ({fc.get('confidence_level', 'LOW')}): {fc['confidence_warning']}")
    if fc.get("interval_warning"):
        st.warning(fc["interval_warning"])
    ev = fc.get("evaluation", {})
    if ev.get("selection_reason"):
        st.info(ev["selection_reason"])
    sel_m = ev.get("selected_metrics", {})
    st.write(
        f"**Selected:** `{ev.get('selected_model')}` | "
        f"**Selection Metric:** `{ev.get('selection_metric', 'cv_rmse_mean')}` (`{sel_m.get('cv_rmse_mean')}`) | "
        f"**Holdout RMSE:** `{sel_m.get('holdout_rmse', sel_m.get('rmse'))}` | "
        f"**Beats Best Baseline:** `{ev.get('beats_baseline')}`"
    )
    all_cands = ev.get("all_candidates", {})
    if all_cands:
        st.dataframe(
            [
                {
                    "candidate": cname,
                    "cv_rmse_mean": cmet.get("cv_rmse_mean"),
                    "cv_fold_rmses": ", ".join(str(x) for x in cmet.get("cv_fold_rmses", [])),
                    "holdout_rmse": cmet.get("holdout_rmse", cmet.get("rmse")),
                    "holdout_mae": cmet.get("mae"),
                    "selected": bool(cmet.get("selected", cname == ev.get("selected_model"))),
                }
                for cname, cmet in all_cands.items()
            ],
            use_container_width=True,
            hide_index=True,
        )
    c1, c2 = st.columns(2)
    with c1:
        st.caption(f"All Candidates Detail ({ev.get('validation_method', 'walk_forward_cv')})")
        st.json(all_cands)
    with c2:
        st.caption("Baseline Comparison")
        st.json(ev.get("baselines", {}))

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
        st.plotly_chart(style_plotly_figure(fig_shap), use_container_width=True)
        st.dataframe(global_shap, use_container_width=True, hide_index=True)

    st.subheader(t("shap_local_heading", lang))
    if preds:
        day_choice = st.selectbox(
            "Forecast Date",
            options=[p["date"] for p in preds],
            key=f"{key_prefix}_day_choice",
        )
        chosen = next(p for p in preds if p["date"] == day_choice)
        expl = chosen.get("explanation", {})
        st.caption(f"Model Base Value: `{expl.get('base_value')}` -> Predicted: `{chosen['predicted_value']}`")
        st.dataframe(expl.get("top_factors", []), use_container_width=True, hide_index=True)

    if st.button("Explain Forecast in Plain Language", key=f"{key_prefix}_explain_btn"):
        summary_res = container.rag_service.summarize_operational_result(
            verified,
            kind="forecast",
            payload=fc,
            preferred_language=lang,
        )
        st.info(summary_res["summary"])


def render_forecasting_page(
    container: AppContainer,
    actor: ActorContext | None,
    lang: str,
) -> None:
    verified = require_authenticated(actor)
    if not has_permission(verified, Permission.FORECASTS_READ):
        st.error(t("no_permission", lang))
        return

    render_page_header(
        t("forecasting_heading", lang),
        subtitle="Time-aware walk-forward ML forecasting with baseline comparison and SHAP explainability.",
        badge="Causal ML + SHAP",
        badge_tone="neutral",
        icon="📈",
    )
    st.info(t("forecast_disclaimer", lang))

    mode = st.radio(
        "Data Source",
        options=["LIVE_MONGODB", "SYNTHETIC_CSV_DEMO"],
        format_func=lambda m: (
            "Live Operational Data (MongoDB)"
            if m == "LIVE_MONGODB"
            else "Synthetic Demo Benchmark (Isolated CSVs — Never Touches MongoDB)"
        ),
        horizontal=True,
        key="fc_data_source_mode",
    )

    if mode == "SYNTHETIC_CSV_DEMO":
        st.warning("SYNTHETIC DEMO ONLY – NOT REAL COOPERATIVE DATA OR REAL-WORLD ACCURACY.")
        if not has_permission(verified, Permission.FORECASTS_RUN):
            st.info("Your role has read-only forecasting permissions and cannot run synthetic benchmarks.")
            return

        syn_domain = st.selectbox(
            "Synthetic Benchmark Domain",
            options=["MILK_COLLECTION_VOLUME", "FEED_DEMAND", "NET_CASHFLOW"],
            key="syn_bench_domain",
        )
        syn_horizon = st.slider(
            t("horizon_days", lang),
            min_value=1,
            max_value=30,
            value=7,
            key="syn_bench_horizon",
        )
        csv_map = {
            "MILK_COLLECTION_VOLUME": "data/synthetic/milk_collections_synthetic.csv",
            "FEED_DEMAND": "data/synthetic/feed_sales_synthetic.csv",
            "NET_CASHFLOW": "data/synthetic/financial_tx_synthetic.csv",
        }
        if st.button("Run Isolated Synthetic Benchmark", key="run_syn_bench", type="primary"):
            try:
                bench = container.forecasting_service.benchmark_synthetic_csv(
                    verified,
                    csv_path=csv_map[syn_domain],
                    target_domain=syn_domain,
                    horizon_days=syn_horizon,
                )
                st.session_state[_SYN_BENCH_KEY] = bench
            except DairyMitraError as exc:
                render_safe_error(exc)

        bench = st.session_state.get(_SYN_BENCH_KEY)
        if bench:
            st.success(
                f"SYNTHETIC DEMO | Domain: `{bench['target_domain']}` | "
                f"Selected: `{bench['selected_model']}` | Days: `{bench['available_days']}`"
            )
            _render_forecast_details(container, verified, bench, lang, key_prefix="syn")
        return

    # LIVE_MONGODB mode
    if has_permission(verified, Permission.FORECASTS_RUN):
        with st.expander(t("run_forecast", lang), expanded=True):
            domain = st.selectbox(t("forecast_domain", lang), options=list(FORECAST_DOMAINS))
            farmer_id = None
            if domain == "FARMER_MILK_SUPPLY":
                farmers = container.farmer_service.search_farmers(verified, limit=200)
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
    _render_forecast_details(container, verified, fc, lang, key_prefix="live")
