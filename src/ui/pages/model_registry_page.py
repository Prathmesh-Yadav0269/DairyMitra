"""Phase 4 ML Model Registry & Version Management Streamlit page."""

import streamlit as st

from src.core.exceptions import DairyMitraError
from src.core.i18n import t
from src.security.permissions import Permission
from src.security.rbac import ActorContext, has_permission, require_authenticated
from src.services.system_service import AppContainer
from src.ui.components import render_page_header
from src.ui.layout import render_safe_error


def render_model_registry_page(
    container: AppContainer,
    actor: ActorContext | None,
    lang: str,
) -> None:
    verified = require_authenticated(actor)
    if not has_permission(verified, Permission.MODELS_READ):
        st.error(t("no_permission", lang))
        return

    render_page_header(t("models_heading", lang), subtitle="Immutable ML model versions, metrics, and controlled activation.", icon="🧬")

    try:
        models = container.model_registry_service.list_models(verified)
    except DairyMitraError as exc:
        render_safe_error(exc)
        return

    if not models:
        st.info(t("no_records", lang))
        return

    st.dataframe(
        [
            {
                "model_name": m["model_name"],
                "version": m["version"],
                "model_type": m["model_type"],
                "target_domain": m["target_domain"],
                "status": m["status"],
                "is_active": m["is_active"],
                "beats_baseline": m["beats_baseline"],
                "rmse": m["metrics"].get("rmse"),
                "mae": m["metrics"].get("mae"),
                "trained_at": str(m["trained_at"]),
            }
            for m in models
        ],
        use_container_width=True,
        hide_index=True,
    )

    if has_permission(verified, Permission.MODELS_MANAGE):
        st.subheader("Controlled Version Activation")
        sel_id = st.selectbox(
            "Select Model Version",
            options=[m["id"] for m in models],
            format_func=lambda mid: next(
                f"{x['model_name']} v{x['version']} ({x['status']})" for x in models if x["id"] == mid
            ),
        )
        chosen = next(x for x in models if x["id"] == sel_id)
        c1, c2 = st.columns(2)
        with c1:
            if not chosen["is_active"] and st.button(t("activate_version", lang)):
                try:
                    container.model_registry_service.activate_version(verified, sel_id)
                    st.rerun()
                except DairyMitraError as exc:
                    render_safe_error(exc)
        with c2:
            if chosen["is_active"] and st.button(t("deactivate_version", lang)):
                try:
                    container.model_registry_service.deactivate_version(verified, sel_id)
                    st.rerun()
                except DairyMitraError as exc:
                    render_safe_error(exc)
