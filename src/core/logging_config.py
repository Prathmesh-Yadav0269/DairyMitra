"""Technical logging setup with automatic secret/credential redaction."""

import logging
import re

_CREDENTIAL_PATTERNS = [
    (re.compile(r"(mongodb(?:\+srv)?://)[^/@]+@"), r"\1***:***@"),
    (re.compile(r"(?i)(password|passwd|secret|token|api_key)\s*[=:]\s*['\"]?[^\s,;'\"]+"), r"\1=***"),
]


class SecretRedactingFilter(logging.Filter):
    """Sanitize log records to prevent accidental secret/URI credential leakage."""

    def filter(self, record: logging.LogRecord) -> bool:
        message = str(record.getMessage())
        for pattern, replacement in _CREDENTIAL_PATTERNS:
            message = pattern.sub(replacement, message)
        record.msg = message
        record.args = ()
        return True


def configure_logging(level: str = "INFO") -> logging.Logger:
    """Configure root logger for DairyMitra with safe formatting and redaction."""
    root = logging.getLogger("dairymitra")
    if not root.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%SZ",
        )
        handler.setFormatter(formatter)
        handler.addFilter(SecretRedactingFilter())
        root.addHandler(handler)
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    root.propagate = False
    return root


def get_logger(name: str) -> logging.Logger:
    """Return a child logger under the dairymitra namespace."""
    return logging.getLogger(f"dairymitra.{name}")
