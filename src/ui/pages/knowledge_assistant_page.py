"""Phase 5 Lightweight Multilingual Dairy Knowledge Assistant Streamlit page."""

import streamlit as st

from src.core.exceptions import DairyMitraError
from src.core.i18n import t
from src.security.permissions import Permission
from src.security.rbac import ActorContext, has_permission, require_authenticated
from src.services.system_service import AppContainer
from src.ui.components import render_page_header
from src.ui.layout import render_safe_error

_CHAT_KEY = "dm_rag_chat_history"

_SUGGESTED_QUESTIONS = [
    "How should raw milk be cooled and stored at a collection center?",
    "What is a balanced ration for lactating cows and how much mineral mixture is needed?",
    "दुधारू पशुओं को थनैला रोग के लक्षण दिखने पर क्या सावधानी रखनी चाहिए?",
    "स्वच्छ दूध उत्पादनासाठी दूध काढण्यापूर्वी कोणती काळजी घ्यावी?",
]


def render_knowledge_assistant_page(
    container: AppContainer,
    actor: ActorContext | None,
    lang: str,
) -> None:
    verified = require_authenticated(actor)
    if not has_permission(verified, Permission.AI_RECOMMENDATIONS_READ):
        st.error(t("no_permission", lang))
        return

    render_page_header(
        t("nav_knowledge_assistant", lang),
        subtitle=t("ka_subtitle", lang),
        badge="EN · HI · MR",
        badge_tone="success",
        icon="🤖",
    )
    st.info(t("ka_notice", lang))

    if _CHAT_KEY not in st.session_state:
        st.session_state[_CHAT_KEY] = []

    kb_status = container.rag_service.get_index_status(verified)
    c1, c2, c3 = st.columns([2, 1, 1])
    with c1:
        pref_lang = st.selectbox(
            t("ka_response_language", lang),
            options=["auto", "en", "hi", "mr"],
            format_func=lambda code: {
                "auto": t("ka_auto_detect", lang),
                "en": "English",
                "hi": "हिन्दी (Hindi)",
                "mr": "मराठी (Marathi)",
            }[code],
        )
    with c2:
        st.metric(t("ka_loaded_chunks", lang), kb_status.get("total_chunks", 0))
    with c3:
        if st.button(t("ka_clear_chat", lang), use_container_width=True):
            st.session_state[_CHAT_KEY] = []
            st.rerun()

    if not container.settings.is_gemini_active:
        st.warning(t("ka_offline_caption", lang), icon="⚠️")

    if has_permission(verified, Permission.MODELS_MANAGE):
        with st.expander(t("ka_expander_title", lang), expanded=False):
            chain_label = " -> ".join(container.settings.gemini_model_chain) if container.settings.is_gemini_active else "Offline"
            st.caption(f"Corpus Dir: `{container.settings.rag_knowledge_dir}` | Gemini Chain: `{chain_label}`")
            if kb_status.get("documents"):
                st.dataframe(kb_status["documents"], use_container_width=True, hide_index=True)
            if st.button(t("ka_reload_faqs", lang)):
                try:
                    meta = container.rag_service.reload_knowledge_base(verified)
                    st.success(f"Reloaded {meta['total_chunks']} FAQ chunks.")
                    st.rerun()
                except DairyMitraError as exc:
                    render_safe_error(exc)

    st.caption(t("ka_suggested_questions", lang))
    q_cols = st.columns(2)
    selected_prompt: str | None = None
    for idx_q, sq in enumerate(_SUGGESTED_QUESTIONS):
        if q_cols[idx_q % 2].button(sq, key=f"rag_sq_{idx_q}", use_container_width=True):
            selected_prompt = sq

    for entry in st.session_state[_CHAT_KEY]:
        with st.chat_message("user"):
            st.write(entry["question"])
        with st.chat_message("assistant"):
            badge = {
                "FAQ_SUPPORTED": t("ka_badge_faq", lang),
                "GENERAL_EXPLANATION": t("ka_badge_general", lang),
                "INSUFFICIENT_CONTEXT": t("ka_badge_insufficient", lang),
            }.get(entry.get("source_type", ""), "Response")
            model_meta = f" | {t('ka_model_used_label', lang)}: `{entry['model_used']}`" if entry.get("model_used") else " | `Offline FAQ`"
            st.caption(
                f"**{badge}** | Detected: `{entry['detected_language']}` | "
                f"Response: `{entry['response_language']}` | Score: `{entry.get('top_similarity', 0.0)}`{model_meta}"
            )
            st.write(entry["answer"])
            if entry.get("citations"):
                with st.expander(t("ka_sources_heading", lang)):
                    for cite in entry["citations"]:
                        st.markdown(
                            f"- **{cite['title']}** ({cite['author_institution']}) — "
                            f"`{cite['page_or_section']}` | Score: `{cite['similarity_score']}`"
                        )
                    for ch in entry.get("retrieved_chunks", []):
                        st.text(f"[{ch['title']} | {ch['page_or_section']}] {ch['text']}")

    chat_input = st.chat_input(t("ka_input_placeholder", lang))
    prompt = selected_prompt or chat_input
    if prompt:
        with st.spinner(t("ka_searching_spinner", lang)):
            try:
                res = container.rag_service.ask_question(
                    verified,
                    question=prompt,
                    preferred_language=pref_lang,
                    ui_lang_hint=lang,
                )
                st.session_state[_CHAT_KEY].append(
                    {
                        "question": prompt,
                        "answer": res["answer"],
                        "source_type": res["source_type"],
                        "detected_language": res["detected_language"],
                        "response_language": res["response_language"],
                        "model_used": res.get("model_used"),
                        "top_similarity": res["top_similarity"],
                        "citations": res["citations"],
                        "retrieved_chunks": res["retrieved_chunks"],
                    }
                )
                st.rerun()
            except DairyMitraError as exc:
                render_safe_error(exc)
