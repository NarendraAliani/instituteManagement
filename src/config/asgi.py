"""
ASGI config for config project.

It exposes the ASGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/4.2/howto/deployment/asgi/
"""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

if os.environ.get("IMS_SKIP_ENV_VALIDATION", "").strip().lower() not in {"1", "true", "yes", "on"}:
    from core.env_validation import raise_if_invalid

    raise_if_invalid(strict=True)

application = get_asgi_application()
