"""Shared Streamlit layout, grouped SaaS navigation shell, and safe error display."""

from html import escape
import json

import streamlit as st
import streamlit.components.v1 as components

from src.core.exceptions import DairyMitraError
from src.core.i18n import SUPPORTED_LANGUAGES, t
from src.core.logging_config import get_logger
from src.security.permissions import Permission
from src.security.rbac import ActorContext, has_permission
from src.services.system_service import AppContainer
from src.ui.branding import get_page_icon, render_brand_logo_html
from src.ui.components import render_demo_banner
from src.ui.session_state import (
    LANGUAGE_EXPLICIT_KEY,
    LANGUAGE_KEY,
    PAGE_KEY,
    SESSION_TOKEN_KEY,
    clear_authenticated_session,
)
from src.ui.theme import inject_global_theme

_logger = get_logger("ui.layout")

_NAV_GROUPS: tuple[tuple[str, tuple[tuple[str, str, str, Permission | tuple[Permission, ...]], ...]], ...] = (
    (
        "nav_group_overview",
        (("home", "🏠", "nav_home", Permission.AUTH_SELF_READ),),
    ),
    (
        "nav_group_dairy_ops",
        (
            ("farmers", "🧑‍🌾", "nav_farmers", Permission.FARMERS_READ),
            ("milk_collections", "🥛", "nav_milk_collections", Permission.MILK_COLLECTION_READ),
            ("milk_sales", "🚚", "nav_milk_sales", Permission.MILK_SALES_READ),
            ("reports", "📋", "nav_reports", Permission.REPORTS_READ),
        ),
    ),
    (
        "nav_group_feed_finance",
        (
            ("inventory", "📦", "nav_inventory", Permission.INVENTORY_READ),
            ("feed_purchases", "🛒", "nav_feed_purchases", Permission.FEED_PURCHASES_READ),
            ("feed_sales", "🌾", "nav_feed_sales", Permission.FEED_SALES_READ),
            ("farmer_payments", "💳", "nav_farmer_payments", Permission.FARMER_PAYMENTS_READ),
            ("finance", "📒", "nav_finance", Permission.FINANCE_READ),
            ("financial_reports", "💹", "nav_financial_reports", (Permission.REPORTS_READ, Permission.FINANCE_READ)),
        ),
    ),
    (
        "nav_group_ai_intel",
        (
            ("analytics", "📊", "nav_analytics", Permission.ANALYTICS_READ),
            ("forecasting", "📈", "nav_forecasting", Permission.FORECASTS_READ),
            ("models", "🧬", "nav_models", Permission.MODELS_READ),
            ("simulations", "🧪", "nav_simulations", Permission.SIMULATIONS_RUN),
            ("ai_recommendations", "💡", "nav_ai_recommendations", Permission.AI_RECOMMENDATIONS_READ),
            ("anomaly_detection", "🛡️", "nav_anomaly_detection", Permission.AI_RECOMMENDATIONS_READ),
            ("knowledge_assistant", "🤖", "nav_knowledge_assistant", Permission.AI_RECOMMENDATIONS_READ),
        ),
    ),
    (
        "nav_group_admin",
        (
            ("users", "👥", "nav_users", Permission.USERS_READ),
            ("audit", "📜", "nav_audit", Permission.AUDIT_READ),
        ),
    ),
)


def configure_streamlit_page(app_name: str, *, initial_sidebar_state: str = "expanded") -> None:
    """Apply Streamlit page configuration and DairyMitra SaaS theme."""
    st.set_page_config(
        page_title=app_name,
        page_icon=get_page_icon(),
        layout="wide",
        initial_sidebar_state=initial_sidebar_state,
    )
    inject_global_theme()


def sync_document_accessibility(lang: str) -> None:
    """Best-effort offline DOM sync for <html lang> and unnamed sidebar toggle aria-labels."""
    safe_lang = lang if lang in SUPPORTED_LANGUAGES else "en"
    lang_js = json.dumps(safe_lang)
    components.html(
        f"""<script>
(function() {{
  try {{
    var doc = window.parent.document;
    if (doc && doc.documentElement) {{
      doc.documentElement.setAttribute("lang", {lang_js});
    }}
    var selectors = [
      '[data-testid="stSidebarCollapseButton"] button',
      '[data-testid="stExpandSidebarButton"]',
      '[data-testid="collapsedControl"] button',
      'button[data-testid="stBaseButton-headerNoPadding"]',
      'button[data-testid*="headerNoPadding"]',
      'button[data-testid="baseButton-headerNoPadding"]',
      'section[data-testid="stSidebar"] button'
    ];
    function patchLabels() {{
      selectors.forEach(function(sel) {{
        doc.querySelectorAll(sel).forEach(function(btn) {{
          var text = (btn.innerText || btn.textContent || "").trim();
          var aria = (btn.getAttribute("aria-label") || "").trim();
          var title = (btn.getAttribute("title") || "").trim();
          var kind = (btn.getAttribute("kind") || "").trim();
          if (!aria && !title && (!text || kind === "headerNoPadding" || text === "keyboard_double_arrow_left" || text === "keyboard_double_arrow_right")) {{
            btn.setAttribute("aria-label", "Toggle navigation sidebar");
            btn.setAttribute("title", "Toggle navigation sidebar");
          }} else if ((text === "keyboard_double_arrow_left" || text === "keyboard_double_arrow_right") && !aria) {{
            btn.setAttribute("aria-label", "Toggle navigation sidebar");
          }}
        }});
      }});
      var sidebar = doc.querySelector('section[data-testid="stSidebar"]');
      if (sidebar) {{
        sidebar.setAttribute("aria-label", "Main navigation");
      }}
    }}
    patchLabels();
    setTimeout(patchLabels, 150);
    setTimeout(patchLabels, 500);
    setTimeout(patchLabels, 1200);
  }} catch (e) {{}}
}})();
</script>""",
        height=0,
    )


