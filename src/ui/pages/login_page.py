"""Authentication login page with DairyMitra AI 2.0 SaaS design."""

from html import escape

import streamlit as st

from src.core.exceptions import DairyMitraError
from src.core.i18n import t
from src.services.system_service import AppContainer
from src.ui.branding import render_brand_logo_html
from src.ui.components import render_demo_banner
from src.ui.layout import render_language_selector, render_safe_error
from src.ui.session_state import AUTH_NOTICE_KEY, set_authenticated_session


def render_login_page(container: AppContainer, lang: str) -> None:
    """Render clean SaaS application login form (unobstructed on mobile viewports)."""
    with st.sidebar:
        st.markdown(
            render_brand_logo_html(
                max_width_px=205,
                subtitle=t("app_subtitle", lang),
                compact=True,
            ),
            unsafe_allow_html=True,
        )
        st.markdown(
            f'<div class="dm-login-caption">{escape(t("login_caption", lang))}</div>',
            unsafe_allow_html=True,
        )

    if container.settings.is_demo_dataset:
        render_demo_banner(lang, container.settings.effective_db_name)

    _, col_center, _ = st.columns([1.0, 2.0, 1.0])
    with col_center:
        st.markdown(
            render_brand_logo_html(max_width_px=220, subtitle=t("app_subtitle", lang), compact=True),
            unsafe_allow_html=True,
        )
        login_header_html = (
            f'<div class="dm-page-header" style="margin-top:0.2rem;margin-bottom:0.65rem;padding:0.7rem 1rem;">'
            f'<h1 class="dm-page-title" style="font-size:1.25rem;">🔐 {escape(t("login_heading", lang))}</h1>'
            f'<p class="dm-page-subtitle" style="font-size:0.84rem;">{escape(t("login_subtitle", lang))}</p>'
            f"</div>"
        )
        st.markdown(login_header_html, unsafe_allow_html=True)
        render_language_selector(in_sidebar=False, key="dm_login_lang_selector")
        notice = st.session_state.pop(AUTH_NOTICE_KEY, None)
        if notice:
            st.warning(notice)

        with st.form("login_form", clear_on_submit=False):
            username = st.text_input(t("username", lang), max_chars=32, placeholder="Enter username (e.g. admin)")
            password = st.text_input(t("password", lang), type="password", max_chars=128, placeholder="Enter password")
            submitted = st.form_submit_button(t("sign_in", lang), use_container_width=True, type="primary")

        if submitted:
            try:
                result = container.auth_service.login(username, password)
                set_authenticated_session(
                    result.raw_token,
                    result.actor.preferred_language,
                )
                st.rerun()
            except DairyMitraError as exc:
                render_safe_error(exc, lang=lang)
            except Exception as exc:
                render_safe_error(exc, lang=lang)

        st.markdown(
            f'<div class="dm-login-session-note">{escape(t("session_refresh_notice", lang))}</div>'
            f'<div class="dm-login-caption">{escape(t("login_caption", lang))}</div>',
            unsafe_allow_html=True,
        )
