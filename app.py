"""DairyMitra Streamlit application entry point (Phase 1 Foundation)."""

import streamlit as st

from src.core.exceptions import DairyMitraError
from src.services.system_service import build_container
from src.ui.layout import (
    configure_streamlit_page,
    render_authenticated_sidebar,
    render_safe_error,
    sync_document_accessibility,
)
from src.ui.pages.ai_recommendations_page import render_ai_recommendations_page
from src.ui.pages.analytics_dashboard_page import render_analytics_dashboard_page
from src.ui.pages.anomaly_detection_page import render_anomaly_detection_page
from src.ui.pages.audit_page import render_audit_page
from src.ui.pages.farmer_payments_page import render_farmer_payments_page
from src.ui.pages.farmers_page import render_farmers_page
from src.ui.pages.feed_purchases_page import render_feed_purchases_page
from src.ui.pages.feed_sales_page import render_feed_sales_page
from src.ui.pages.finance_page import render_finance_page
from src.ui.pages.financial_reports_page import render_financial_reports_page
from src.ui.pages.forecasting_page import render_forecasting_page
from src.ui.pages.home_page import render_home_page
from src.ui.pages.inventory_page import render_inventory_page
from src.ui.pages.knowledge_assistant_page import render_knowledge_assistant_page
from src.ui.pages.login_page import render_login_page
from src.ui.pages.milk_collection_page import render_milk_collection_page
from src.ui.pages.milk_sales_page import render_milk_sales_page
from src.ui.pages.model_registry_page import render_model_registry_page
from src.ui.pages.reports_page import render_reports_page
from src.ui.pages.simulations_page import render_simulations_page
from src.ui.pages.users_page import render_users_page
from src.ui.session_state import (
    LANGUAGE_KEY,
    SESSION_TOKEN_KEY,
    init_session_defaults,
    resolve_current_actor,
)


@st.cache_resource
def _get_app_container():
    """Cache wired AppContainer and index initialization once per Streamlit server process."""
    return build_container(init_indexes=True)


def main() -> None:
    """Initialize container, validate session, and route to authorized views."""
    sidebar_state = "expanded" if st.session_state.get(SESSION_TOKEN_KEY) else "collapsed"
    configure_streamlit_page("DairyMitra", initial_sidebar_state=sidebar_state)

    try:
        container = _get_app_container()
    except DairyMitraError as exc:
        st.title("DairyMitra")
        render_safe_error(exc)
        st.stop()
        return
    except Exception as exc:
        st.title("DairyMitra")
        render_safe_error(exc)
        st.stop()
        return

    init_session_defaults(container.settings.default_language)
    lang = st.session_state.get(LANGUAGE_KEY, container.settings.default_language)

    actor = resolve_current_actor(container)
    if actor is None:
        sync_document_accessibility(lang)
        render_login_page(container, lang)
        return

    selected_page = render_authenticated_sidebar(container, actor, lang)
    active_lang = st.session_state.get(LANGUAGE_KEY, lang)
    sync_document_accessibility(active_lang)

    try:
        if selected_page == "farmers":
            render_farmers_page(container, actor, active_lang)
        elif selected_page == "milk_collections":
            render_milk_collection_page(container, actor, active_lang)
        elif selected_page == "milk_sales":
            render_milk_sales_page(container, actor, active_lang)
        elif selected_page == "reports":
            render_reports_page(container, actor, active_lang)
        elif selected_page == "inventory":
            render_inventory_page(container, actor, active_lang)
        elif selected_page == "feed_purchases":
            render_feed_purchases_page(container, actor, active_lang)
        elif selected_page == "feed_sales":
            render_feed_sales_page(container, actor, active_lang)
        elif selected_page == "farmer_payments":
            render_farmer_payments_page(container, actor, active_lang)
        elif selected_page == "finance":
            render_finance_page(container, actor, active_lang)
        elif selected_page == "financial_reports":
            render_financial_reports_page(container, actor, active_lang)
        elif selected_page == "analytics":
            render_analytics_dashboard_page(container, actor, active_lang)
        elif selected_page == "forecasting":
            render_forecasting_page(container, actor, active_lang)
        elif selected_page == "models":
            render_model_registry_page(container, actor, active_lang)
        elif selected_page == "simulations":
            render_simulations_page(container, actor, active_lang)
        elif selected_page == "ai_recommendations":
            render_ai_recommendations_page(container, actor, active_lang)
        elif selected_page == "anomaly_detection":
            render_anomaly_detection_page(container, actor, active_lang)
        elif selected_page == "knowledge_assistant":
            render_knowledge_assistant_page(container, actor, active_lang)
        elif selected_page == "users":
            render_users_page(container, actor, active_lang)
        elif selected_page == "audit":
            render_audit_page(container, actor, active_lang)
        else:
            render_home_page(container, actor, active_lang)
    except DairyMitraError as exc:
        render_safe_error(exc)
    except Exception as exc:
        render_safe_error(exc)


if __name__ == "__main__":
    main()
