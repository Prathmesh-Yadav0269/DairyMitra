"""UI Smoke & Rendering tests for all 21 redesigned DairyMitra AI 2.0 pages."""

from streamlit.testing.v1 import AppTest


def test_all_21_pages_and_sidebar_render_without_exceptions() -> None:
    login_script = """
from src.config.settings import Settings
from src.db.connection import MongoDatabaseManager
from src.services.system_service import build_container
from src.ui.layout import configure_streamlit_page
from src.ui.pages.login_page import render_login_page
from src.ui.session_state import init_session_defaults
from tests.conftest import FakeMongoClient
from tests.fakes import FakeDatabase

s = Settings(
    _env_file=None,
    app_env="test",
    app_secret_key="test-secret-key-at-least-32-characters-long",
    mongodb_uri="mongodb://localhost:27017",
    mongodb_db_name="dairymitra_test_db",
    bcrypt_rounds=4,
)
c = build_container(settings=s, db_manager=MongoDatabaseManager(s, client=FakeMongoClient(FakeDatabase("t"))), init_indexes=True)
configure_streamlit_page("DairyMitra")
init_session_defaults("en")
render_login_page(c, "en")
"""
    at_login = AppTest.from_string(login_script)
    at_login.run(timeout=20)
    assert len(at_login.exception) == 0

    auth_script = """
from src.config.settings import Settings
from src.db.connection import MongoDatabaseManager
from src.security.rbac import ActorContext
from src.security.roles import Role
from src.services.system_service import build_container
from src.ui.layout import configure_streamlit_page, render_authenticated_sidebar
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
from src.ui.pages.milk_collection_page import render_milk_collection_page
from src.ui.pages.milk_sales_page import render_milk_sales_page
from src.ui.pages.model_registry_page import render_model_registry_page
from src.ui.pages.reports_page import render_reports_page
from src.ui.pages.simulations_page import render_simulations_page
from src.ui.pages.users_page import render_users_page
from src.ui.session_state import init_session_defaults
from tests.conftest import FakeMongoClient
from tests.fakes import FakeDatabase

s = Settings(
    _env_file=None,
    app_env="test",
    app_secret_key="test-secret-key-at-least-32-characters-long",
    mongodb_uri="mongodb://localhost:27017",
    mongodb_db_name="dairymitra_test_db",
    bcrypt_rounds=4,
    gemini_api_key="",
)
c = build_container(settings=s, db_manager=MongoDatabaseManager(s, client=FakeMongoClient(FakeDatabase("t"))), init_indexes=True)
actor = ActorContext(user_id="u1", username="admin", full_name="Sakshi Pawar", role=Role.ADMIN, is_active=True)

configure_streamlit_page("DairyMitra")
init_session_defaults("en")
render_authenticated_sidebar(c, actor, "en")

for fn in (
    render_home_page,
    render_farmers_page,
    render_milk_collection_page,
    render_milk_sales_page,
    render_reports_page,
    render_inventory_page,
    render_feed_purchases_page,
    render_feed_sales_page,
    render_farmer_payments_page,
    render_finance_page,
    render_financial_reports_page,
    render_analytics_dashboard_page,
    render_forecasting_page,
    render_model_registry_page,
    render_simulations_page,
    render_ai_recommendations_page,
    render_anomaly_detection_page,
    render_knowledge_assistant_page,
    render_users_page,
    render_audit_page,
):
    fn(c, actor, "en")
"""
    at = AppTest.from_string(auth_script)
    at.run(timeout=30)
    assert len(at.exception) == 0


