"""
Development settings for EduSuite IMS.
─────────────────────────────────────────────────────────────────────────────
Optimized for local development on developer machines.

USAGE:
  This is the DEFAULT settings module loaded by config/settings/__init__.py.
  No environment variable is needed to activate it.

  Alternatively, set:
    DJANGO_SETTINGS_MODULE=config.settings.dev

SECURITY NOTES:
  - DEBUG=True is intentional — enables detailed error pages & the debug toolbar.
  - ALLOWED_HOSTS=['*'] is safe ONLY on private networks (localhost).
  - Console email backend prevents accidental emails to real users.
  - All security hardening (HSTS, SSL redirect) is disabled for HTTP development.
─────────────────────────────────────────────────────────────────────────────
"""

from .base import *  # noqa: F401,F403 — import all base settings

# ─── Debug Mode ──────────────────────────────────────────────────────────────
# WHY: Enables detailed error pages, template debug info, and Django Debug Toolbar.
DEBUG = True

# ─── Host Validation ────────────────────────────────────────────────────────
# WHY: Allow connections from any host during local development.
# RISK: This is NEVER acceptable in production — prod.py enforces strict hosts.
ALLOWED_HOSTS = ['*']

# ─── CSRF Trusted Origins (Development) ─────────────────────────────────────
# WHY: Allow form submissions from all common dev server addresses.
CSRF_TRUSTED_ORIGINS = [
    'http://127.0.0.1:8000',
    'http://localhost:8000',
    'http://127.0.0.1:8080',
    'http://localhost:8080',
    # ngrok (public dev tunnels)
    'https://*.ngrok-free.dev',
    'https://*.ngrok.io',
]

# ─── Cookie Security (Development) ──────────────────────────────────────────
# WHY: Development servers run on HTTP (no TLS), so secure cookies would
#      prevent login entirely. These are overridden in prod.py.
CSRF_COOKIE_SECURE = False
CSRF_COOKIE_HTTPONLY = False
SESSION_COOKIE_SECURE = False

# ─── SSL Redirect (Disabled for Development) ────────────────────────────────
# WHY: Local dev servers don't have TLS certificates.
SECURE_SSL_REDIRECT = False

# ─── HSTS (Disabled for Development) ────────────────────────────────────────
# WHY: HSTS tells browsers to ONLY use HTTPS. Once set, it cannot be easily
#      undone. This must NEVER be enabled on localhost.
SECURE_HSTS_SECONDS = 0

# ─── Email Backend (Console) ────────────────────────────────────────────────
# WHY: Prints all outgoing emails to the terminal instead of sending them.
# BENEFIT: Developers can verify email content without SMTP configuration.
EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'

# ─── Database (SQLite — inherited from base.py) ─────────────────────────────
# No override needed. SQLite requires zero configuration for local development.
# The database file lives at src/db.sqlite3.

# ─── CORS (Permissive for Development) ──────────────────────────────────────
# WHY: Frontend dev servers (React, Vue, etc.) may run on different ports.
CORS_ALLOW_ALL_ORIGINS = True

# ─── Logging Level Override ─────────────────────────────────────────────────
# WHY: Show more verbose output during development for easier debugging.
LOGGING['loggers']['django']['level'] = 'INFO'
LOGGING['loggers']['core']['level'] = 'DEBUG'
