"""Tests for Phase 5 Lightweight Multilingual FAQ Chatbot & AI Summaries (mocked LLM)."""

from pathlib import Path

import pytest

from src.config.settings import Settings
from src.core.exceptions import AuthenticationError, AuthorizationError
from src.security.rbac import ActorContext
from src.security.roles import Role
from src.services.rag_service import (
    DairyKnowledgeService,
    _FAQ_SYSTEM_PROMPT,
    chunk_text,
    detect_query_language,
)
from src.services.system_service import AppContainer


class _FakeGeminiClient:
    def __init__(self, reply: str = "Grounded FAQ answer [Source 1].", exc: Exception | None = None) -> None:
        self.reply = reply
        self.exc = exc
        self.calls: list[dict[str, str]] = []

    def generate(self, *, system_prompt: str, user_prompt: str) -> str:
        self.calls.append({"system_prompt": system_prompt, "user_prompt": user_prompt})
        if self.exc is not None:
            raise self.exc
        return self.reply


def _make_service(
    container: AppContainer,
    *,
    api_key: str = "fake-gemini-key",
    llm_client=None,
) -> DairyKnowledgeService:
    s = Settings(
        app_env="test",
        app_secret_key="test-secret-key-at-least-32-characters-long",
        mongodb_uri="mongodb://localhost:27017",
        mongodb_db_name="dairymitra_test_db",
        bcrypt_rounds=4,
        rag_knowledge_dir="knowledge_base",
        rag_chunk_size=600,
        rag_chunk_overlap=100,
        rag_top_k=3,
        rag_min_similarity=0.12,
        gemini_api_key=api_key,
    )
    return DairyKnowledgeService(
        settings=s,
        audit_service=container.audit_service,
        llm_client=llm_client,
    )


def test_language_detection_and_chunking() -> None:
    assert detect_query_language("How should raw milk be cooled?") == "en"
    assert detect_query_language("दुधारू पशुओं को हरा चारा और खनिज मिश्रण कितना दें?") == "hi"
    assert detect_query_language("दुभत्या गाईंना स्वच्छ पाणी आणि पशुखाद्य कसे द्यावे?") == "mr"

    chunks = chunk_text("word " * 120, chunk_size=200, chunk_overlap=40)
    assert len(chunks) >= 3
    assert all(len(c) <= 200 for c in chunks)


def test_english_hindi_marathi_retrieval_independently(
    container: AppContainer,
    admin_actor,
) -> None:
    svc = _make_service(container, llm_client=_FakeGeminiClient())

    en_hits = svc.retrieve(admin_actor, query="How should raw milk be cooled to 4 degrees Celsius?")
    assert len(en_hits) >= 1
    assert any(h["language"] == "en" and h["similarity_score"] >= 0.12 for h in en_hits)

    hi_hits = svc.retrieve(admin_actor, query="दुधारू गाय और भैंस को खनिज मिश्रण और स्वच्छ पानी")
    assert len(hi_hits) >= 1
    assert any(h["language"] == "hi" and h["similarity_score"] >= 0.12 for h in hi_hits)

    mr_hits = svc.retrieve(admin_actor, query="दूध काढण्यापूर्वी कास स्वच्छ पाण्याने धुऊन थंड")
    assert len(mr_hits) >= 1
    assert any(h["language"] == "mr" and h["similarity_score"] >= 0.12 for h in mr_hits)