def render_safe_error(exc: Exception, *, lang: str = "en") -> None:
    """Display safe user-facing error without leaking internal details."""
    if isinstance(exc, DairyMitraError):
        st.error(exc.user_message)
        return
    _logger.error("Unhandled UI exception: %s", type(exc).__name__)
    st.error(t("error_unexpected", lang))


def _set_language_one_tap(code: str) -> None:
    if code in SUPPORTED_LANGUAGES:
        st.session_state[LANGUAGE_KEY] = code
        st.session_state[LANGUAGE_EXPLICIT_KEY] = True


def render_language_selector(*, in_sidebar: bool = True, key: str = "dm_lang_selector") -> str:
    """Render true 1-tap 3-button language switcher (EN | हिन्दी | मराठी).

    Single click updates session_state via on_click callback so the entire rerun
    renders immediately in the chosen language with zero second-click lag.
    """
    codes = list(SUPPORTED_LANGUAGES.keys())
    current = st.session_state.get(LANGUAGE_KEY, "en")
    if current not in codes:
        current = "en"
        st.session_state[LANGUAGE_KEY] = current

    target = st.sidebar if in_sidebar else st
    target.markdown(
        f'<div class="dm-lang-heading">🌐 {escape(t("language_label", current))}</div>',
        unsafe_allow_html=True,
    )
    cols = target.columns(3, gap="small")
    labels = {
        "en": t("lang_btn_en", current),
        "hi": t("lang_btn_hi", current),
        "mr": t("lang_btn_mr", current),
    }
    for col, code in zip(cols, codes):
        is_active = current == code
        with col:
            if st.button(
                labels[code],
                key=f"{key}_{code}",
                type="primary" if is_active else "secondary",
                use_container_width=True,
                on_click=_set_language_one_tap,
                args=(code,),
            ):
                _set_language_one_tap(code)
    return st.session_state.get(LANGUAGE_KEY, current)


def _is_allowed(actor: ActorContext, req: Permission | tuple[Permission, ...]) -> bool:
    if isinstance(req, tuple):
        return all(has_permission(actor, p) for p in req)
    return has_permission(actor, req)


def render_authenticated_sidebar(
    container: AppContainer,
    actor: ActorContext,
    lang: str,
) -> str:
    """Render grouped SaaS sidebar navigation, identity card, demo banner, and logout action."""
    if container.settings.is_demo_dataset:
        render_demo_banner(lang, container.settings.effective_db_name)

    with st.sidebar:
        logo_card = render_brand_logo_html(
            max_width_px=205,
            subtitle=t("app_subtitle", lang),
            compact=True,
        )
        sidebar_header_html = (
            f"{logo_card}"
            f'<div class="dm-user-card">'
            f'<div style="font-weight:700; color:#022A55; font-size:0.95rem;">{escape(actor.full_name)}</div>'
            f'<div style="font-size:0.8rem; color:#52606D;">@{escape(actor.username)} · <b>{escape(actor.role.value)}</b></div>'
            f"</div>"
        )
        st.markdown(sidebar_header_html, unsafe_allow_html=True)

        allowed_keys: list[str] = []
        current_page = st.session_state.get(PAGE_KEY, "home")

        for group_i18n_key, items in _NAV_GROUPS:
            visible = [
                (key, icon, i18n_key)
                for key, icon, i18n_key, perm in items
                if _is_allowed(actor, perm)
            ]
            if not visible:
                continue
            st.markdown(f'<div class="dm-nav-group">{escape(t(group_i18n_key, lang))}</div>', unsafe_allow_html=True)
            for key, icon, i18n_key in visible:
                allowed_keys.append(key)
                is_active = current_page == key
                if st.button(
                    f"{icon}  {t(i18n_key, lang)}",
                    key=f"nav_btn_{key}",
                    use_container_width=True,
                    type="primary" if is_active else "secondary",
                ):
                    st.session_state[PAGE_KEY] = key
                    st.rerun()

        if current_page not in allowed_keys:
            current_page = "home"
            st.session_state[PAGE_KEY] = "home"

        st.divider()
        render_language_selector()

        if st.button(f"🚪 {t('sign_out', lang)}", use_container_width=True):
            raw_token = st.session_state.get(SESSION_TOKEN_KEY)
            container.auth_service.logout(raw_token)
            clear_authenticated_session()
            st.rerun()

    return st.session_state.get(PAGE_KEY, "home")
