from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Iterable
from urllib.parse import urlparse

from core.config_governance import check_env_governance

@dataclass(frozen=True)
class ValidationIssue:
    level: str  # "ERROR" | "WARN"
    key: str
    message: str
    hint: str = ""


def _is_truthy(value: str | None) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "on"}


def _validate_secret_key(value: str | None) -> str | None:
    v = (value or "").strip()
    if not v:
        return "Missing SECRET_KEY."
    if len(v) < 32:
        return "SECRET_KEY is too short."
    return None


def _validate_field_encryption_key(value: str | None) -> str | None:
    v = (value or "").strip()
    if not v:
        return "Missing FIELD_ENCRYPTION_KEY."
    if len(v) != 32:
        return "FIELD_ENCRYPTION_KEY must be exactly 32 characters."
    return None


def _validate_url(name: str, value: str | None, *, schemes: Iterable[str]) -> str | None:
    v = (value or "").strip()
    if not v:
        return None
    try:
        parsed = urlparse(v)
    except Exception:
        return f"{name} is not a valid URL."
    if parsed.scheme not in set(schemes):
        return f"{name} must start with one of: {', '.join(schemes)}."
    if not parsed.netloc:
        return f"{name} is missing host information."
    return None


def validate_environment(*, strict: bool = True) -> list[ValidationIssue]:
    """
    Centralized environment validation.

    - Reads from os.environ (Django-environ should already have loaded .env).
    - Returns issues with actionable hints.
    - In strict mode, treats missing secrets as errors.
    """
    issues: list[ValidationIssue] = []

    gov = check_env_governance()
    if not gov.ok:
        for msg in gov.issues:
            issues.append(
                ValidationIssue(
                    level="ERROR" if strict else "WARN",
                    key="governance",
                    message=msg,
                    hint=gov.hints[0] if gov.hints else "",
                )
            )

    # ---- Required secrets (all environments; dev bootstrap generates them) ----
    secret_key = os.getenv("SECRET_KEY")
    msg = _validate_secret_key(secret_key)
    if msg:
        issues.append(
            ValidationIssue(
                level="ERROR" if strict else "WARN",
                key="SECRET_KEY",
                message=msg,
                hint="Run `python scripts/bootstrap_env.py` (or `setup.bat` / `./setup.sh`) to generate one for local dev.",
            )
        )

    field_key = os.getenv("FIELD_ENCRYPTION_KEY")
    msg = _validate_field_encryption_key(field_key)
    if msg:
        issues.append(
            ValidationIssue(
                level="ERROR" if strict else "WARN",
                key="FIELD_ENCRYPTION_KEY",
                message=msg,
                hint="Must be exactly 32 characters. Local dev scripts auto-generate this.",
            )
        )

    # ---- Database URL / settings ----
    database_url = os.getenv("DATABASE_URL", "").strip()
    if database_url:
        msg = _validate_url("DATABASE_URL", database_url, schemes=("postgres", "postgresql"))
        if msg:
            issues.append(
                ValidationIssue(
                    level="ERROR",
                    key="DATABASE_URL",
                    message=msg,
                    hint="Use `postgres://USER:PASSWORD@HOST:5432/DBNAME` (Docker uses service host `db`).",
                )
            )

    # ---- Redis / Celery ----
    redis_url = os.getenv("REDIS_URL", "").strip()
    msg = _validate_url("REDIS_URL", redis_url, schemes=("redis", "rediss"))
    if msg:
        issues.append(
            ValidationIssue(
                level="WARN" if not strict else "ERROR",
                key="REDIS_URL",
                message=msg,
                hint="For local dev without Redis/Celery, this can be left unset if your settings allow it. For Docker, use `redis://redis:6379/1`.",
            )
        )

    celery_broker = os.getenv("CELERY_BROKER_URL", "").strip()
    msg = _validate_url("CELERY_BROKER_URL", celery_broker, schemes=("redis", "rediss", "amqp", "pyamqp"))
    if msg:
        issues.append(
            ValidationIssue(
                level="WARN" if not strict else "ERROR",
                key="CELERY_BROKER_URL",
                message=msg,
                hint="In Docker, broker is typically `redis://redis:6379/0`.",
            )
        )

    # ---- Sentry ----
    sentry_dsn = os.getenv("SENTRY_DSN", "").strip()
    if sentry_dsn:
        # Sentry DSNs are URLs; accept http/https.
        msg = _validate_url("SENTRY_DSN", sentry_dsn, schemes=("http", "https"))
        if msg:
            issues.append(
                ValidationIssue(
                    level="WARN",
                    key="SENTRY_DSN",
                    message=msg,
                    hint="Leave empty to disable Sentry locally.",
                )
            )

    # ---- Razorpay (global fallback keys are optional) ----
    key_id = (os.getenv("RAZORPAY_KEY_ID") or "").strip()
    key_secret = (os.getenv("RAZORPAY_KEY_SECRET") or "").strip()
    webhook_secret = (os.getenv("RAZORPAY_WEBHOOK_SECRET") or "").strip()

    if any([key_id, key_secret, webhook_secret]):
        if not key_id or not key_secret:
            issues.append(
                ValidationIssue(
                    level="WARN" if not strict else "ERROR",
                    key="RAZORPAY_KEY_ID/RAZORPAY_KEY_SECRET",
                    message="Partial Razorpay global credentials set (key id/secret mismatch).",
                    hint="Either set both RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET, or leave them blank and configure institute/global keys in the UI database.",
                )
            )
        if webhook_secret and len(webhook_secret) < 8:
            issues.append(
                ValidationIssue(
                    level="WARN",
                    key="RAZORPAY_WEBHOOK_SECRET",
                    message="RAZORPAY_WEBHOOK_SECRET looks too short.",
                    hint="Use the webhook secret from the Razorpay dashboard; leave blank to rely on institute-scoped secrets.",
                )
            )
        if key_id and not re.match(r"^rzp_(live|test)_[A-Za-z0-9]+$", key_id):
            issues.append(
                ValidationIssue(
                    level="WARN",
                    key="RAZORPAY_KEY_ID",
                    message="RAZORPAY_KEY_ID does not match the common `rzp_test_...` / `rzp_live_...` format.",
                    hint="Double-check you copied the Key ID (not the secret) from Razorpay.",
                )
            )

    # ---- Opt-out switch ----
    if _is_truthy(os.getenv("IMS_SKIP_ENV_VALIDATION")):
        return []

    return issues


def raise_if_invalid(*, strict: bool = True) -> None:
    issues = validate_environment(strict=strict)
    errors = [i for i in issues if i.level == "ERROR"]
    if not errors:
        return

    lines = ["Environment validation failed:"]
    for issue in errors:
        lines.append(f"- {issue.key}: {issue.message}")
        if issue.hint:
            lines.append(f"  hint: {issue.hint}")
    lines.append("Set `IMS_SKIP_ENV_VALIDATION=1` to bypass (not recommended).")
    raise RuntimeError("\n".join(lines))
