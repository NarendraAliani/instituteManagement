from __future__ import annotations

import secrets
import threading

_locals = threading.local()


def generate_correlation_id() -> str:
    # URL-safe, short enough for logs/headers.
    return secrets.token_urlsafe(12)


def set_correlation_id(correlation_id: str | None) -> None:
    _locals.correlation_id = correlation_id


def get_correlation_id() -> str | None:
    return getattr(_locals, "correlation_id", None)

