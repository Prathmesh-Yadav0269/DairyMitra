"""End-to-End Integration & AI Reliability Tests for DairyMitra AI 2.0."""

from datetime import date, timedelta

import pytest

from src.config.settings import Settings
from src.core.exceptions import AuthenticationError, AuthorizationError, ValidationError
from src.services.rag_service import DairyKnowledgeService, _FAQ_SYSTEM_PROMPT
from src.services.system_service import AppContainer


class _MockGemini:
    def __init__(self, reply: str = "Grounded reply.", exc: Exception | None = None) -> None:
        self.reply = reply
        self.exc = exc

    def generate(self, *, system_prompt: str, user_prompt: str) -> str:
        if self.exc is not None:
            raise self.exc
        return self.reply


def test_full_end_to_end_cooperative_and_ai_workflow(
    container: AppContainer,
    admin_actor,
) -> None:
    # 1. Create a VIEWER user and verify RBAC isolation
    viewer_doc = container.user_service.create_user(
        admin_actor,
        username="viewer_e2e",
        password="ViewerPass123",
        full_name="E2E Viewer",
        role="VIEWER",
    )
    viewer_login = container.auth_service.login("viewer_e2e", "ViewerPass123")
    with pytest.raises(AuthorizationError):
        container.farmer_service.register_farmer(
            viewer_login.actor,
            farmer_code="V-BLOCK",
            full_name="Blocked",
            contact_number="9999999999",
            village="Pune",
            address="Lane 1",
        )
    assert container.auth_service.logout(viewer_login.raw_token) is True
    with pytest.raises(AuthenticationError):
        container.auth_service.validate_session(viewer_login.raw_token)

    # 2. Farmer, Supplier, Inventory, Feed Purchase, Milk Collection, Milk Sale, Feed Sale, Payment
    farmer = container.farmer_service.register_farmer(
        admin_actor,
        farmer_code="E2E-F-01",
        full_name="E2E Farmer",
        contact_number="9811111111",
        village="Baramati",
        address="Main Road",
    )
    supplier = container.supplier_service.register_supplier(
        admin_actor,
        supplier_code="E2E-SUP-01",
        name="E2E Feed Corp",
        contact_number="9822222222",
        address="MIDC",
    )
    item = container.inventory_service.register_item(
        admin_actor,
        item_code="E2E-FEED",
        name="Dairy Concentrate",
        category="CATTLE_FEED",
        unit="BAG",
        initial_stock="50",
        unit_cost="1100",
    )
    container.feed_purchase_service.record_purchase(
        admin_actor,
        supplier_id=supplier["id"],
        item_id=item["id"],
        quantity="100",
        unit_price="1100",
        payment_method="BANK_TRANSFER",
        purchase_datetime="2026-01-01",
    )
    container.milk_rate_service.configure_linear_rule(
        admin_actor,
        config_code="E2E-COW-RATE",
        milk_type="COW",
        base_rate="30.00",
        fat_factor="3.00",
        snf_factor="1.50",
        effective_from="2026-01-01",
    )

    start = date(2026, 1, 1)
    for i in range(28):
        d_str = (start + timedelta(days=i)).isoformat()
        qty = 45.0 + (i % 7) * 2.0 + i * 0.3
        if i == 25:
            qty = 12.0  # sudden drop for anomaly test
        container.milk_collection_service.record_collection(
            admin_actor,
            farmer_id=farmer["id"],
            milk_type="COW",
            quantity_liters=f"{qty:.2f}",
            fat_percent="4.20",
            snf_percent="8.50",
            collection_datetime=d_str,
        )
        container.feed_sale_service.record_feed_sale(
            admin_actor,
            farmer_id=farmer["id"],
            item_id=item["id"],
            quantity="2.0",
            unit_price="1250.00",
            payment_method="CASH",
            sale_datetime=d_str,
        )

    container.milk_sale_service.record_sale(
        admin_actor,
        buyer_name="City Dairy",
        milk_type="COW",
        quantity_liters="200.00",
        sale_rate_per_liter="56.00",
        sale_datetime="2026-01-20",
    )
    container.farmer_payment_service.record_payment(
        admin_actor,
        farmer_id=farmer["id"],
        amount="5000.00",
        payment_method="BANK_TRANSFER",
        payment_datetime="2026-01-21",
    )

    # 3. Analytics, Forecasting, Model Registry, Anomaly Detection, Knowledge Assistant
    analytics = container.analytics_service.get_dashboard_analytics(admin_actor, granularity="weekly")
    assert analytics["has_sufficient_data"] is True
    assert len(analytics["collection_trends"]) >= 1
    assert len(analytics["financial_trends"]) >= 1

    fc = container.forecasting_service.train_and_forecast(
        admin_actor,
        target_domain="MILK_COLLECTION_VOLUME",
        horizon_days=5,
        register_model=True,
    )
    assert fc["status"] == "COMPLETED"
    assert fc["model_version"] == 1
    # DEC-06 A: models that do not beat best baseline / lack >=28d HIGH confidence register without auto-activation.
    models_v1 = container.model_registry_service.list_models(
        admin_actor, model_name="MILK_COLLECTION_VOLUME"
    )
    assert models_v1[0]["status"] == "REGISTERED"
    assert models_v1[0]["is_active"] is False
    container.model_registry_service.activate_version(admin_actor, models_v1[0]["id"])

    scored = container.forecasting_service.predict_with_active_model(
        admin_actor,
        target_domain="MILK_COLLECTION_VOLUME",
        horizon_days=3,
    )
    assert scored["loaded_from_registry"] is True

    anom = container.anomaly_service.detect_live_anomalies(admin_actor)
    assert anom["status"] == "COMPLETED"
    assert any(a["observation_date"] == (start + timedelta(days=25)).isoformat() for a in anom["anomalies"])

    # 4. Knowledge Assistant & AI Summaries (offline fallback verified end-to-end)
    kb_res = container.rag_service.ask_question(admin_actor, question="How should raw milk be cooled?")
    assert kb_res["source_type"] == "FAQ_SUPPORTED"
    assert len(kb_res["citations"]) >= 1

    fc_sum = container.rag_service.summarize_operational_result(admin_actor, kind="forecast", payload=fc)
    anom_sum = container.rag_service.summarize_operational_result(admin_actor, kind="anomalies", payload=anom)
    an_sum = container.rag_service.summarize_operational_result(admin_actor, kind="analytics", payload=analytics)
    assert fc_sum["summary"] and anom_sum["summary"] and an_sum["summary"]


