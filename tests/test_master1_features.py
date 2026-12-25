"""Master Prompt 1 regression & feature tests:
- Google Gemini ONLY sequential fallback, non-eligible stop, PII sanitization, telemetry
- 1-tap EN/HI/MR language switching, persistence across login/logout, HI चारा & MR ॲ fixes, i18n parity
- Branding RGBA transparent assets & placeholder fallback (zero milk-glass emoji)
- Demo Data 10x10=100 determinism, idempotency, batch-scoped reset, live DB refusal, reconciliation
- BUG-07..BUG-13, NB-15, and near-zero MAPE guard verification
"""

from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image
import pytest
from streamlit.testing.v1 import AppTest

from src.config.settings import Settings
from src.core.exceptions import AuthenticationError, ValidationError
from src.core.i18n import _TRANSLATIONS, t
from src.db.connection import MongoDatabaseManager
from src.scripts.seed_demo_data import (
    DEMO_BATCH_ID,
    EXPECTED_DEMO_FARMERS,
    EXPECTED_TOTAL_ENTRIES,
    reset_demo_dataset,
    seed_demo_dataset,
)
from src.security.rbac import ActorContext
from src.security.roles import Role
from src.services.forecasting_service import (
    _compute_regression_metrics,
    _validate_horizon_days,
)
from src.services.gemini_provider import (
    GeminiFallbackProvider,
    GeminiProviderError,
    classify_gemini_error,
    sanitize_prompt_payload,
)
from src.services.rag_service import DairyKnowledgeService, detect_query_language
from src.services.system_service import build_container
from src.ui import branding
from tests.conftest import FakeMongoClient
from tests.fakes import FakeDatabase


def _make_settings(**overrides: object) -> Settings:
    base = {
        "_env_file": None,
        "app_env": "test",
        "app_secret_key": "test-secret-key-at-least-32-characters-long",
        "mongodb_uri": "mongodb://localhost:27017",
        "mongodb_db_name": "dairymitra_test_db",
        "bcrypt_rounds": 4,
        "gemini_api_key": "",
        "gemini_model": "",
        "gemini_primary_model": "",
        "gemini_secondary_model": "",
        "gemini_tertiary_model": "",
        "gemini_max_retries": 0,
    }
    base.update(overrides)
    return Settings(**base)


def _make_container(db_name: str = "dairymitra_demo_db", **settings_overrides: object):
    settings = _make_settings(mongodb_db_name=db_name, **settings_overrides)
    fake_db = FakeDatabase(db_name)
    mgr = MongoDatabaseManager(settings, client=FakeMongoClient(fake_db))
    return build_container(settings=settings, db_manager=mgr, init_indexes=True), fake_db


class _FakeRunner:
    def __init__(self, outcomes: dict[str, list[object]]) -> None:
        self._outcomes = {k: list(v) for k, v in outcomes.items()}
        self.calls: list[str] = []

    def invoke(self, *, model_id: str, system_prompt: str, user_prompt: str):
        self.calls.append(model_id)
        item = self._outcomes[model_id].pop(0)
        if isinstance(item, BaseException):
            raise item
        return item


# ---------------------------------------------------------------------------
# 1. Google Gemini ONLY Sequential Fallback Tests
# ---------------------------------------------------------------------------
def test_gemini_sequential_primary_success_never_calls_secondary() -> None:
    s = _make_settings(
        gemini_api_key="dummy-key-for-unit-test",
        gemini_primary_model="m-primary",
        gemini_secondary_model="m-secondary",
        gemini_tertiary_model="m-tertiary",
    )
    runner = _FakeRunner({"m-primary": [("Primary answer", {"total_tokens": 42})]})
    provider = GeminiFallbackProvider(s, runner=runner)
    res = provider.generate_with_fallback(system_prompt="sys", user_prompt="hello")
    assert res.text == "Primary answer"
    assert res.model_used == "m-primary"
    assert res.attempts == 1
    assert res.token_usage == {"total_tokens": 42}
    assert runner.calls == ["m-primary"]


