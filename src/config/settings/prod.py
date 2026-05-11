"""
Production settings for EduSuite IMS.
─────────────────────────────────────────────────────────────────────────────
These settings enforce security hardening, performance optimization,
and compliance requirements suitable for a public-facing SaaS platform.

ACTIVATION:
  Set the environment variable:
    DJANGO_SETTINGS_MODULE=config.settings.prod

  This is automatically set in docker-compose.yml for the web service.

REQUIREMENTS:
  - All .env variables must be populated (no insecure defaults).
  - PostgreSQL database must be running and accessible.
  - Redis must be running for caching and Celery.
  - A reverse proxy (Nginx/Caddy) should terminate TLS in front of Gunicorn.

SECURITY CHECKLIST (OWASP TOP 10 coverage):
  ✓ A01 — Broken Access Control → Tenant isolation middleware
  ✓ A02 — Cryptographic Failures → Fernet field encryption, HSTS, secure cookies
  ✓ A03 — Injection → Django ORM parameterized queries (framework default)
  ✓ A04 — Insecure Design → Rate limiting, input validation
  ✓ A05 — Security Misconfiguration → This file (no DEBUG, strict headers)
  ✓ A06 — Vulnerable Components → requirements.txt pinned versions
  ✓ A07 — Auth Failures → Password validators, JWT expiry, session timeout
  ✓ A08 — Data Integrity → CSRF protection, HMAC webhook verification
  ✓ A09 — Logging Failures → Structured logging with rotation
  ✓ A10 — SSRF → CORS restrictions, ALLOWED_HOSTS enforcement
─────────────────────────────────────────────────────────────────────────────
"""

from .base import *  # noqa: F401,F403 — import all base settings

# ═══════════════════════════════════════════════════════════════════════════
# CORE SECURITY
# ═══════════════════════════════════════════════════════════════════════════

# DEBUG is ALWAYS False in production.
# RISK: DEBUG=True exposes full stack traces, settings, SQL queries,
#       installed packages, and file paths to any visitor.
DEBUG = False

# RISK: Empty ALLOWED_HOSTS + DEBUG=False = Django serves 400 Bad Request.
#       Wildcard ['*'] = HTTP Host header attacks (cache poisoning, phishing).
# MITIGATION: Explicitly list production domains in .env.
ALLOWED_HOSTS = env.list('ALLOWED_HOSTS')

# ═══════════════════════════════════════════════════════════════════════════
# DATABASE — PostgreSQL (Production)
# ═══════════════════════════════════════════════════════════════════════════
# WHY PostgreSQL: ACID compliance, concurrent access, row-level security,
#                 full-text search, and horizontal scaling support.
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': env('DB_NAME'),
        'USER': env('DB_USER'),
        'PASSWORD': env('DB_PASSWORD'),
        'HOST': env('DB_HOST', default='db'),       # Docker service name
        'PORT': env('DB_PORT', default='5432'),
        'OPTIONS': {
            'connect_timeout': 10,                    # Fail fast on network issues
        },
        'CONN_MAX_AGE': 600,  # WHY: Reuse DB connections for 10 minutes to reduce overhead.
    }
}

# ═══════════════════════════════════════════════════════════════════════════
# HTTPS / TLS ENFORCEMENT
# ═══════════════════════════════════════════════════════════════════════════

# RISK: Without SSL redirect, users can accidentally submit credentials
#       over plain HTTP, exposing them to network sniffers.
# NOTE: Set to False if TLS is terminated at the reverse proxy (Nginx/Caddy)
#       and the proxy sets X-Forwarded-Proto. Enable via .env when ready.
SECURE_SSL_REDIRECT = env.bool('SECURE_SSL_REDIRECT', default=False)

