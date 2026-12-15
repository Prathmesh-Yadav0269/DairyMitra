"""Shared Streamlit layout, navigation shell, and safe error display."""

import streamlit as st

from src.core.exceptions import DairyMitraError
from src.core.i18n import SUPPORTED_LANGUAGES, t
from src.core.logging_config import get_logger
from src.security.permissions import Permission
from src.security.rbac import ActorContext, has_permission
from src.services.system_service import AppContainer
from src.ui.session_state import (
    LANGUAGE_KEY,
    PAGE_KEY,
    SESSION_TOKEN_KEY,
    clear_authenticated_session,
)

_logger = get_logger("ui.layout")


def configure_streamlit_page(app_name: str) -> None:
    """Apply basic Streamlit page configuration."""
    st.set_page_config(
        page_title=app_name,
        layout="wide",
        initial_sidebar_state="expanded",
    )


def render_safe_error(exc: Exception) -> None:
    """Display safe user-facing error without leaking internal details."""
    if isinstance(exc, DairyMitraError):
        st.error(exc.user_message)
        return
    _logger.error("Unhandled UI exception: %s", type(exc).__name__)
    st.error("An unexpected error occurred. Please try again or contact an administrator.")


def render_language_selector() -> str:
    """Render language selector in sidebar and return active language code."""
    codes = list(SUPPORTED_LANGUAGES.keys())
    current = st.session_state.get(LANGUAGE_KEY, "en")
    idx = codes.index(current) if current in codes else 0
    selected = st.sidebar.selectbox(
        t("language_label", current),
        options=codes,
        index=idx,
        format_func=lambda code: SUPPORTED_LANGUAGES.get(code, code),
    )
    if selected != current:
        st.session_state[LANGUAGE_KEY] = selected
        st.rerun()
    st.session_state[LANGUAGE_KEY] = selected
    return selected


def render_authenticated_sidebar(
    container: AppContainer,
    actor: ActorContext,
    lang: str,
) -> str:
    """Render navigation, identity summary, and logout action for authenticated users."""
    with st.sidebar:
        st.title(t("app_title", lang))
        st.caption(t("app_subtitle", lang))
        st.divider()
        st.markdown(f"**{actor.full_name}** (`{actor.username}`)")
        st.caption(f"{t('role_label', lang)}: `{actor.role.value}`")

        nav_options: list[tuple[str, str]] = [("home", t("nav_home", lang))]
        if has_permission(actor, Permission.FARMERS_READ):
            nav_options.append(("farmers", t("nav_farmers", lang)))
        if has_permission(actor, Permission.MILK_COLLECTION_READ):
            nav_options.append(("milk_collections", t("nav_milk_collections", lang)))
        if has_permission(actor, Permission.MILK_SALES_READ):
            nav_options.append(("milk_sales", t("nav_milk_sales", lang)))
        if has_permission(actor, Permission.REPORTS_READ):
            nav_options.append(("reports", t("nav_reports", lang)))
        if has_permission(actor, Permission.INVENTORY_READ):
            nav_options.append(("inventory", t("nav_inventory", lang)))
        if has_permission(actor, Permission.FEED_PURCHASES_READ):
            nav_options.append(("feed_purchases", t("nav_feed_purchases", lang)))
        if has_permission(actor, Permission.FEED_SALES_READ):
            nav_options.append(("feed_sales", t("nav_feed_sales", lang)))
        if has_permission(actor, Permission.FARMER_PAYMENTS_READ):
            nav_options.append(("farmer_payments", t("nav_farmer_payments", lang)))
        if has_permission(actor, Permission.FINANCE_READ):
            nav_options.append(("finance", t("nav_finance", lang)))
        if has_permission(actor, Permission.REPORTS_READ) and has_permission(actor, Permission.FINANCE_READ):
            nav_options.append(("financial_reports", t("nav_financial_reports", lang)))
        if has_permission(actor, Permission.ANALYTICS_READ):
            nav_options.append(("analytics", t("nav_analytics", lang)))
        if has_permission(actor, Permission.FORECASTS_READ):
            nav_options.append(("forecasting", t("nav_forecasting", lang)))
        if has_permission(actor, Permission.MODELS_READ):
            nav_options.append(("models", t("nav_models", lang)))
        if has_permission(actor, Permission.SIMULATIONS_RUN):
            nav_options.append(("simulations", t("nav_simulations", lang)))
        if has_permission(actor, Permission.AI_RECOMMENDATIONS_READ):
            nav_options.append(("ai_recommendations", t("nav_ai_recommendations", lang)))
        if has_permission(actor, Permission.USERS_READ):
            nav_options.append(("users", t("nav_users", lang)))
        if has_permission(actor, Permission.AUDIT_READ):
            nav_options.append(("audit", t("nav_audit", lang)))

        keys = [item[0] for item in nav_options]
        labels = dict(nav_options)
        current_page = st.session_state.get(PAGE_KEY, "home")
        if current_page not in keys:
            current_page = "home"

        selected_page = st.radio(
            "Navigation",
            options=keys,
            index=keys.index(current_page),
            format_func=lambda k: labels.get(k, k),
            label_visibility="collapsed",
        )
        st.session_state[PAGE_KEY] = selected_page

        st.divider()
        render_language_selector()

        if st.button(t("sign_out", lang), width="stretch"):
            raw_token = st.session_state.get(SESSION_TOKEN_KEY)
            container.auth_service.logout(raw_token)
            clear_authenticated_session()
            st.rerun()

    return selected_page