def test_gemini_cascades_sequentially_on_429_timeout_503_only() -> None:
    s = _make_settings(
        gemini_api_key="dummy-key-for-unit-test",
        gemini_primary_model="m1",
        gemini_secondary_model="m2",
        gemini_tertiary_model="m3",
        gemini_max_retries=0,
    )
    runner = _FakeRunner(
        {
            "m1": [RuntimeError("429 RESOURCE_EXHAUSTED quota")],
            "m2": [TimeoutError("DEADLINE_EXCEEDED timeout")],
            "m3": [("Tertiary recovered", {"total_tokens": 18})],
        }
    )
    res = GeminiFallbackProvider(s, runner=runner).generate_with_fallback(
        system_prompt="sys", user_prompt="hello"
    )
    assert res.model_used == "m3"
    assert res.text == "Tertiary recovered"
    assert runner.calls == ["m1", "m2", "m3"]


@pytest.mark.parametrize(
    "err",
    [
        RuntimeError("400 INVALID_ARGUMENT bad prompt"),
        RuntimeError("401 UNAUTHENTICATED API_KEY_INVALID"),
        RuntimeError("403 PERMISSION_DENIED"),
        RuntimeError("404 NOT_FOUND model not found"),
        GeminiProviderError(
            "Blocked", error_class="POLICY_REFUSAL", eligible_for_fallback=False, model_attempted="m1"
        ),
    ],
)
def test_gemini_stops_immediately_on_non_eligible_errors(err: BaseException) -> None:
    s = _make_settings(
        gemini_api_key="dummy-key-for-unit-test",
        gemini_primary_model="m1",
        gemini_secondary_model="m2",
        gemini_tertiary_model="m3",
        gemini_max_retries=1,
    )
    runner = _FakeRunner({"m1": [err], "m2": [("Should never run", {})]})
    with pytest.raises(GeminiProviderError) as exc_info:
        GeminiFallbackProvider(s, runner=runner).generate_with_fallback(
            system_prompt="sys", user_prompt="hello"
        )
    assert exc_info.value.eligible_for_fallback is False
    assert runner.calls == ["m1"]


def test_gemini_pii_sanitization_and_offline_fallback() -> None:
    cleaned = sanitize_prompt_payload(
        {
            "total_liters": 120.5,
            "farmer_name": "Secret Farmer",
            "contact_number": "9999999999",
            "farmer_id": "507f1f77bcf86cd799439011",
            "api_key": "never-send",
            "nested": [{"milk_type": "COW", "email": "x@y.com", "avg_fat": 4.2}],
        }
    )
    assert cleaned == {"total_liters": 120.5, "nested": [{"milk_type": "COW", "avg_fat": 4.2}]}
    eligible, retry_same, cls, code = classify_gemini_error(RuntimeError("503 UNAVAILABLE"))
    assert (eligible, retry_same, cls, code) == (True, True, "SERVICE_UNAVAILABLE", 503)

    # Verify bounded exponential backoff executes before same-model retry and stops safely
    delays: list[float] = []
    s_retry = _make_settings(
        gemini_api_key="dummy-key-for-unit-test",
        gemini_primary_model="m1",
        gemini_secondary_model="m2",
        gemini_max_retries=2,
    )
    runner_retry = _FakeRunner(
        {
            "m1": [TimeoutError("t1"), TimeoutError("t2"), TimeoutError("t3")],
            "m2": [("Recovered after backoff", {"total_tokens": 9})],
        }
    )
    res_retry = GeminiFallbackProvider(
        s_retry, runner=runner_retry, backoff_base_seconds=0.3, sleep_fn=delays.append
    ).generate_with_fallback(system_prompt="sys", user_prompt="hello")
    assert res_retry.model_used == "m2"
    assert runner_retry.calls == ["m1", "m1", "m1", "m2"]
    assert delays == [pytest.approx(0.3), pytest.approx(0.6)]

    c, _ = _make_container("dairymitra_test_db")
    actor = ActorContext(user_id="u1", username="admin", full_name="Admin", role=Role.ADMIN, is_active=True)
    ans = c.rag_service.ask_question(actor, question="दुधारू पशुओं को क्या दें?", preferred_language="hi")
    assert ans["status"] == "FAQ_FALLBACK_NO_LLM"
    assert ans["model_used"] is None
    assert "Gemini API key" not in ans["answer"]
    assert "ऑफ़लाइन" in ans["answer"]


