"""Password hashing and opaque session token utilities."""

import hashlib
import hmac
import secrets

import bcrypt


def hash_password(plain_password: str, *, rounds: int = 12) -> str:
    """Hash a plaintext password using bcrypt with per-password salt."""
    if not isinstance(plain_password, str) or not plain_password:
        raise ValueError("Password must be a non-empty string.")
    salt = bcrypt.gensalt(rounds=rounds)
    hashed = bcrypt.hashpw(plain_password.encode("utf-8"), salt)
    return hashed.decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    if not isinstance(plain_password, str) or not isinstance(password_hash, str):
        return False
    if not plain_password or not password_hash:
        return False
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            password_hash.encode("utf-8"),
        )
    except (ValueError, TypeError):
        return False


def generate_session_token() -> str:
    """Generate a cryptographically random opaque session token."""
    return secrets.token_urlsafe(32)


def hash_session_token(raw_token: str, secret_key: str) -> str:
    """Derive a keyed HMAC-SHA256 digest of a session token for database storage."""
    if not isinstance(raw_token, str) or not raw_token:
        raise ValueError("Session token must be a non-empty string.")
    if not isinstance(secret_key, str) or not secret_key:
        raise ValueError("Secret key must be a non-empty string.")
    return hmac.new(
        secret_key.encode("utf-8"),
        raw_token.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
