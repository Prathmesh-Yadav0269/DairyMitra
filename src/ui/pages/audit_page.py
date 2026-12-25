"""Protected Audit Logs viewer page (ADMIN only)."""

import streamlit as st

from src.core.exceptions import DairyMitraError
from src.core.i18n import t
from src.security.permissions import Permission
from src.security.rbac import ActorContext, has_permission, require_authenticated
from src.services.system_service import AppContainer
from src.ui.components import render_page_header
from src.ui.layout import render_safe_error


def render_audit_page(container: AppContainer, actor: ActorContext | None, lang: str) -> None:
    """Render recent audit trail events for authorized administrators."""
    verified = require_authenticated(actor)
    if not has_permission(verified, Permission.AUDIT_READ):
        st.error(t("no_permission", lang))
        return

    render_page_header("Security & Operational Audit Logs", subtitle="Append-only centralized audit trail with automatic credential redaction.", icon="📜")

    outcome_filter = st.selectbox("Outcome Filter", options=["ALL", "SUCCESS", "FAILURE", "DENIED"])
    selected_outcome = None if outcome_filter == "ALL" else outcome_filter

    try:
        events = container.audit_service.list_events(
            verified,
            outcome=selected_outcome,
            limit=100,
        )
    except DairyMitraError as exc:
        render_safe_error(exc)
        return

    if not events:
        st.info("No audit events recorded yet.")
        return

    rows = [
        {
            "timestamp": str(ev.get("timestamp", "")),
            "actor": ev.get("actor_username"),
            "role": ev.get("actor_role"),
            "module": ev.get("module"),
            "action": ev.get("action"),
            "outcome": ev.get("outcome"),
            "resource_id": ev.get("resource_id") or "",
        }
        for ev in events
    ]
    st.dataframe(rows, use_container_width=True, hide_index=True)