# ---------------------------------------------------------------------------
# 2. Localization, 1-Tap Switcher, Spelling & Unicode Fixes
# ---------------------------------------------------------------------------
def test_i18n_parity_hindi_chara_fix_and_marathi_unicode() -> None:
    en_keys = set(_TRANSLATIONS["en"].keys())
    assert en_keys == set(_TRANSLATIONS["hi"].keys())
    assert en_keys == set(_TRANSLATIONS["mr"].keys())
    for k, v in _TRANSLATIONS["hi"].items():
        assert "चरा" not in v, f"Typo चरा remaining in hi[{k}]: {v}"
    assert "चारा" in t("nav_feed_sales", "hi")
    mr_doc = Path("knowledge_base/docs/dairy_extension_mr.txt").read_text(encoding="utf-8")
    assert "\u0905\u0945" not in mr_doc
    assert "\u0972ल्युमिनियमची" in mr_doc
    assert detect_query_language("स्वच्छ दूध उत्पादनासाठी दूध काढण्यापूर्वी कोणती काळजी घ्यावी?") == "mr"


def test_one_tap_language_switch_and_persistence_across_login_logout() -> None:
    script = """
import streamlit as st
from src.config.settings import Settings
from src.db.connection import MongoDatabaseManager
from src.security.rbac import ActorContext
from src.security.roles import Role
from src.services.system_service import build_container
from src.ui.layout import configure_streamlit_page, render_authenticated_sidebar
from src.ui.session_state import LANGUAGE_KEY, clear_authenticated_session, init_session_defaults, set_authenticated_session
from tests.conftest import FakeMongoClient
from tests.fakes import FakeDatabase

s = Settings(
    app_env="test",
    app_secret_key="test-secret-key-at-least-32-characters-long",
    mongodb_uri="mongodb://localhost:27017",
    mongodb_db_name="dairymitra_test_db",
    bcrypt_rounds=4,
)
c = build_container(settings=s, db_manager=MongoDatabaseManager(s, client=FakeMongoClient(FakeDatabase("t"))), init_indexes=True)
actor = ActorContext(user_id="u1", username="admin", full_name="Admin", role=Role.ADMIN, is_active=True)
configure_streamlit_page("DairyMitra")
init_session_defaults("en")
render_authenticated_sidebar(c, actor, st.session_state[LANGUAGE_KEY])
"""
    at = AppTest.from_string(script)
    at.run(timeout=20)
    assert len(at.exception) == 0
    assert at.session_state["dm_language"] == "en"

    # Single click -> Marathi immediately on same run
    mr_btn = next(b for b in at.sidebar.button if b.key == "dm_lang_selector_mr")
    mr_btn.click().run(timeout=20)
    assert len(at.exception) == 0
    assert at.session_state["dm_language"] == "mr"
    assert any("दूध संकलन" in b.label for b in at.sidebar.button)

    # Single click -> Hindi immediately on same run
    hi_btn = next(b for b in at.sidebar.button if b.key == "dm_lang_selector_hi")
    hi_btn.click().run(timeout=20)
    assert at.session_state["dm_language"] == "hi"
    assert any("चारा बिक्री" in b.label for b in at.sidebar.button)


def test_explicit_language_preserved_on_login_and_logout() -> None:
    script = """
import streamlit as st
from src.ui.session_state import LANGUAGE_EXPLICIT_KEY, LANGUAGE_KEY, clear_authenticated_session, init_session_defaults, set_authenticated_session
init_session_defaults("en")
st.session_state[LANGUAGE_KEY] = "mr"
st.session_state[LANGUAGE_EXPLICIT_KEY] = True
set_authenticated_session("tok-1", "en")
assert st.session_state[LANGUAGE_KEY] == "mr"
clear_authenticated_session()
assert st.session_state[LANGUAGE_KEY] == "mr"
"""
    at = AppTest.from_string(script)
    at.run(timeout=10)
    assert len(at.exception) == 0


