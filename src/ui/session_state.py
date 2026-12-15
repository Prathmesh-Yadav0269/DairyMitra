"""Session state synchronization with server-side MongoDB sessions."""

import streamlit as st

from src.core.exceptions import AccountInactiveError, AuthenticationError
from src.security.rbac import ActorContext
from src.services.system_service import AppContainer

SESSION_TOKEN_KEY = "dm_session_token"
LANGUAGE_KEY = "dm_language"
PAGE_KEY = "dm_active_page"
AUTH_NOTICE_KEY = "dm_auth_notice"


def init_session_defaults(default_language: str = "en") -> None:
    """Initialize required session_state keys if absent."""
    if SESSION_TOKEN_KEY not in st.session_state:
        st.session_state[SESSION_TOKEN_KEY] = None
    if LANGUAGE_KEY not in st.session_state:
        st.session_state[LANGUAGE_KEY] = default_language
    if PAGE_KEY not in st.session_state:
        st.session_state[PAGE_KEY] = "home"


def set_authenticated_session(raw_token: str, preferred_language: str) -> None:
    """Store opaque server-issued session token in Streamlit state."""
    st.session_state[SESSION_TOKEN_KEY] = raw_token
    st.session_state[LANGUAGE_KEY] = preferred_language
    st.session_state[PAGE_KEY] = "home"
    st.session_state.pop(AUTH_NOTICE_KEY, None)


def clear_authenticated_session() -> None:
    """Clear local session state on logout or invalidation."""
    st.session_state[SESSION_TOKEN_KEY] = None
    st.session_state[PAGE_KEY] = "home"


def resolve_current_actor(container: AppContainer) -> ActorContext | None:
    """Validate stored session token against backend AuthService on every rerun."""
    raw_token = st.session_state.get(SESSION_TOKEN_KEY)
    if not raw_token:
        return None
    try:
        return container.auth_service.validate_session(raw_token)
    except (AuthenticationError, AccountInactiveError) as exc:
        clear_authenticated_session()
        st.session_state[AUTH_NOTICE_KEY] = exc.user_message
        return None