@pytest.mark.parametrize(
    "exc",
    [
        PermissionError("API_KEY_INVALID_SECRET_DO_NOT_LEAK"),
        TimeoutError("Request timed out"),
        ConnectionError("Network unreachable"),
    ],
)
def test_ai_reliability_error_and_fallback_modes(
    container: AppContainer,
    admin_actor,
    exc: Exception,
) -> None:
    s = Settings(
        app_env="test",
        app_secret_key="test-secret-key-at-least-32-characters-long",
        mongodb_uri="mongodb://localhost:27017",
        mongodb_db_name="dairymitra_test_db",
        bcrypt_rounds=4,
        gemini_api_key="super-secret-invalid-key-value",
        rag_min_similarity=0.12,
    )
    svc = DairyKnowledgeService(
        settings=s,
        audit_service=container.audit_service,
        llm_client=_MockGemini(exc=exc),
    )

    with pytest.raises(ValidationError):
        svc.ask_question(admin_actor, question="   ")

    # FAQ-supported query degrades gracefully to FAQ excerpt without leaking key
    res = svc.ask_question(admin_actor, question="How should raw milk be cooled?")
    assert res["status"] == "LLM_ERROR"
    assert res["source_type"] == "FAQ_SUPPORTED"
    assert "super-secret-invalid-key-value" not in res["answer"]
    assert "API_KEY_INVALID_SECRET_DO_NOT_LEAK" not in res["answer"]

    # Unrelated query degrades cleanly without fabricating citations
    res_oos = svc.ask_question(admin_actor, question="xyzqwerty123 unrelated")
    assert res_oos["status"] == "INSUFFICIENT_CONTEXT"
    assert res_oos["citations"] == []

    # Veterinary boundary in system prompt & multilingual fallbacks
    assert "qualified veterinarian" in _FAQ_SYSTEM_PROMPT.lower()
    svc_nokey = DairyKnowledgeService(
        settings=s.model_copy(update={"gemini_api_key": ""}),
        audit_service=container.audit_service,
    )
    for lang_code, q in [
        ("en", "xyzqwerty123"),
        ("hi", "कखगघङचछजझxyz"),
        ("mr", "टठडढणतथदधxyz"),
    ]:
        r = svc_nokey.ask_question(admin_actor, question=q, preferred_language=lang_code)
        assert r["status"] == "INSUFFICIENT_CONTEXT"
        assert r["citations"] == []
