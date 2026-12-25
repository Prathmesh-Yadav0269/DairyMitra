"""Phase 4 Explainable Anomaly Detection & Operational Risk Monitoring page."""

from datetime import date

import pandas as pd
import plotly.express as px
import streamlit as st

from src.core.exceptions import DairyMitraError
from src.core.i18n import t
from src.security.permissions import Permission
from src.security.rbac import ActorContext, has_permission, require_authenticated
from src.services.system_service import AppContainer
from src.ui.components import render_empty_state, render_page_header, style_plotly_figure
from src.ui.layout import render_safe_error


def render_anomaly_detection_page(
    container: AppContainer,
    actor: ActorContext | None,
    lang: str,
) -> None:
    verified = require_authenticated(actor)
    if not has_permission(verified, Permission.AI_RECOMMENDATIONS_READ):
        st.error(t("no_permission", lang))
        return

    render_page_header(
        t("nav_anomaly_detection", lang),
        subtitle="Hybrid weekday-conditioned Modified Z-Score, Rolling Z-Score, and Isolation Forest monitoring.",
        badge="Risk Monitoring",
        badge_tone="warning",
        icon="🛡️",
    )
    st.info(
        "Hybrid Statistical (Modified Z-Score + Rolling Z-Score) and Isolation Forest anomaly detection. "
        "Detected anomalies indicate statistical deviations for investigation, not proven causes."
    )

    mode = st.radio(
        "Data Source",
        options=["LIVE_MONGODB", "SYNTHETIC_CSV_DEMO"],
        format_func=lambda m: (
            "Live Operational Data (MongoDB)"
            if m == "LIVE_MONGODB"
            else "Synthetic Demo Benchmark (Isolated CSVs — Never Touches MongoDB)"
        ),
        horizontal=True,
    )

    try:
        if mode == "LIVE_MONGODB":
            res = container.anomaly_service.detect_live_anomalies(verified)
            eval_summary = None
        else:
            st.warning("SYNTHETIC DEMO ONLY – NOT REAL DAIRY BUSINESS PERFORMANCE.")
            eval_summary = container.anomaly_service.evaluate_synthetic_benchmark(verified)
            res = eval_summary["detection_result"]
    except DairyMitraError as exc:
        render_safe_error(exc)
        return

    if res.get("status") == "INSUFFICIENT_DATA":
        st.warning(
            "Insufficient historical operational records in MongoDB (at least 14 days required per metric). "
            "Switch to Synthetic Demo Benchmark above to inspect detector behavior."
        )
        return

    if eval_summary is not None:
        st.subheader("Synthetic Benchmark Validation (5 Labelled Anomalies)")
        b1, b2, b3, b4, b5 = st.columns(5)
        b1.metric("True Positives", eval_summary["true_positives"])
        b2.metric("Unlabelled Alerts", eval_summary["unlabelled_alerts"])
        b3.metric("False Negatives", eval_summary["false_negatives"])
        b4.metric("Precision", f"{eval_summary['precision']:.2f}")
        b5.metric("Recall / F1", f"{eval_summary['recall']:.2f} / {eval_summary['f1_score']:.2f}")
        st.caption(eval_summary["limitation_note"])
        st.dataframe(
            [{"metric": m, **stats} for m, stats in eval_summary.get("per_metric", {}).items()],
            use_container_width=True,
            hide_index=True,
        )
        wd_df = pd.DataFrame(
            [{"weekday": wd, "alerts": cnt} for wd, cnt in eval_summary.get("alerts_by_weekday", {}).items()]
        )
        st.plotly_chart(style_plotly_figure(px.bar(wd_df, x="weekday", y="alerts", title="Alerts by Weekday")), use_container_width=True)

    anomalies = res.get("anomalies", [])
    timelines = res.get("timelines", [])

    # Filters
    f1, f2, f3 = st.columns(3)
    all_metrics = sorted({a["metric"] for a in anomalies}) or ["ALL"]
    sel_metrics = f1.multiselect("Filter by Metric", options=all_metrics, default=all_metrics if all_metrics != ["ALL"] else [])
    all_sevs = ["CRITICAL", "HIGH", "MEDIUM", "LOW"]
    sel_sevs = f2.multiselect("Filter by Severity", options=all_sevs, default=all_sevs)

    if anomalies:
        min_d = date.fromisoformat(min(a["observation_date"] for a in anomalies))
        max_d = date.fromisoformat(max(a["observation_date"] for a in anomalies))
        date_range = f3.date_input("Date Range", value=(min_d, max_d), min_value=min_d, max_value=max_d)
        start_str = date_range[0].isoformat() if isinstance(date_range, (tuple, list)) and len(date_range) >= 1 else min_d.isoformat()
        end_str = date_range[1].isoformat() if isinstance(date_range, (tuple, list)) and len(date_range) >= 2 else max_d.isoformat()
    else:
        start_str, end_str = "0000-01-01", "9999-12-31"

    filtered = [
        a
        for a in anomalies
        if (not sel_metrics or a["metric"] in sel_metrics)
        and a["severity"] in sel_sevs
        and start_str <= a["observation_date"] <= end_str
    ]

    # Summary Metrics
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Anomalies", len(filtered))
    c2.metric("High & Critical", sum(1 for a in filtered if a["severity"] in ("HIGH", "CRITICAL")))
    c3.metric("Metrics Affected", len({a["metric"] for a in filtered}))
    c4.metric("Latest Anomaly Date", filtered[0]["observation_date"] if filtered else "None")

    if filtered:
        df_anom = pd.DataFrame(filtered)
        v1, v2 = st.columns(2)
        with v1:
            fig_tl = px.scatter(
                df_anom,
                x="observation_date",
                y="anomaly_score",
                color="severity",
                symbol="metric",
                hover_data=["observed_value", "expected_value", "detection_method"],
                title="Anomaly Timeline (Score by Date & Severity)",
            )
            st.plotly_chart(style_plotly_figure(fig_tl), use_container_width=True)
        with v2:
            sev_counts = df_anom["severity"].value_counts().reset_index()
            sev_counts.columns = ["severity", "count"]
            fig_sev = px.bar(sev_counts, x="severity", y="count", title="Anomaly Severity Distribution")
            st.plotly_chart(style_plotly_figure(fig_sev), use_container_width=True)

        met_counts = df_anom["metric"].value_counts().reset_index()
        met_counts.columns = ["metric", "count"]
        fig_met = px.bar(met_counts, x="metric", y="count", title="Metric-wise Anomaly Counts")
        st.plotly_chart(style_plotly_figure(fig_met), use_container_width=True)

    if timelines:
        df_t = pd.DataFrame(timelines)
        t_metric = st.selectbox("Inspect Actual vs Historical Baseline", options=sorted(df_t["metric"].unique()))
        df_sub = df_t[df_t["metric"] == t_metric]
        fig_base = px.line(
            df_sub,
            x="date",
            y=["observed", "expected"],
            title=f"{t_metric}: Actual vs Rolling Median Baseline",
        )
        anom_pts = df_sub[df_sub["is_anomaly"]]
        if not anom_pts.empty:
            fig_base.add_scatter(
                x=anom_pts["date"],
                y=anom_pts["observed"],
                mode="markers",
                marker=dict(color="red", size=10, symbol="diamond"),
                name="Anomaly",
            )
        st.plotly_chart(style_plotly_figure(fig_base), use_container_width=True)

    st.subheader("Detected Anomaly Details")
    if not filtered:
        st.info("No anomalies match current filters.")
        return

    st.dataframe(
        [
            {
                "date": a["observation_date"],
                "weekday": a.get("weekday", ""),
                "metric": a["metric"],
                "observed": a["observed_value"],
                "expected": a["expected_value"],
                "deviation": a["deviation"],
                "score": a["anomaly_score"],
                "severity": a["severity"],
                "certainty": a["explanation_certainty"],
                "baseline": a.get("baseline_type", ""),
                "method": a["detection_method"],
                "classification": a.get("alert_classification", "LIVE_ALERT"),
                "source": a["data_source"],
            }
            for a in filtered
        ],
        use_container_width=True,
        hide_index=True,
    )
    for a in filtered:
        with st.expander(f"[{a['severity']}] {a['observation_date']} | {a['metric']} (Score: {a['anomaly_score']})"):
            st.write(f"**Explanation:** {a['explanation']}")
            st.write(f"**Recommended Action:** {a['recommended_action']}")
            st.caption(f"Data Source: `{a['data_source']}` | Explanation Certainty: `{a['explanation_certainty']}`")

    if st.button("Generate AI Anomaly Summary", key="explain_anom_btn"):
        summary_res = container.rag_service.summarize_operational_result(
            verified,
            kind="anomalies",
            payload={
                "total_anomalies": len(filtered),
                "high_and_critical_count": sum(1 for a in filtered if a["severity"] in ("HIGH", "CRITICAL")),
                "metrics_affected": sorted({a["metric"] for a in filtered}),
                "latest_anomaly_date": filtered[0]["observation_date"] if filtered else None,
                "top_alerts": filtered[:5],
            },
            preferred_language=lang,
        )
        st.info(summary_res["summary"])