# ---------------------------------------------------------------------------
# 3. Branding Asset Tests
# ---------------------------------------------------------------------------
def test_branding_assets_are_transparent_rgba_and_placeholder_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    for p in (branding.LOGO_PATH, branding.MARK_PATH, branding.FAVICON_PATH):
        assert p.is_file(), f"Missing branding asset: {p}"
        with Image.open(p) as img:
            assert img.mode == "RGBA"
            alpha = np.array(img)[:, :, 3]
            assert float((alpha == 0).mean()) > 0.25
    with Image.open(branding.FAVICON_PATH) as fav:
        assert fav.size == (64, 64)
    html = branding.render_brand_logo_html()
    assert "data:image/png;base64," in html
    assert "dm-brand-card" in html
    assert "🥛" not in html

    monkeypatch.setattr(branding, "get_logo_path", lambda: None)
    fallback_html = branding.render_brand_logo_html()
    assert "Brand asset placeholder" in fallback_html
    assert "🥛" not in fallback_html


# ---------------------------------------------------------------------------
# 4. Demo Data Seeding (10 x 10 = 100), Idempotency, Reset & Live DB Refusal
# ---------------------------------------------------------------------------
def test_demo_seed_refuses_live_db() -> None:
    c, _ = _make_container("dairymitra_db")
    with pytest.raises(ValueError, match="dairymitra_db"):
        seed_demo_dataset(c, db_name="dairymitra_db")
    with pytest.raises(ValueError, match="dairymitra_db"):
        reset_demo_dataset(c, db_name="dairymitra_db")


def test_demo_seed_exact_10x10_idempotent_reconciled_and_scoped_reset() -> None:
    c, db = _make_container("dairymitra_demo_db", demo_mode=True, demo_db_name="dairymitra_demo_db")
    first = seed_demo_dataset(c, db_name="dairymitra_demo_db")
    assert first["farmers_created"] == EXPECTED_DEMO_FARMERS == 10
    assert first["entries_created"] == EXPECTED_TOTAL_ENTRIES == 100
    assert first["total_demo_farmers"] == 10
    assert first["total_demo_milk_entries"] == 100
    assert first["distinct_collection_dates"] >= 14
    assert db["milk_sales"].count_documents({}) == 0
    assert db["farmer_payments"].count_documents({}) == 0
    assert db["feed_purchases"].count_documents({}) == 0
    assert db["feed_sales"].count_documents({}) == 0
    assert db["financial_transactions"].count_documents({}) == 0
    assert db["users"].count_documents({}) == 0

    # Re-run must be 100% idempotent
    second = seed_demo_dataset(c, db_name="dairymitra_demo_db")
    assert second["farmers_created"] == 0
    assert second["entries_created"] == 0
    assert second["entries_replayed"] == 100
    assert db["farmers"].count_documents({}) == 10
    assert db["milk_collections"].count_documents({}) == 100
    admin = ActorContext(user_id="u1", username="admin", full_name="Admin", role=Role.ADMIN, is_active=True)
    pub_farmers = c.farmer_service.search_farmers(admin, limit=20)
    pub_colls = c.milk_collection_service.list_collections(admin, limit=20)
    assert all(f["is_demo"] is True for f in pub_farmers)
    assert all(r["is_demo"] is True for r in pub_colls)

    # Non-demo sentinel doc must survive batch-scoped reset
    db["farmers"].insert_one({"farmer_code": "REAL-KEEP", "full_name": "Keep Me", "is_demo": False})
    reset = reset_demo_dataset(c, db_name="dairymitra_demo_db", batch_id=DEMO_BATCH_ID)
    assert reset["farmers_deleted"] == 10
    assert reset["milk_collections_deleted"] == 100
    assert db["farmers"].count_documents({"farmer_code": "REAL-KEEP"}) == 1


# ---------------------------------------------------------------------------
# 5. ML Guardrails & BUG-07..13 Regression Checks
# ---------------------------------------------------------------------------
def test_near_zero_mape_guard_and_horizon_validation() -> None:
    m_small = _compute_regression_metrics(np.array([0.0, 0.1, 0.2]), np.array([1.0, 1.0, 1.0]))
    assert m_small["mape_percent"] is None
    m_ok = _compute_regression_metrics(np.array([10.0, 20.0, 30.0]), np.array([11.0, 18.0, 30.0]))
    assert m_ok["mape_percent"] == pytest.approx(6.67, abs=0.05)

    assert _validate_horizon_days(1) == 1
    assert _validate_horizon_days(30) == 30
    for bad in (0, -5, 31, 999, True, 7.5):
        with pytest.raises(ValidationError):
            _validate_horizon_days(bad)


