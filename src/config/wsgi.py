"""
WSGI config for config project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/4.2/howto/deployment/wsgi/
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

if os.environ.get("IMS_SKIP_ENV_VALIDATION", "").strip().lower() not in {"1", "true", "yes", "on"}:
    # Fail fast on obvious misconfig (especially in Docker/prod).
    from core.env_validation import raise_if_invalid

    # Strict in production-like settings; dev bootstrap makes this safe locally too.
    raise_if_invalid(strict=True)

application = get_wsgi_application()
