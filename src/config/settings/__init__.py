# ─────────────────────────────────────────────────────────────────────────────
# Settings Package Initializer
# ─────────────────────────────────────────────────────────────────────────────
# This file controls which settings module is loaded when Django imports
# `config.settings`.
#
# RESOLUTION ORDER:
#   1. DJANGO_SETTINGS_MODULE environment variable (highest priority)
#   2. This __init__.py fallback (defaults to dev.py for local development)
#
# In production, DJANGO_SETTINGS_MODULE is set to 'config.settings.prod'
# via docker-compose.yml or the deployment environment.
# ─────────────────────────────────────────────────────────────────────────────

import os

# Only import dev settings if no explicit settings module is specified.
# This prevents double-import when DJANGO_SETTINGS_MODULE is already set.
_settings_module = os.environ.get('DJANGO_SETTINGS_MODULE', '')

if _settings_module in ('', 'config.settings'):
    # No explicit module set — default to development settings.
    from .dev import *  # noqa: F401,F403
