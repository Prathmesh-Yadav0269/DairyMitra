"""Authenticated landing dashboard showing real cooperative KPIs and system health."""

from datetime import date, datetime
from html import escape

import streamlit as st

from src.core.exceptions import DairyMitraError
from src.core.i18n import t
from src.security.permissions import Permission
from src.security.rbac import ActorContext, has_permission, require_authenticated
from src.services.system_service import AppContainer
from src.ui.components import (
    format_inr,
    render_empty_state,
    render_kpi_row,
    render_page_header,
    render_status_cards,
)
from src.ui.layout import render_safe_error


_ACTION_LABELS: dict[str, str] = {
    "login": "User Login",
    "logout": "User Logout",
    "bootstrap_admin": "Admin Bootstrap",
    "create_user": "User Created",
    "update_user": "User Updated",
    "assign_role": "Role Assigned",
    "activate_user": "User Activated",
    "deactivate_user": "User Deactivated",
    "reload_faq_knowledge_base": "FAQ Knowledge Reloaded",
    "rag_ask_question": "Knowledge Assistant Query",
    "detect_anomalies": "Anomaly Detection Run",
    "insert": "Record Created",
}


def _format_audit_action(action: object) -> str:
    raw = str(action or "").strip()
    if not raw:
        return "—"
    mapped = _ACTION_LABELS.get(raw.lower())
    if mapped:
        return mapped
    return raw.replace("_", " ").strip().title()


def _format_audit_timestamp(ts: object) -> tuple[str, str, float]:
    if isinstance(ts, datetime):
        return ts.strftime("%Y-%m-%d"), ts.strftime("%H:%M:%S"), ts.timestamp()
    if isinstance(ts, str) and ts.strip():
        cleaned = ts.strip()
        try:
            dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
            return dt.strftime("%Y-%m-%d"), dt.strftime("%H:%M:%S"), dt.timestamp()
        except ValueError:
            parts = cleaned.replace("T", " ").split(" ")
            return parts[0][:10], (parts[1][:8] if len(parts) > 1 else "—"), 0.0
    return "—", "—", 0.0


def _outcome_badge_tone(outcome: object) -> tuple[str, str]:
    raw = str(outcome or "").strip().upper()
    if raw == "SUCCESS":
        return "Success", "success"
    if raw in {"FAILURE", "FAILED", "DENIED", "ERROR"}:
        return raw.title(), "danger"
    if raw in {"WARNING", "PARTIAL"}:
        return raw.title(), "warning"
    return (raw.title() if raw else "Recorded"), "neutral"