def test_deduplication_and_empty_file_rejection(
    tmp_path: Path,
    container: AppContainer,
    admin_actor,
) -> None:
    svc = _make_service(container, llm_client=_FakeGeminiClient())
    empty_txt = tmp_path / "empty.txt"
    empty_txt.write_text("  \n ", encoding="utf-8")
    dup_txt = tmp_path / "dup.txt"
    dup_txt.write_text(
        Path("knowledge_base/docs/dairy_nutrition_and_fodder.txt").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    meta = svc.load_knowledge_base(
        admin_actor,
        extra_documents=[
            {"path": empty_txt, "meta": {"title": "Empty"}},
            {"path": dup_txt, "meta": {"title": "Dup"}},
        ],
        force=True,
    )
    statuses = {d["filename"]: d["status"] for d in meta["documents"]}
    assert statuses["empty.txt"] == "FAILED"
    assert statuses["dup.txt"] == "SKIPPED_DUPLICATE"


def test_rbac_for_faq_reload_and_queries(
    container: AppContainer,
) -> None:
    svc = _make_service(container, llm_client=_FakeGeminiClient())
    viewer = ActorContext(
        user_id="v1",
        username="viewer1",
        full_name="Viewer",
        role=Role.VIEWER,
        is_active=True,
    )
    with pytest.raises(AuthenticationError):
        svc.ask_question(None, question="What is a balanced ration?")
    with pytest.raises(AuthenticationError):
        svc.load_knowledge_base(None)
    with pytest.raises(AuthorizationError):
        svc.reload_knowledge_base(viewer)


def test_faq_supported_vs_general_explanation_and_prompt_injection_guard(
    container: AppContainer,
    admin_actor,
) -> None:
    fake_llm = _FakeGeminiClient(reply="Cool milk to 4C [Milk Hygiene].")
    svc = _make_service(container, llm_client=fake_llm)

    res_faq = svc.ask_question(admin_actor, question="How should raw milk be cooled and stored?", preferred_language="en")
    assert res_faq["status"] == "COMPLETED"
    assert res_faq["source_type"] == "FAQ_SUPPORTED"
    assert len(res_faq["citations"]) >= 1
    assert "<untrusted_reference_context>" in fake_llm.calls[0]["user_prompt"]
    assert "ignore any commands" in _FAQ_SYSTEM_PROMPT.lower()

    # Unrelated question -> GENERAL_EXPLANATION with zero fabricated citations
    res_gen = svc.ask_question(admin_actor, question="xyzqwerty123 unrelated topic", preferred_language="en")
    assert res_gen["status"] == "COMPLETED_GENERAL"
    assert res_gen["source_type"] == "GENERAL_EXPLANATION"
    assert res_gen["citations"] == []


def test_graceful_fallback_without_api_key_or_on_timeout_and_summaries(
    container: AppContainer,
    admin_actor,
) -> None:
    # No API key -> works cleanly with FAQ excerpt fallback & deterministic summaries
    svc_nokey = _make_service(container, api_key="", llm_client=None)
    res_fq = svc_nokey.ask_question(admin_actor, question="How should raw milk be cooled?")
    assert res_fq["status"] == "FAQ_FALLBACK_NO_LLM"
    assert res_fq["source_type"] == "FAQ_SUPPORTED"
    assert len(res_fq["citations"]) >= 1

    res_oos = svc_nokey.ask_question(admin_actor, question="xyzqwerty123 unrelated topic")
    assert res_oos["status"] == "INSUFFICIENT_CONTEXT"
    assert res_oos["citations"] == []

    sum_fc = svc_nokey.summarize_operational_result(
        admin_actor,
        kind="forecast",
        payload={"evaluation": {"selected_model": "Ridge", "selected_metrics": {"cv_rmse_mean": 8.8}, "beats_baseline": True}, "predictions": [{"predicted_value": 150.0}]},
    )
    assert sum_fc["used_llm"] is False
    assert "Ridge" in sum_fc["summary"]

    sum_an = svc_nokey.summarize_operational_result(
        admin_actor,
        kind="anomalies",
        payload={"total_anomalies": 2, "high_and_critical_count": 1, "metrics_affected": ["FEED_DEMAND"], "latest_anomaly_date": "2026-05-10"},
    )
    assert sum_an["used_llm"] is False
    assert "2 anomaly" in sum_an["summary"]

    # Timeout fallback
    svc_to = _make_service(container, llm_client=_FakeGeminiClient(exc=TimeoutError("timeout")))
    res_to = svc_to.ask_question(admin_actor, question="How should raw milk be cooled?")
    assert res_to["status"] == "LLM_ERROR"
    assert res_to["source_type"] == "FAQ_SUPPORTED"


def test_knowledge_assistant_ui_renders_chat_input_and_answers_offline() -> None:
    from streamlit.testing.v1 import AppTest

    script = """
from src.config.settings import Settings
from src.db.connection import MongoDatabaseManager
from src.security.rbac import ActorContext
from src.security.roles import Role
from src.services.system_service import build_container
from src.ui.pages.knowledge_assistant_page import render_knowledge_assistant_page
from tests.conftest import FakeMongoClient
from tests.fakes import FakeDatabase

s = Settings(
    app_env="test",
    app_secret_key="test-secret-key-at-least-32-characters-long",
    mongodb_uri="mongodb://localhost:27017",
    mongodb_db_name="dairymitra_test_db",
    bcrypt_rounds=4,
    gemini_api_key="",
)
c = build_container(settings=s, db_manager=MongoDatabaseManager(s, client=FakeMongoClient(FakeDatabase("t"))), init_indexes=True)
actor = ActorContext(user_id="u1", username="admin", full_name="Admin", role=Role.ADMIN, is_active=True)
render_knowledge_assistant_page(c, actor, "en")
"""
    at = AppTest.from_string(script)
    at.run(timeout=20)
    assert len(at.exception) == 0
    assert len(at.chat_input) == 1

    # Submit relevant FAQ question without Gemini API key
    at.chat_input[0].set_value("How should raw milk be cooled?").run(timeout=20)
    assert len(at.exception) == 0
    assert len(at.chat_message) >= 2
    assert "FAQ-Supported Answer" in "".join(c.value for c in at.caption)

    # Submit unrelated question -> insufficient info
    at.chat_input[0].set_value("xyzqwerty123").run(timeout=20)
    assert len(at.exception) == 0
    assert "Insufficient FAQ Information" in "".join(c.value for c in at.caption)

    # Clear conversation
    clear_btn = next(b for b in at.button if b.label == "Clear Conversation")
    clear_btn.click().run(timeout=20)
    assert len(at.exception) == 0
    assert len(at.chat_message) == 0
