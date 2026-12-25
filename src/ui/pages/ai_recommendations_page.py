"""Phase 4 Grounded AI Decision Support Streamlit page."""

import streamlit as st

from src.core.exceptions import DairyMitraError
from src.core.i18n import t
from src.security.permissions import Permission
from src.security.rbac import ActorContext, has_permission, require_authenticated
from src.services.system_service import AppContainer
from src.ui.components import render_page_header
from src.ui.layout import render_safe_error


def render_ai_recommendations_page(
    container: AppContainer,
    actor: ActorContext | None,
    lang: str,
) -> None:
    verified = require_authenticated(actor)
    if not has_permission(verified, Permission.AI_RECOMMENDATIONS_READ):
        st.error(t("no_permission", lang))
        return

    render_page_header(t("ai_heading", lang), subtitle="Evidence-backed operational alerts requiring human approval.", badge="Advisory Only", badge_tone="warning", icon="💡")
    st.info(t("ai_advisory_notice", lang))

    try:
        res = container.ai_decision_service.get_recommendations(verified)
    except DairyMitraError as exc:
        render_safe_error(exc)
        return

    recs = res.get("recommendations", [])
    if not recs:
        st.info("No anomaly or replenishment alerts triggered from current cooperative records.")
        return

    for rec in recs:
        with st.container(border=True):
            st.markdown(f"**[{rec['priority']}] [{rec['kind']}] {rec['title']}**")
            st.write(f"**Why:** {rec['why']}")
            st.write(f"**Suggested Action (Requires Human Approval):** {rec['suggested_action']}")
            st.json(rec["fact_evidence"])