def test_rag_load_kb_requires_authorization_bug10() -> None:
    c, _ = _make_container("dairymitra_test_db")
    with pytest.raises(AuthenticationError):
        c.rag_service.load_knowledge_base(None)
    assert c.settings.is_demo_dataset is False
    demo_s = _make_settings(demo_mode=True, demo_db_name="dairymitra_demo_db")
    assert demo_s.effective_db_name == "dairymitra_demo_db"
    assert demo_s.is_demo_dataset is True


# ---------------------------------------------------------------------------
# 6. Master 2: Explicit GEMINI_ENABLED Offline Toggle & User Admin Workflows
# ---------------------------------------------------------------------------
def test_gemini_enabled_false_forces_offline_even_with_key_and_models() -> None:
    s = _make_settings(
        gemini_enabled=False,
        gemini_api_key="dummy-key-present-but-disabled",
        gemini_primary_model="gemini-3.5-flash-lite",
        gemini_secondary_model="gemini-3.6-flash",
    )
    assert s.is_gemini_active is False
    summary = s.safe_summary()
    assert summary["gemini_configured"] is False
    assert summary["gemini_model"] == "Not configured"
    assert summary["gemini_fallback_count"] == 0
    with pytest.raises(GeminiProviderError) as exc_info:
        GeminiFallbackProvider(s).generate_with_fallback(system_prompt="sys", user_prompt="hi")
    assert exc_info.value.error_class == "GEMINI_DISABLED"

    c, _ = _make_container(
        "dairymitra_test_db",
        gemini_enabled=False,
        gemini_api_key="dummy-key-present-but-disabled",
        gemini_primary_model="gemini-3.5-flash-lite",
    )
    actor = ActorContext(user_id="u1", username="admin", full_name="Admin", role=Role.ADMIN, is_active=True)
    ans = c.rag_service.ask_question(actor, question="स्वच्छ दूध उत्पादनासाठी दूध काढण्यापूर्वी कोणती काळजी घ्यावी?")
    assert ans["status"] == "FAQ_FALLBACK_NO_LLM"
    assert ans["model_used"] is None


def test_user_change_password_reset_password_and_unlock_user() -> None:
    from src.core.exceptions import AccountLockedError, AuthorizationError

    c, _ = _make_container("dairymitra_test_db", max_failed_login_attempts=3)
    c.user_service.bootstrap_initial_admin(
        username="adm1", password="OldAdmin123", full_name="Admin One"
    )
    adm_login = c.auth_service.login("adm1", "OldAdmin123")
    admin = adm_login.actor

    # Self-service change_password: wrong current rejected, valid succeeds
    with pytest.raises(AuthenticationError):
        c.user_service.change_password(admin, current_password="Wrong123", new_password="NewAdmin456")
    c.user_service.change_password(admin, current_password="OldAdmin123", new_password="NewAdmin456")
    assert c.auth_service.login("adm1", "NewAdmin456").actor.username == "adm1"

    # Create operator & lock via 3 failed logins
    op_pub = c.user_service.create_user(
        admin, username="op1", password="OpPassword1", full_name="Operator One", role=Role.OPERATOR_STAFF
    )
    op_login = c.auth_service.login("op1", "OpPassword1")
    op_actor = op_login.actor

    # Operator cannot unlock or reset admin
    with pytest.raises(AuthorizationError):
        c.user_service.unlock_user(op_actor, op_pub["id"], reason="Self unlock attempt")
    with pytest.raises(AuthorizationError):
        c.user_service.reset_password(op_actor, admin.user_id, new_password="HackedPass99")

    for _ in range(3):
        try:
            c.auth_service.login("op1", "WrongPass99")
        except (AuthenticationError, AccountLockedError):
            pass
    with pytest.raises(AccountLockedError):
        c.auth_service.login("op1", "OpPassword1")

    # Admin unlock restores login
    c.user_service.unlock_user(admin, op_pub["id"], reason="Verified identity with operator")
    assert c.auth_service.login("op1", "OpPassword1").actor.username == "op1"

    # Admin reset_password revokes existing sessions & sets new password
    c.user_service.reset_password(admin, op_pub["id"], new_password="ResetPass999")
    with pytest.raises(AuthenticationError):
        c.auth_service.validate_session(op_login.raw_token)
    assert c.auth_service.login("op1", "ResetPass999").actor.username == "op1"
