"""Secure CLI bootstrap for creating the initial DairyMitra ADMIN account."""

import argparse
import getpass
import os
import sys

from src.core.exceptions import DairyMitraError
from src.services.system_service import build_container


def main() -> int:
    """Bootstrap initial ADMIN user when none exists."""
    parser = argparse.ArgumentParser(
        description="Bootstrap the initial DairyMitra ADMIN account."
    )
    parser.add_argument(
        "--username",
        default=os.getenv("BOOTSTRAP_ADMIN_USERNAME", ""),
        help="Admin username (or set BOOTSTRAP_ADMIN_USERNAME).",
    )
    parser.add_argument(
        "--full-name",
        default=os.getenv("BOOTSTRAP_ADMIN_FULL_NAME", "System Administrator"),
        help="Admin display name.",
    )
    parser.add_argument(
        "--email",
        default=os.getenv("BOOTSTRAP_ADMIN_EMAIL", ""),
        help="Optional admin email.",
    )
    parser.add_argument(
        "--language",
        default=os.getenv("DEFAULT_LANGUAGE", "en"),
        help="Preferred language (en, hi, mr).",
    )
    args = parser.parse_args()

    username = args.username.strip()
    if not username:
        username = input("Admin username: ").strip()

    password = os.getenv("BOOTSTRAP_ADMIN_PASSWORD", "")
    if not password:
        password = getpass.getpass("Admin password (min 8 chars, letters + digits): ")
        confirm = getpass.getpass("Confirm admin password: ")
        if password != confirm:
            print("ERROR: Passwords do not match.", file=sys.stderr)
            return 1

    try:
        container = build_container(init_indexes=True)
        created = container.user_service.bootstrap_initial_admin(
            username=username,
            password=password,
            full_name=args.full_name,
            email=args.email or None,
            preferred_language=args.language,
        )
        print(
            f"SUCCESS: Initial ADMIN '{created['username']}' created (id={created['id']})."
        )
        return 0
    except DairyMitraError as exc:
        print(f"ERROR [{exc.error_code}]: {exc.user_message}", file=sys.stderr)
        return 1
    finally:
        from src.db.connection import reset_db_manager

        reset_db_manager()


if __name__ == "__main__":
    raise SystemExit(main())