def test_home_page_system_health_states() -> None:
    """Verify Home page health cards, expander, disconnected DB handling, and secret redaction."""
    connected_script = """
from src.config.settings import Settings
from src.db.connection import MongoDatabaseManager
from src.security.rbac import ActorContext
from src.security.roles import Role
from src.services.system_service import build_container
from src.ui.pages.home_page import render_home_page
from src.ui.session_state import init_session_defaults
from tests.conftest import FakeMongoClient
from tests.fakes import FakeDatabase

s = Settings(
    _env_file=None,
    app_env="development",
    app_secret_key="test-secret-key-at-least-32-characters-long",
    mongodb_uri="mongodb://user:supersecret@localhost:27017",
    mongodb_db_name="dairymitra_db",
    bcrypt_rounds=4,
    gemini_api_key="",
    gemini_model="gemini-2.5-flash",
)
c = build_container(settings=s, db_manager=MongoDatabaseManager(s, client=FakeMongoClient(FakeDatabase("dairymitra_db"))), init_indexes=True)
actor = ActorContext(user_id="u1", username="admin", full_name="Sakshi Pawar", role=Role.ADMIN, is_active=True)
init_session_defaults("en")
render_home_page(c, actor, "en")
"""
    at1 = AppTest.from_string(connected_script)
    at1.run(timeout=20)
    assert len(at1.exception) == 0
    md1 = "\\n".join(m.value for m in at1.markdown)
    assert "MongoDB Status" in md1
    assert "Connected" in md1
    assert "dairymitra_db" in md1
    assert "Application Status" in md1
    assert "Development" in md1
    assert "Gemini API Status" in md1
    assert "Not Configured" in md1
    assert "gemini-2.5-flash" in md1
    assert "FAQ Knowledge Assistant" in md1
    assert "Available" in md1
    assert "supersecret" not in md1
    assert len(at1.expander) == 1
    assert at1.expander[0].label == "View Technical Configuration"
    assert len(at1.json) == 0

    disconnected_script = """
from src.config.settings import Settings
from src.core.exceptions import DairyMitraError
from src.db.connection import MongoDatabaseManager
from src.security.rbac import ActorContext
from src.security.roles import Role
from src.services.system_service import build_container
from src.ui.pages.home_page import render_home_page
from src.ui.session_state import init_session_defaults
from tests.conftest import FakeMongoClient
from tests.fakes import FakeDatabase

s = Settings(
    _env_file=None,
    app_env="production",
    app_secret_key="test-secret-key-at-least-32-characters-long",
    mongodb_uri="mongodb://localhost:27017",
    mongodb_db_name="dairymitra_db",
    bcrypt_rounds=4,
    gemini_api_key="AIzaTestSecretShouldNotAppearInUI",
    gemini_model="gemini-2.5-flash",
)
mgr = MongoDatabaseManager(s, client=FakeMongoClient(FakeDatabase("dairymitra_db")))
c = build_container(settings=s, db_manager=mgr, init_indexes=True)
def _fail_ping():
    raise DairyMitraError("Simulated MongoDB outage")
mgr.ping = _fail_ping
actor = ActorContext(user_id="u1", username="admin", full_name="Sakshi Pawar", role=Role.ADMIN, is_active=True)
init_session_defaults("en")
render_home_page(c, actor, "en")
"""
    at2 = AppTest.from_string(disconnected_script)
    at2.run(timeout=20)
    assert len(at2.exception) == 0
    md2 = "\\n".join(m.value for m in at2.markdown)
    assert "Disconnected" in md2
    assert "Configured" in md2
    assert "Production" in md2
    assert "AIzaTestSecretShouldNotAppearInUI" not in md2


def test_home_page_recent_activity_formatting() -> None:
    """Verify Recent Activity shows timestamps, readable labels, badges, separate logins, and empty state."""
    empty_script = """
from src.config.settings import Settings
from src.db.connection import MongoDatabaseManager
from src.security.rbac import ActorContext
from src.security.roles import Role
from src.services.system_service import build_container
from src.ui.pages.home_page import render_home_page
from src.ui.session_state import init_session_defaults
from tests.conftest import FakeMongoClient
from tests.fakes import FakeDatabase

s = Settings(
    _env_file=None,
    app_env="development",
    app_secret_key="test-secret-key-at-least-32-characters-long",
    mongodb_uri="mongodb://localhost:27017",
    mongodb_db_name="dairymitra_db",
    bcrypt_rounds=4,
)
c = build_container(settings=s, db_manager=MongoDatabaseManager(s, client=FakeMongoClient(FakeDatabase("dairymitra_db"))), init_indexes=True)
actor = ActorContext(user_id="u1", username="admin", full_name="Sakshi Pawar", role=Role.ADMIN, is_active=True)
init_session_defaults("en")
render_home_page(c, actor, "en")
"""
    at_empty = AppTest.from_string(empty_script)
    at_empty.run(timeout=20)
    assert len(at_empty.exception) == 0
    assert "No Recent Audit Events" in "\\n".join(m.value for m in at_empty.markdown)

    logs_script = """
from datetime import datetime, timezone
from src.config.settings import Settings
from src.db.connection import MongoDatabaseManager
from src.security.rbac import ActorContext
from src.security.roles import Role
from src.services.system_service import build_container
from src.ui.pages.home_page import render_home_page
from src.ui.session_state import init_session_defaults
from tests.conftest import FakeMongoClient
from tests.fakes import FakeDatabase

s = Settings(
    _env_file=None,
    app_env="development",
    app_secret_key="test-secret-key-at-least-32-characters-long",
    mongodb_uri="mongodb://localhost:27017",
    mongodb_db_name="dairymitra_db",
    bcrypt_rounds=4,
)
c = build_container(settings=s, db_manager=MongoDatabaseManager(s, client=FakeMongoClient(FakeDatabase("dairymitra_db"))), init_indexes=True)
c.audit_service.list_events = lambda actor, limit=8: [
    {"timestamp": datetime(2026, 12, 19, 9, 15, 0, tzinfo=timezone.utc), "actor_username": "admin", "module": "auth", "action": "login", "outcome": "SUCCESS"},
    {"timestamp": datetime(2026, 12, 19, 10, 30, 5, tzinfo=timezone.utc), "actor_username": "admin", "module": "auth", "action": "login", "outcome": "FAILURE"},
]
actor = ActorContext(user_id="u1", username="admin", full_name="Sakshi Pawar", role=Role.ADMIN, is_active=True)
init_session_defaults("en")
render_home_page(c, actor, "en")
"""
    at_logs = AppTest.from_string(logs_script)
    at_logs.run(timeout=20)
    assert len(at_logs.exception) == 0
    md_logs = "\\n".join(m.value for m in at_logs.markdown)
    assert "2026-12-19" in md_logs
    assert "10:30:05" in md_logs
    assert "09:15:00" in md_logs
    assert "User Login" in md_logs
    assert "dm-badge-success" in md_logs
    assert "dm-badge-danger" in md_logs
    assert md_logs.index("10:30:05") < md_logs.index("09:15:00")


