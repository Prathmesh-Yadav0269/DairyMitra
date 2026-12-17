"""Authentication login page."""

import streamlit as st

from src.core.exceptions import DairyMitraError
from src.core.i18n import t
from src.services.system_service import AppContainer
from src.ui.layout import render_language_selector, render_safe_error
from src.ui.session_state import AUTH_NOTICE_KEY, set_authenticated_session


def render_login_page(container: AppContainer, lang: str) -> None:
    """Render application login form."""
    with st.sidebar:
        st.title(t("app_title", lang))
        st.caption(t("app_subtitle", lang))
        render_language_selector()

    col_left, col_center, col_right = st.columns([1, 2, 1])
    with col_center:
        st.header(t("login_heading", lang))
        notice = st.session_state.pop(AUTH_NOTICE_KEY, None)
        if notice:
            st.warning(notice)

        with st.form("login_form", clear_on_submit=False):
            username = st.text_input(t("username", lang), max_chars=32)
            password = st.text_input(t("password", lang), type="password", max_chars=128)
            submitted = st.form_submit_button(t("sign_in", lang), use_container_width=True)

        if submitted:
            try:
                result = container.auth_service.login(username, password)
                set_authenticated_session(
                    result.raw_token,
                    result.actor.preferred_language,
                )
                st.rerun()
            except DairyMitraError as exc:
                render_safe_error(exc)
            except Exception as exc:
                render_safe_error(exc)
