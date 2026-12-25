"""Deterministic request fingerprinting for idempotent business submissions."""

from datetime import date, datetime
from decimal import Decimal
import hashlib
import json
from typing import Any


def _canonicalize(value: Any) -> Any:
    if isinstance(value, Decimal):
        return format(value.normalize(), "f")
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): _canonicalize(v) for k, v in sorted(value.items())}
    if isinstance(value, (list, tuple)):
        return [_canonicalize(v) for v in value]
    return value


def compute_request_fingerprint(scope: str, payload: dict[str, Any]) -> str:
    """Compute SHA-256 hex digest of normalized idempotent request inputs."""
    envelope = {"scope": scope, "payload": _canonicalize(payload)}
    encoded = json.dumps(envelope, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
