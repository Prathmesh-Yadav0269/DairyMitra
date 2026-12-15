"""Authenticated landing page showing user context and system health."""

import streamlit as st

from src.core.exceptions import DairyMitraError
from src.core.i18n import t
from src.security.rbac import ActorContext, require_authenticated
from src.services.system_service import AppContainer
from src.ui.layout import render_safe_error


def render_home_page(container: AppContainer, actor: ActorContext | None, lang: str) -> None:
    """Render authenticated home shell and system health status."""
    verified = require_authenticated(actor)
    st.header(t("welcome_user", lang, name=verified.full_name))
    st.info(t("phase1_notice", lang))

    col1, col2 = st.columns(2)
    with col1:
        st.subheader(t("account_context", lang))
        st.write(f"**{t('username', lang)}:** `{verified.username}`")
        st.write(f"**{t('role_label', lang)}:** `{verified.role.value}`")
        st.write(f"**Status:** `{t('active', lang) if verified.is_active else t('inactive', lang)}`")

    with col2:
        st.subheader(t("system_health", lang))
        try:
            health = container.system_service.get_health_status(verified)
            db_name = health["database"]["database"]
            st.success(t("db_healthy", lang, db=db_name))
            st.json(health["config"])
        except DairyMitraError as exc:
            st.error(t("db_unhealthy", lang))
            render_safe_error(exc)
