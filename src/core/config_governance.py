from __future__ import annotations

import os
from dataclasses import dataclass


CURRENT_ENV_SCHEMA_VERSION = "2"


@dataclass(frozen=True)
class EnvGovernanceResult:
    ok: bool
    profile: str
    schema_version: str
    issues: list[str]
    hints: list[str]


DEPRECATED_VARS: dict[str, str] = {
    # Example: "OLD_REDIS_URL": "Use REDIS_URL instead.",
}


def detect_profile() -> str:
    """
    Determine environment profile.

    Order of precedence:
    - IMS_ENV_PROFILE explicit override
    - Docker detection
    - DJANGO_SETTINGS_MODULE heuristic
    - Fallback: local
    """
    explicit = (os.getenv("IMS_ENV_PROFILE") or "").strip().lower()
    if explicit:
        return explicit

    # Common Docker hints
    if (os.getenv("RUNNING_IN_DOCKER") or "").strip() == "1":
        return "docker"
    if os.path.exists("/.dockerenv"):
        return "docker"

    settings_module = (os.getenv("DJANGO_SETTINGS_MODULE") or "").strip()
    if settings_module.endswith(".prod"):
        return "production"
    if settings_module.endswith(".dev"):
        return "local"
    if "staging" in settings_module:
        return "staging"

    return "local"


def check_env_governance() -> EnvGovernanceResult:
    issues: list[str] = []
    hints: list[str] = []

    schema_version = (os.getenv("IMS_ENV_SCHEMA_VERSION") or "").strip() or "1"
    if schema_version != CURRENT_ENV_SCHEMA_VERSION:
        issues.append(
            f"IMS_ENV_SCHEMA_VERSION mismatch (found {schema_version}, expected {CURRENT_ENV_SCHEMA_VERSION})."
        )
        hints.append(
            "Update your `.env` using `.env.example` (local) or `.env.docker.example` (Docker), then set IMS_ENV_SCHEMA_VERSION accordingly."
        )

    for key, guidance in DEPRECATED_VARS.items():
        if os.getenv(key):
            issues.append(f"Deprecated env var set: {key}.")
            hints.append(guidance)

    profile = detect_profile()
    if profile not in {"local", "docker", "staging", "production"}:
        issues.append(f"Unknown IMS_ENV_PROFILE: {profile}.")
        hints.append("Set IMS_ENV_PROFILE to one of: local, docker, staging, production.")

    ok = not issues
    return EnvGovernanceResult(ok=ok, profile=profile, schema_version=schema_version, issues=issues, hints=hints)

