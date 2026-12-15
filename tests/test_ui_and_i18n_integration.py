"""Phase 5 Streamlit AppTest UI execution and complete EN/HI/MR localization tests."""

import pathlib
import re
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from src.core.i18n import _TRANSLATIONS, t
from src.security.roles import Role
from src.services.system_service import AppContainer


def test_all_ui_translation_keys_present_across_en_hi_mr() -> None:
    ui_dir = pathlib.Path(__file__).resolve().parent.parent / "src" / "ui"
    used_keys: set[str] = set()
    for py_file in ui_dir.rglob("*.py"):
        content = py_file.read_text(encoding="utf-8")
        used_keys.update(re.findall(r"\bt\(\s*['\"]([a-zA-Z0-9_]+)['\"]", content))

    en_keys = set(_TRANSLATIONS["en"].keys())
    hi_keys = set(_TRANSLATIONS["hi"].keys())
    mr_keys = set(_TRANSLATIONS["mr"].keys())

    assert used_keys.issubset(en_keys), f"Missing EN keys: {used_keys - en_keys}"
    assert en_keys == hi_keys, f"EN vs HI mismatch: {en_keys ^ hi_keys}"
    assert en_keys == mr_keys, f"EN vs MR mismatch: {en_keys ^ mr_keys}"


def test_streamlit_app_login_navigation_and_languages(
    container: AppContainer,
) -> None:
    container.user_service.bootstrap_initial_admin(
        username="ui_admin",
        password="AdminPass123",
        full_name="UI Admin",
    )

    with patch("src.services.system_service.build_container", return_value=container), patch(
        "app.build_container", return_value=container
    ):
        at = AppTest.from_file("app.py", default_timeout=15)
        at.run()
        assert not at.exception
        assert len(at.header) >= 1

        # Attempt invalid login -> safe error displayed, stays unauthenticated
        at.text_input[0].input("ui_admin")
        at.text_input[1].input("WrongPass999")
        at.button[0].click()
        at.run()
        assert not at.exception
        assert len(at.error) >= 1

        # Valid login -> authenticated shell with all 18 Phase 1-4 nav options
        at.text_input[0].input("ui_admin")
        at.text_input[1].input("AdminPass123")
        at.button[0].click()
        at.run()
        assert not at.exception
        assert len(at.sidebar.radio) == 1

        nav_labels = list(at.sidebar.radio[0].options)
        expected_keys = [
            "home",
            "farmers",
            "milk_collections",
            "milk_sales",
            "reports",
            "inventory",
            "feed_purchases",
            "feed_sales",
            "farmer_payments",
            "finance",
            "financial_reports",
            "analytics",
            "forecasting",
            "models",
            "simulations",
            "ai_recommendations",
            "users",
            "audit",
        ]
        assert nav_labels == [t(f"nav_{k}" if k != "milk_collections" else "nav_milk_collections", "en") for k in [
            "home", "farmers", "milk_collections", "milk_sales", "reports",
            "inventory", "feed_purchases", "feed_sales", "farmer_payments",
            "finance", "financial_reports", "analytics", "forecasting",
            "models", "simulations", "ai_recommendations", "users", "audit",
        ]]

        # Visit every single page in English with zero exceptions
        for page_key in expected_keys:
            at.sidebar.radio[0].set_value(page_key)
            at.run()
            assert not at.exception, f"Exception rendering page '{page_key}'"

        # Switch languages to Hindi and Marathi and verify localized navigation renders
        at.sidebar.selectbox[0].set_value("hi")
        at.run()
        assert not at.exception
        assert t("nav_farmers", "hi") in list(at.sidebar.radio[0].options)

        at.sidebar.selectbox[0].set_value("mr")
        at.run()
        assert not at.exception
        assert t("nav_farmers", "mr") in list(at.sidebar.radio[0].options)

        # Logout clears session token and returns cleanly to localized login screen
        at.sidebar.button[0].click()
        at.run()
        assert not at.exception
        assert at.session_state["dm_session_token"] is None
        assert t("login_heading", "mr") in [h.value for h in at.header]


def test_streamlit_viewer_role_hides_admin_and_mutation_pages(
    container: AppContainer,
    admin_actor,
) -> None:
    container.user_service.create_user(
        admin_actor,
        username="ui_viewer",
        password="ViewerPass123",
        full_name="UI Viewer",
        role=Role.VIEWER,
    )

    with patch("src.services.system_service.build_container", return_value=container), patch(
        "app.build_container", return_value=container
    ):
        at = AppTest.from_file("app.py", default_timeout=15)
        at.run()
        at.text_input[0].input("ui_viewer")
        at.text_input[1].input("ViewerPass123")
        at.button[0].click()
        at.run()
        assert not at.exception

        nav_labels = list(at.sidebar.radio[0].options)
        assert t("nav_users", "en") not in nav_labels
        assert t("nav_audit", "en") not in nav_labels
        assert t("nav_models", "en") not in nav_labels
        assert t("nav_simulations", "en") not in nav_labels
        assert t("nav_analytics", "en") in nav_labels