# WHY: When behind a reverse proxy (Nginx, Caddy, AWS ALB), Django can't
#      see the original protocol. This header tells Django the client used HTTPS.
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# ═══════════════════════════════════════════════════════════════════════════
# HTTP STRICT TRANSPORT SECURITY (HSTS)
# ═══════════════════════════════════════════════════════════════════════════
# RISK: Without HSTS, a man-in-the-middle can downgrade HTTPS to HTTP on
#       the first visit (sslstrip attack).
# MITIGATION: After the first HTTPS visit, the browser refuses HTTP for 1 year.
# WARNING: Once HSTS is enabled, HTTP access is permanently blocked by browsers.
#          Only enable after confirming HTTPS works correctly.
SECURE_HSTS_SECONDS = env.int('SECURE_HSTS_SECONDS', default=31536000)  # 1 year
SECURE_HSTS_INCLUDE_SUBDOMAINS = True    # WHY: Covers api.domain.com, cdn.domain.com, etc.
SECURE_HSTS_PRELOAD = True               # WHY: Submittable to browser HSTS preload lists.

# ═══════════════════════════════════════════════════════════════════════════
# COOKIE SECURITY
# ═══════════════════════════════════════════════════════════════════════════

# RISK: Session cookies sent over HTTP can be intercepted by network attackers.
SESSION_COOKIE_SECURE = True             # WHY: Cookie only transmitted over HTTPS.
SESSION_COOKIE_HTTPONLY = True            # WHY: Prevents JavaScript access (XSS mitigation).
SESSION_COOKIE_SAMESITE = 'Lax'          # WHY: Blocks cross-site request cookie attachment.

# RISK: CSRF token sent over HTTP can be intercepted, enabling CSRF attacks.
CSRF_COOKIE_SECURE = True                # WHY: CSRF cookie only transmitted over HTTPS.
CSRF_COOKIE_HTTPONLY = True              # WHY: Prevents JavaScript access to CSRF token.

# ═══════════════════════════════════════════════════════════════════════════
# CSRF TRUSTED ORIGINS (Production)
# ═══════════════════════════════════════════════════════════════════════════
# WHY: In production, Django 4.x requires explicit scheme+domain for CSRF checks.
CSRF_TRUSTED_ORIGINS = env.list('CSRF_TRUSTED_ORIGINS', default=[])

# ═══════════════════════════════════════════════════════════════════════════
# CORS (Production)
# ═══════════════════════════════════════════════════════════════════════════
# WHY: Only allow API calls from known frontend domains.
CORS_ALLOW_ALL_ORIGINS = False
CORS_ALLOWED_ORIGINS = env.list('CORS_ALLOWED_ORIGINS', default=[])

# ═══════════════════════════════════════════════════════════════════════════
# ADDITIONAL SECURITY HEADERS
# ═══════════════════════════════════════════════════════════════════════════
SECURE_BROWSER_XSS_FILTER = True         # WHY: Legacy XSS protection for older browsers.
SECURE_CONTENT_TYPE_NOSNIFF = True       # WHY: Prevents MIME-type sniffing attacks.
X_FRAME_OPTIONS = 'DENY'                 # WHY: Prevents clickjacking via iframe embedding.
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'  # WHY: Limits Referer header leakage.

# ═══════════════════════════════════════════════════════════════════════════
# STATIC FILES (Production)
# ═══════════════════════════════════════════════════════════════════════════
# WHY: In production, `collectstatic` gathers all static files into STATIC_ROOT.
#      Nginx/Caddy serves them directly, bypassing Django for performance.
STATIC_ROOT = BASE_DIR / 'staticfiles'

# ═══════════════════════════════════════════════════════════════════════════
# EMAIL (Production — SMTP)
# ═══════════════════════════════════════════════════════════════════════════
# WHY: Production uses real SMTP to send password resets and notifications.
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'

