"""Protected User Management page (Phase 1 foundation)."""

import streamlit as st

from src.core.exceptions import DairyMitraError
from src.core.i18n import SUPPORTED_LANGUAGES, t
from src.security.permissions import Permission
from src.security.rbac import ActorContext, has_permission, require_authenticated
from src.security.roles import ALL_ROLES
from src.services.system_service import AppContainer
from src.ui.components import render_page_header
from src.ui.layout import render_safe_error


def render_users_page(container: AppContainer, actor: ActorContext | None, lang: str) -> None:
    """Render user listing and authorized user-management operations."""
    verified = require_authenticated(actor)
    if not has_permission(verified, Permission.USERS_READ):
        st.error(t("no_permission", lang))
        return

    render_page_header(t("users_heading", lang), subtitle="Manage cooperative user accounts, roles, and active status.", icon="👥")

    if has_permission(verified, Permission.USERS_CREATE):
        with st.expander(t("create_user", lang), expanded=False):
            with st.form("create_user_form", clear_on_submit=True):
                new_username = st.text_input(t("username", lang), max_chars=32)
                new_full_name = st.text_input(t("full_name", lang), max_chars=120)
                new_email = st.text_input(t("email_optional", lang), max_chars=254)
                new_password = st.text_input(t("password", lang), type="password", max_chars=128)
                new_role = st.selectbox(
                    t("role", lang),
                    options=[r.value for r in ALL_ROLES],
                    index=len(ALL_ROLES) - 1,
                )
                new_lang = st.selectbox(
                    t("language_label", lang),
                    options=list(SUPPORTED_LANGUAGES.keys()),
                    format_func=lambda code: SUPPORTED_LANGUAGES[code],
                )
                create_submitted = st.form_submit_button(t("create_user", lang))

            if create_submitted:
                try:
                    created = container.user_service.create_user(
                        verified,
                        username=new_username,
                        password=new_password,
                        full_name=new_full_name,
                        role=new_role,
                        email=new_email or None,
                        preferred_language=new_lang,
                    )
                    st.success(f"Created user `{created['username']}` ({created['role']}).")
                    st.rerun()
                except DairyMitraError as exc:
                    render_safe_error(exc)

    try:
        users = container.user_service.list_users(verified)
    except DairyMitraError as exc:
        render_safe_error(exc)
        return

    if not users:
        st.info("No users found.")
        return

    can_assign_role = has_permission(verified, Permission.USERS_ROLE_ASSIGN)
    can_toggle_status = has_permission(verified, Permission.USERS_STATUS_UPDATE)

    for user in users:
        with st.container(border=True):
            c1, c2, c3, c4 = st.columns([3, 2, 2, 2])
            with c1:
                st.markdown(f"**{user['full_name']}** (`{user['username']}`)")
                if user.get("email"):
                    st.caption(user["email"])
            with c2:
                status_text = t("active", lang) if user["is_active"] else t("inactive", lang)
                st.write(f"{t('role', lang)}: `{user['role']}`")
                st.caption(f"Status: {status_text}")
            with c3:
                if can_assign_role:
                    role_values = [r.value for r in ALL_ROLES]
                    current_idx = role_values.index(user["role"]) if user["role"] in role_values else 0
                    selected_role = st.selectbox(
                        "Role",
                        options=role_values,
                        index=current_idx,
                        key=f"role_select_{user['id']}",
                        label_visibility="collapsed",
                    )
                    if st.button(t("update_role", lang), key=f"role_btn_{user['id']}"):
                        try:
                            container.user_service.assign_role(verified, user["id"], selected_role)
                            st.success(f"Updated role for `{user['username']}` to `{selected_role}`.")
                            st.rerun()
                        except DairyMitraError as exc:
                            render_safe_error(exc)
            with c4:
                if can_toggle_status:
                    target_active = not user["is_active"]
                    btn_label = t("activate", lang) if target_active else t("deactivate", lang)
                    if st.button(btn_label, key=f"status_btn_{user['id']}"):
                        try:
                            container.user_service.set_user_active_status(
                                verified,
                                user["id"],
                                target_active,
                            )
                            st.success(f"Updated status for `{user['username']}`.")
                            st.rerun()
                        except DairyMitraError as exc:
                            render_safe_error(exc)