def test_sidebar_navigation_groups_and_rbac_all_roles() -> None:
    """Verify all 5 nav groups and 20 pages render for ADMIN and respect RBAC for all 5 roles."""
    expected_counts = {
        "ADMIN": 20,
        "MANAGER": 19,
        "ACCOUNTANT": 18,
        "OPERATOR_STAFF": 14,
        "VIEWER": 16,
    }
    for role_name, expected_pages in expected_counts.items():
        script = f"""
from src.config.settings import Settings
from src.db.connection import MongoDatabaseManager
from src.security.rbac import ActorContext
from src.security.roles import Role
from src.services.system_service import build_container
from src.ui.layout import configure_streamlit_page, render_authenticated_sidebar
from src.ui.session_state import init_session_defaults
from tests.conftest import FakeMongoClient
from tests.fakes import FakeDatabase

s = Settings(
    _env_file=None,
    app_env="test",
    app_secret_key="test-secret-key-at-least-32-characters-long",
    mongodb_uri="mongodb://localhost:27017",
    mongodb_db_name="dairymitra_test_db",
    bcrypt_rounds=4,
)
c = build_container(settings=s, db_manager=MongoDatabaseManager(s, client=FakeMongoClient(FakeDatabase("t"))), init_indexes=True)
actor = ActorContext(user_id="u1", username="tester", full_name="Tester", role=Role.{role_name}, is_active=True)
configure_streamlit_page("DairyMitra")
init_session_defaults("en")
render_authenticated_sidebar(c, actor, "en")
"""
        at = AppTest.from_string(script)
        at.run(timeout=20)
        assert len(at.exception) == 0
        # 20/19/18/14/16 nav buttons + 3 one-tap language buttons + 1 Sign Out button
        assert len(at.sidebar.button) == expected_pages + 4
        sidebar_md = "\\n".join(m.value for m in at.sidebar.markdown)
        from html import escape
        for grp in ("Overview", "Dairy Operations", "Feed & Finance", "AI & Intelligence"):
            assert escape(grp) in sidebar_md
        if role_name in {"ADMIN", "MANAGER"}:
            assert "Administration" in sidebar_md
        else:
            assert "Administration" not in sidebar_md


def test_no_indented_or_blank_line_html_in_ui_components_and_pages() -> None:
    """Verify HTML markdown blocks contain no blank lines or leading indentation that CommonMark turns into raw text."""
    script = """
from src.config.settings import Settings
from src.db.connection import MongoDatabaseManager
from src.security.rbac import ActorContext
from src.security.roles import Role
from src.services.system_service import build_container
from src.ui.components import render_empty_state, render_kpi_row, render_page_header, render_status_cards
from src.ui.pages.farmers_page import render_farmers_page
from src.ui.pages.milk_collection_page import render_milk_collection_page
from src.ui.pages.users_page import render_users_page
from src.ui.session_state import init_session_defaults
from tests.conftest import FakeMongoClient
from tests.fakes import FakeDatabase

s = Settings(
    _env_file=None,
    app_env="test",
    app_secret_key="test-secret-key-at-least-32-characters-long",
    mongodb_uri="mongodb://localhost:27017",
    mongodb_db_name="dairymitra_test_db",
    bcrypt_rounds=4,
)
c = build_container(settings=s, db_manager=MongoDatabaseManager(s, client=FakeMongoClient(FakeDatabase("t"))), init_indexes=True)
actor = ActorContext(user_id="u1", username="admin", full_name="Sakshi Pawar", role=Role.ADMIN, is_active=True)
init_session_defaults("en")
render_page_header("Title Only", subtitle="Sub text", icon="🐄")
render_kpi_row([{"label": "KPI", "value": "10"}])
render_status_cards([{"title": "DB", "status": "Connected", "tone": "success", "details": ["ok"]}])
render_empty_state("Empty", "Nothing yet")
render_farmers_page(c, actor, "en")
render_milk_collection_page(c, actor, "en")
render_users_page(c, actor, "en")
"""
    at = AppTest.from_string(script)
    at.run(timeout=20)
    assert len(at.exception) == 0
    for md in at.markdown:
        val = md.value
        if val.lstrip().startswith("<div") or val.lstrip().startswith("<p"):
            assert "\n\n" not in val
            for line in val.splitlines():
                assert not line.startswith("    ")