# ═══════════════════════════════════════════════════════════════════════════
# LOGGING (Production — Structured JSON for log aggregation)
# ═══════════════════════════════════════════════════════════════════════════
# WHY: In production, logs are consumed by monitoring tools (ELK, CloudWatch,
#      Datadog). JSON format enables structured queries and alerting.

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,

    'formatters': {
        'json': {
            'format': '{{"level":"{levelname}","time":"{asctime}","module":"{name}","pid":{process:d},"msg":"{message}"}}',
            'style': '{',
            'datefmt': '%Y-%m-%dT%H:%M:%S',
        },
        'verbose': {
            'format': '[{asctime}] {levelname} {name} (PID:{process:d}) {message}',
            'style': '{',
            'datefmt': '%Y-%m-%d %H:%M:%S',
        },
    },

    'handlers': {
        # Console handler — captured by Docker/systemd for log aggregation
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'json',
            'level': 'INFO',
        },
        # Error-only file — for quick incident triage on the server
        'error_file': {
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': str(LOGS_DIR / 'errors.log'),
            'maxBytes': 10 * 1024 * 1024,  # 10 MB
            'backupCount': 10,
            'formatter': 'verbose',
            'level': 'ERROR',
            'encoding': 'utf-8',
        },
        # Security log — auth failures, CSRF violations
        'security_file': {
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': str(LOGS_DIR / 'security.log'),
            'maxBytes': 10 * 1024 * 1024,
            'backupCount': 10,
            'formatter': 'verbose',
            'level': 'WARNING',
            'encoding': 'utf-8',
        },
    },

    'loggers': {
        'django': {
            'handlers': ['console', 'error_file'],
            'level': 'WARNING',
            'propagate': True,
        },
        'django.request': {
            'handlers': ['console', 'error_file'],
            'level': 'ERROR',
            'propagate': False,
        },
        'django.security': {
            'handlers': ['console', 'security_file'],
            'level': 'WARNING',
            'propagate': False,
        },
        'core': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': False,
        },
        'accounts': {
            'handlers': ['console', 'security_file'],
            'level': 'INFO',
            'propagate': False,
        },
        'finance': {
            'handlers': ['console', 'error_file'],
            'level': 'INFO',
            'propagate': False,
        },
    },

    # Root logger — catches anything not handled by specific loggers
    'root': {
        'handlers': ['console'],
        'level': 'INFO',
    },
}

# ═══════════════════════════════════════════════════════════════════════════
# SENTRY (Error Monitoring & Performance)
# ═══════════════════════════════════════════════════════════════════════════
SENTRY_DSN = env('SENTRY_DSN', default='')
if SENTRY_DSN:
    import sentry_sdk
    from sentry_sdk.integrations.django import DjangoIntegration
    from sentry_sdk.integrations.celery import CeleryIntegration
    from sentry_sdk.integrations.redis import RedisIntegration

    sentry_sdk.init(
        dsn=SENTRY_DSN,
        integrations=[
            DjangoIntegration(),
            CeleryIntegration(),
            RedisIntegration(),
        ],
        # PERFORMANCE MONITORING
        traces_sample_rate=env.float('SENTRY_TRACES_SAMPLE_RATE', default=0.1),
        # PROFILING
        profiles_sample_rate=env.float('SENTRY_PROFILES_SAMPLE_RATE', default=0.1),
        
        send_default_pii=False,
        environment=env('ENVIRONMENT', default='production'),
        release=env('RELEASE_VERSION', default='1.0.0'),
    )

# ═══════════════════════════════════════════════════════════════════════════
# LOGGING (Enhanced for Production)
# ═══════════════════════════════════════════════════════════════════════════

# Custom filter to mask sensitive data in logs
import logging
class SensitiveDataFilter(logging.Filter):
    def filter(self, record):
        sensitive_keys = ['password', 'secret', 'token', 'key', 'razorpay_key_id', 'razorpay_key_secret']
        msg = str(record.msg)
        for key in sensitive_keys:
            if key in msg:
                import re
                msg = re.sub(f'"{key}":\s*"[^"]+"', f'"{key}": "********"', msg)
        record.msg = msg
        return True

LOGGING['filters'] = {
    'mask_sensitive_data': {
        '()': SensitiveDataFilter,
    }
}

LOGGING['handlers']['console']['filters'] = ['mask_sensitive_data']
LOGGING['handlers']['error_file']['filters'] = ['mask_sensitive_data']
