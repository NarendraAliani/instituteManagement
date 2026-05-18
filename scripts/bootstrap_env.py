"""
Bootstrap local environment configuration.

Goals:
- Ensure `.env` exists (copy from `.env.example` if present).
- Ensure required secrets exist for local development:
  - SECRET_KEY (Django)
  - FIELD_ENCRYPTION_KEY (project-specific; used for field-level encryption)

This script is intentionally safe:
- It only edits the local `.env` file.
- It never prints generated secrets to stdout.
"""

from __future__ import annotations

import os
import secrets
import shutil
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT_DIR / ".env"
ENV_EXAMPLE_FILE = ROOT_DIR / ".env.example"


def _read_env_lines(path: Path) -> list[str]:
    if not path.exists():
        return []
    return path.read_text(encoding="utf-8").splitlines(keepends=True)


def _write_env_lines(path: Path, lines: list[str]) -> None:
    path.write_text("".join(lines), encoding="utf-8")


def _parse_env(lines: list[str]) -> dict[str, str]:
    env: dict[str, str] = {}
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        env[key.strip()] = value.strip()
    return env


def _set_env_value(lines: list[str], key: str, value: str) -> list[str]:
    """
    Replace KEY=... if present, otherwise append KEY=value.
    Preserves comments and unrelated formatting.
    """
    updated: list[str] = []
    found = False

    for raw in lines:
        stripped = raw.lstrip()
        if stripped.startswith("#") or "=" not in stripped:
            updated.append(raw)
            continue

        k, _ = stripped.split("=", 1)
        if k.strip() != key:
            updated.append(raw)
            continue

        newline = "\n" if raw.endswith("\n") else ""
        updated.append(f"{key}={value}{newline}")
        found = True

    if not found:
        if updated and not updated[-1].endswith("\n"):
            updated[-1] = updated[-1] + "\n"
        updated.append(f"{key}={value}\n")

    return updated


def _ensure_env_file() -> None:
    if ENV_FILE.exists():
        return

    if ENV_EXAMPLE_FILE.exists():
        shutil.copyfile(ENV_EXAMPLE_FILE, ENV_FILE)
        return

    # Minimal fallback if example template is missing.
    _write_env_lines(
        ENV_FILE,
        [
            "# Auto-generated minimal .env for local development\n",
            "DEBUG=True\n",
        ],
    )


def _generate_django_secret_key() -> str:
    # Prefer Django's generator if Django is installed; fallback to URL-safe token.
    try:
        from django.core.management.utils import get_random_secret_key

        return get_random_secret_key()
    except Exception:
        return secrets.token_urlsafe(48)


def _generate_field_encryption_key() -> str:
    """
    Produce a 32-character key.
    The project template expects "exactly 32 characters".
    """
    alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    return "".join(secrets.choice(alphabet) for _ in range(32))


def main() -> int:
    _ensure_env_file()

    lines = _read_env_lines(ENV_FILE)
    env = _parse_env(lines)

    secret_key = env.get("SECRET_KEY", "").strip()
    if not secret_key:
        lines = _set_env_value(lines, "SECRET_KEY", _generate_django_secret_key())

    field_key = env.get("FIELD_ENCRYPTION_KEY", "").strip()
    if not field_key:
        lines = _set_env_value(lines, "FIELD_ENCRYPTION_KEY", _generate_field_encryption_key())

    # Default to dev settings for local setup unless user explicitly overrides.
    settings_module = env.get("DJANGO_SETTINGS_MODULE", "").strip()
    if not settings_module:
        lines = _set_env_value(lines, "DJANGO_SETTINGS_MODULE", "config.settings.dev")

    # Governance defaults for local dev (safe, can be overridden).
    schema_version = env.get("IMS_ENV_SCHEMA_VERSION", "").strip()
    if not schema_version:
        lines = _set_env_value(lines, "IMS_ENV_SCHEMA_VERSION", "2")
    profile = env.get("IMS_ENV_PROFILE", "").strip()
    if not profile:
        lines = _set_env_value(lines, "IMS_ENV_PROFILE", "local")

    _write_env_lines(ENV_FILE, lines)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
