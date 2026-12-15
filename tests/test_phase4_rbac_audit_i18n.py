"""Tests for Phase 4 five-role RBAC, indexes, audit logging, and EN/HI/MR localization."""

import pytest

from src.core.exceptions import AccountInactiveError, AuthenticationError, AuthorizationError
from src.core.i18n import t
from src.db.indexes import PHASE4_COLLECTIONS, ensure_phase4_indexes
from src.security.rbac import ActorContext
from src.security.roles import Role
from src.services.system_service import AppContainer
from tests.fakes import FakeDatabase


def test_phase4_indexes_created(fake_db: FakeDatabase) -> None:
    ensure_phase4_indexes(fake_db)
    assert set(PHASE4_COLLECTIONS).issubset(set(fake_db.list_collection_names()))
    assert fake_db["ml_models"].index_information()["uq_ml_model_name_version"]["unique"] is True
    assert fake_db["ml_forecasts"].index_information()["uq_ml_forecast_ref"]["unique"] is True


def test_phase4_five_role_rbac_and_audit(
    container: AppContainer,
    admin_actor: ActorContext,
) -> None:
    actors: dict[Role, ActorContext] = {}
    for role in (Role.MANAGER, Role.ACCOUNTANT, Role.OPERATOR_STAFF, Role.VIEWER):
        uname = f"p4_{role.value.lower()}"
        container.user_service.create_user(
            admin_actor,
            username=uname,
            password="RolePass123",
            full_name=f"{role.value} User",
            role=role,
        )
        actors[role] = container.auth_service.login(uname, "RolePass123").actor

    # Unauthenticated denied
    with pytest.raises(AuthenticationError):
        container.analytics_service.get_dashboard_analytics(None)
    with pytest.raises(AuthenticationError):
        container.forecasting_service.train_and_forecast(None, target_domain="MILK_COLLECTION_VOLUME")
    with pytest.raises(AuthenticationError):
        container.simulation_service.simulate_milk_economics(None)
    with pytest.raises(AuthenticationError):
        container.ai_decision_service.get_recommendations(None)

    # Inactive account denied
    inactive_mgr = ActorContext(
        user_id=actors[Role.MANAGER].user_id,
        username=actors[Role.MANAGER].username,
        full_name=actors[Role.MANAGER].full_name,
        role=Role.MANAGER,
        is_active=False,
    )
    with pytest.raises(AccountInactiveError):
        container.simulation_service.simulate_milk_economics(inactive_mgr)

    # VIEWER & OPERATOR_STAFF: read analytics/forecasts/AI, blocked from running forecasts/models/simulations
    for restricted_role in (Role.VIEWER, Role.OPERATOR_STAFF):
        act = actors[restricted_role]
        container.analytics_service.get_dashboard_analytics(act)
        container.forecasting_service.list_forecasts(act)
        container.ai_decision_service.get_recommendations(act)
        with pytest.raises(AuthorizationError):
            container.forecasting_service.train_and_forecast(act, target_domain="MILK_COLLECTION_VOLUME")
        with pytest.raises(AuthorizationError):
            container.model_registry_service.list_models(act)
        with pytest.raises(AuthorizationError):
            container.simulation_service.simulate_milk_economics(act)

    # ACCOUNTANT: can run simulations & read models, blocked from running/managing ML models
    acc = actors[Role.ACCOUNTANT]
    assert container.simulation_service.simulate_financial_budget(acc)["is_hypothetical"] is True
    assert container.model_registry_service.list_models(acc) == []
    with pytest.raises(AuthorizationError):
        container.forecasting_service.train_and_forecast(acc, target_domain="MILK_COLLECTION_VOLUME")

    # MANAGER: allowed to train/run forecasts & manage models
    mgr = actors[Role.MANAGER]
    fc_res = container.forecasting_service.train_and_forecast(mgr, target_domain="MILK_COLLECTION_VOLUME")
    assert fc_res["status"] == "INSUFFICIENT_DATA"

    events = container.audit_service.list_events(admin_actor, limit=100)
    denied = {(e["module"], e["action"], e["outcome"]) for e in events if e["outcome"] == "DENIED"}
    assert ("ml_forecasts", "permission_denied:forecasts:run", "DENIED") in denied
    assert ("simulations", "permission_denied:simulations:run", "DENIED") in denied


def test_multilingual_phase4_keys_available() -> None:
    keys = (
        "nav_analytics",
        "nav_forecasting",
        "nav_models",
        "nav_simulations",
        "nav_ai_recommendations",
        "shap_limitation_note",
        "simulation_disclaimer",
        "ai_advisory_notice",
    )
    for key in keys:
        en_v = t(key, "en")
        hi_v = t(key, "hi")
        mr_v = t(key, "mr")
        assert en_v != key
        assert hi_v != key and hi_v != en_v
        assert mr_v != key and mr_v != en_v