def render_home_page(container: AppContainer, actor: ActorContext | None, lang: str) -> None:
    """Render authenticated SaaS landing dashboard grounded in real MongoDB data."""
    verified = require_authenticated(actor)
    render_page_header(
        t("welcome_user", lang, name=verified.full_name),
        subtitle=t("home_subtitle", lang),
        badge=t("role_badge", lang, role=verified.role.value),
        badge_tone="success" if verified.is_active else "danger",
        icon="🏠",
    )

    today_str = date.today().isoformat()

    # Gather real permission-scoped metrics (never invent stats)
    total_farmers = "—"
    today_milk = "—"
    milk_sales_val = "—"
    low_stock_count = "—"
    pending_payables = "—"
    net_cashflow = "—"

    if has_permission(verified, Permission.FARMERS_READ):
        try:
            total_farmers = str(container.farmer_service.count_farmers(verified, is_active=True))
        except DairyMitraError:
            pass

    if has_permission(verified, Permission.MILK_COLLECTION_READ):
        try:
            csum = container.milk_collection_service.get_summary(
                verified, start_date=today_str, end_date=today_str
            )
            today_milk = f"{float(csum.get('total_liters', 0.0)):.1f} L"
        except DairyMitraError:
            pass

    if has_permission(verified, Permission.MILK_SALES_READ):
        try:
            msum = container.milk_sale_service.get_summary(verified)
            milk_sales_val = format_inr(msum.get("total_amount", 0.0))
        except DairyMitraError:
            pass

    if has_permission(verified, Permission.INVENTORY_READ):
        try:
            isum = container.inventory_service.get_inventory_summary(verified, is_active=True)
            active_cnt = int(isum.get("active_items", 0))
            low_cnt = int(isum.get("low_stock_count", 0))
            low_stock_count = (
                t("kpi_low_ratio", lang, low=low_cnt, active=active_cnt)
                if active_cnt
                else t("kpi_zero_items", lang)
            )
        except DairyMitraError:
            pass

    if has_permission(verified, Permission.FARMER_PAYMENTS_READ):
        try:
            dues = container.farmer_payment_service.list_outstanding_balances(verified, only_with_dues=True)
            total_due = sum(max(0.0, float(d.get("net_payable_balance", 0.0))) for d in dues)
            pending_payables = format_inr(total_due)
        except DairyMitraError:
            pass

    if has_permission(verified, Permission.FINANCE_READ):
        try:
            bal = container.finance_service.get_financial_summary(verified)
            net_cashflow = format_inr(bal.get("net_balance", 0.0))
        except DairyMitraError:
            pass

    render_kpi_row(
        [
            {"label": t("kpi_active_farmers", lang), "value": total_farmers, "note": t("kpi_active_farmers_note", lang)},
            {"label": t("kpi_today_milk", lang), "value": today_milk, "note": today_str},
            {"label": t("kpi_milk_sales", lang), "value": milk_sales_val, "note": t("kpi_milk_sales_note", lang)},
            {"label": t("kpi_feed_inventory", lang), "value": low_stock_count, "note": t("kpi_feed_inventory_note", lang)},
            {"label": t("kpi_pending_payables", lang), "value": pending_payables, "note": t("kpi_pending_payables_note", lang)},
            {"label": t("kpi_net_cashflow", lang), "value": net_cashflow, "note": t("kpi_net_cashflow_note", lang)},
        ]
    )

    st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)
    col_l, col_r = st.columns(2)

    with col_l:
        st.subheader(f"📈 {t('home_fc_anom_heading', lang)}")
        if has_permission(verified, Permission.FORECASTS_READ):
            try:
                fcs = container.forecasting_service.list_forecasts(verified, limit=3)
                if fcs:
                    st.dataframe(
                        [
                            {
                                t("tbl_ref", lang): f["forecast_ref"],
                                t("tbl_domain", lang): f["target_domain"],
                                t("tbl_model", lang): f["model_type"],
                            }
                            for f in fcs
                        ],
                        use_container_width=True,
                        hide_index=True,
                    )
                else:
                    render_empty_state(
                        t("home_no_fc_title", lang),
                        t("home_no_fc_desc", lang),
                        icon="📈",
                    )
            except DairyMitraError as exc:
                render_safe_error(exc)

        if has_permission(verified, Permission.AI_RECOMMENDATIONS_READ):
            try:
                anom = container.anomaly_service.detect_live_anomalies(verified, log_audit=False)
                if anom.get("status") == "INSUFFICIENT_DATA":
                    st.info(t("home_anom_insufficient", lang))
                elif anom.get("anomalies"):
                    st.warning(
                        t(
                            "home_anom_detected",
                            lang,
                            total=anom["total_anomalies"],
                            high=anom["high_and_critical_count"],
                        )
                    )
                else:
                    st.success(t("home_anom_none", lang))
            except DairyMitraError:
                pass

    with col_r:
        st.subheader(f"🗄️ {t('home_health_heading', lang)}")
        db_connected = False
        db_exc: DairyMitraError | None = None
        cfg: dict[str, object] = {}
        try:
            health = container.system_service.get_health_status(verified)
            db_info = health.get("database") if isinstance(health.get("database"), dict) else {}
            db_connected = str(db_info.get("status", "")).strip().lower() == "healthy"
            cfg = dict(health.get("config", {}))
            db_name = str(db_info.get("database") or cfg.get("mongodb_db_name", "dairymitra_db"))
        except DairyMitraError as exc:
            db_exc = exc
            cfg = dict(container.settings.safe_summary())
            db_name = str(cfg.get("mongodb_db_name", "dairymitra_db"))

        raw_env = str(cfg.get("app_env", "development")).strip().lower()
        if raw_env in {"prod", "production"}:
            env_label = t("env_production", lang)
        elif raw_env in {"dev", "development"}:
            env_label = t("env_development", lang)
        elif raw_env in {"test", "testing"}:
            env_label = t("env_test", lang)
        else:
            env_label = raw_env.title() if raw_env else t("env_unknown", lang)

        gemini_configured = bool(cfg.get("gemini_configured", False))
        raw_model = str(cfg.get("gemini_model", "")).strip()
        gemini_model = (
            raw_model
            if raw_model and raw_model.lower() not in {"not set", "not configured"}
            else t("status_not_configured", lang)
        )
        gemini_chain_count = int(cfg.get("gemini_fallback_count", 0))
        is_demo_db = bool(cfg.get("demo_mode", False))

        faq_ready = False
        faq_chunks = 0
        try:
            faq_info = container.rag_service.get_health_summary(verified)
            faq_chunks = int(faq_info.get("total_chunks", 0))
            faq_ready = bool(faq_info.get("ready")) and faq_chunks > 0
        except DairyMitraError:
            faq_ready = False

        render_status_cards(
            [
                {
                    "title": t("status_mongo_title", lang),
                    "status": t("status_connected", lang) if db_connected else t("status_disconnected", lang),
                    "tone": "success" if db_connected else "danger",
                    "details": [
                        t("status_db_label", lang, db=db_name),
                        t("status_ping_ok", lang) if db_connected else t("status_ping_fail", lang),
                    ],
                },
                {
                    "title": t("status_app_title", lang),
                    "status": t("status_running", lang) if cfg else t("status_error", lang),
                    "tone": "success" if cfg else "danger",
                    "details": [
                        t("status_app_label", lang, name=cfg.get("app_name", "DairyMitra")),
                        t("status_env_label", lang, env=env_label),
                    ],
                },
                {
                    "title": t("status_gemini_title", lang),
                    "status": t("status_configured", lang) if gemini_configured else t("status_not_configured", lang),
                    "tone": "success" if gemini_configured else "warning",
                    "details": [
                        t("status_model_label", lang, model=gemini_model),
                        t("status_chain_label", lang, count=gemini_chain_count)
                        if gemini_chain_count > 1
                        else (t("status_gemini_active", lang) if gemini_configured else t("status_gemini_offline", lang)),
                    ],
                },
                {
                    "title": t("status_faq_title", lang),
                    "status": t("status_available", lang) if faq_ready else t("status_unavailable", lang),
                    "tone": "success" if faq_ready else "danger",
                    "details": [
                        t("status_faq_chunks", lang, count=faq_chunks) if faq_ready else t("status_faq_unavail", lang),
                        t("status_faq_indep", lang),
                    ],
                },
            ],
            columns=2,
        )
        if db_exc is not None:
            render_safe_error(db_exc)

        with st.expander(t("tech_config_heading", lang), expanded=False):
            tc1, tc2 = st.columns(2)
            with tc1:
                st.markdown(f"**Application Environment:** `{env_label}`")
                st.markdown(f"**Application Name:** `{cfg.get('app_name', 'DairyMitra')}`")
                st.markdown(f"**Default Language:** `{str(cfg.get('default_language', 'en')).upper()}`")
                st.markdown(f"**MongoDB URI (masked):** `{cfg.get('mongodb_uri_masked', '—')}`")
                st.markdown(f"**Database Name:** `{db_name}`")
                st.markdown(f"**Dataset Mode:** `{'DEMO' if is_demo_db else 'LIVE'}`")
                st.markdown(f"**Session Timeout:** `{cfg.get('session_ttl_minutes', '—')} minutes`")
            with tc2:
                st.markdown(f"**Minimum Password Length:** `{cfg.get('password_min_length', '—')} characters`")
                st.markdown(f"**Log Level:** `{cfg.get('log_level', 'INFO')}`")
                st.markdown(f"**Gemini Configuration:** `{'Configured' if gemini_configured else 'Not Configured'}`")
                st.markdown(f"**Gemini Model:** `{gemini_model}`")
                st.markdown(f"**Gemini Fallback Chain Length:** `{gemini_chain_count}`")
                st.markdown(f"**RAG Knowledge Directory:** `{cfg.get('rag_knowledge_dir', '—')}`")

        if has_permission(verified, Permission.AUDIT_READ):
            st.subheader(f"📜 {t('recent_activity_heading', lang)}")
            try:
                logs = container.audit_service.list_events(verified, limit=8)
                if logs:
                    ordered_logs = sorted(
                        logs,
                        key=lambda lg: _format_audit_timestamp(lg.get("timestamp"))[2],
                        reverse=True,
                    )[:8]
                    rows_html: list[str] = []
                    for lg in ordered_logs:
                        date_str, time_str, _ = _format_audit_timestamp(lg.get("timestamp"))
                        user_str = escape(str(lg.get("actor_username") or lg.get("user") or "system"))
                        module_str = escape(str(lg.get("module") or lg.get("collection") or "system").replace("_", " ").title())
                        action_str = escape(_format_audit_action(lg.get("action")))
                        outcome_label, outcome_tone = _outcome_badge_tone(lg.get("outcome"))
                        rows_html.append(
                            "<tr>"
                            f"<td style='padding:0.45rem 0.6rem;border-bottom:1px solid #EEF2EE;white-space:nowrap;'>{escape(date_str)}</td>"
                            f"<td style='padding:0.45rem 0.6rem;border-bottom:1px solid #EEF2EE;white-space:nowrap;color:#52606D;'>{escape(time_str)}</td>"
                            f"<td style='padding:0.45rem 0.6rem;border-bottom:1px solid #EEF2EE;font-weight:600;color:#1F2933;'>{user_str}</td>"
                            f"<td style='padding:0.45rem 0.6rem;border-bottom:1px solid #EEF2EE;color:#52606D;'>{module_str}</td>"
                            f"<td style='padding:0.45rem 0.6rem;border-bottom:1px solid #EEF2EE;color:#1F2933;'>{action_str}</td>"
                            f"<td style='padding:0.45rem 0.6rem;border-bottom:1px solid #EEF2EE;text-align:right;'>"
                            f"<span class='dm-badge dm-badge-{outcome_tone}'>{escape(outcome_label)}</span></td>"
                            "</tr>"
                        )
                    table_html = (
                        "<div class='dm-card' style='padding:0.5rem 0.85rem;overflow-x:auto;'>"
                        "<table style='width:100%;border-collapse:collapse;font-size:0.86rem;'>"
                        "<thead><tr style='text-align:left;color:#52606D;font-size:0.75rem;text-transform:uppercase;letter-spacing:0.04em;'>"
                        f"<th style='padding:0.45rem 0.6rem;border-bottom:1px solid #E2E8E2;'>{escape(t('tbl_date', lang))}</th>"
                        f"<th style='padding:0.45rem 0.6rem;border-bottom:1px solid #E2E8E2;'>{escape(t('tbl_time', lang))}</th>"
                        f"<th style='padding:0.45rem 0.6rem;border-bottom:1px solid #E2E8E2;'>{escape(t('tbl_user', lang))}</th>"
                        f"<th style='padding:0.45rem 0.6rem;border-bottom:1px solid #E2E8E2;'>{escape(t('tbl_module', lang))}</th>"
                        f"<th style='padding:0.45rem 0.6rem;border-bottom:1px solid #E2E8E2;'>{escape(t('tbl_action', lang))}</th>"
                        f"<th style='padding:0.45rem 0.6rem;border-bottom:1px solid #E2E8E2;text-align:right;'>{escape(t('tbl_outcome', lang))}</th>"
                        "</tr></thead>"
                        f"<tbody>{''.join(rows_html)}</tbody>"
                        "</table></div>"
                    )
                    st.markdown(table_html, unsafe_allow_html=True)
                else:
                    render_empty_state(t("no_audit_title", lang), t("no_audit_desc", lang), icon="📜")
            except DairyMitraError:
                pass
