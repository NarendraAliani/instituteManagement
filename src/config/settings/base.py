"""
Django base settings for EduSuite IMS project.
─────────────────────────────────────────────────────────────────────────────
Shared settings across ALL environments (dev, staging, prod).
Environment-specific overrides live in dev.py / prod.py.

SECURITY PRINCIPLE: No secret value is ever hardcoded in this file.
All sensitive configuration is read from environment variables via
django-environ. If a variable is missing, the application will fail
loudly at startup rather than silently running with insecure defaults.
─────────────────────────────────────────────────────────────────────────────
"""

import environ
from pathlib import Path
from datetime import timedelta

# ─── Path Configuration ─────────────────────────────────────────────────────
# BASE_DIR points to the `src/` directory (three levels up from this file).
# This is the Django project root where manage.py lives.
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# ─── Environment Variable Loading ───────────────────────────────────────────
# django-environ reads values from the .env file and os.environ.
# We declare type-cast defaults here; actual values come from .env.
env = environ.Env(
    # SECURITY: DEBUG defaults to False — production-safe if .env is missing.
    DEBUG=(bool, False),
    ALLOWED_HOSTS=(list, []),
)

# Read .env file from project root (one level above src/)
# WHY: Keeps secrets outside the Django source tree, preventing accidental
#      inclusion in Docker layers or git commits.
ENV_FILE = BASE_DIR.parent / '.env'
if ENV_FILE.exists():
    environ.Env.read_env(str(ENV_FILE))

# ─── Core Security ──────────────────────────────────────────────────────────
# RISK: A leaked SECRET_KEY allows session hijacking, CSRF bypass, and
#       password reset token forgery. Never commit this value to git.
# MITIGATION: No default value — app crashes if SECRET_KEY is not set.
SECRET_KEY = env('SECRET_KEY')

# RISK: DEBUG=True in production exposes stack traces, SQL queries, and
#       installed app paths to attackers.
# MITIGATION: Defaults to False; only dev.py overrides this to True.
DEBUG = env('DEBUG')

# RISK: An empty or wildcard ALLOWED_HOSTS permits HTTP Host header attacks,
#       enabling cache poisoning and password reset phishing.
# MITIGATION: Defaults to empty list; dev.py explicitly allows ['*'].
ALLOWED_HOSTS = env('ALLOWED_HOSTS')

# Optional global Razorpay fallbacks (institute-level keys are stored in DB).
# These are intentionally optional to keep local dev friction low.
RAZORPAY_KEY_ID = env("RAZORPAY_KEY_ID", default="")
RAZORPAY_KEY_SECRET = env("RAZORPAY_KEY_SECRET", default="")
RAZORPAY_WEBHOOK_SECRET = env("RAZORPAY_WEBHOOK_SECRET", default="")

# ─── CSRF Protection ────────────────────────────────────────────────────────
# WHY: Django checks the Origin/Referer header against this list for POST
#      requests. Without proper entries, legitimate form submissions fail.
# NOTE: dev.py extends this list for local development; prod.py sets the
#       production domain(s).
CSRF_TRUSTED_ORIGINS = env.list(
    'CSRF_TRUSTED_ORIGINS',
    default=[
        'http://127.0.0.1:8000',
        'http://localhost:8000',
        'http://127.0.0.1:8080',
        'http://localhost:8080',
    ]
)

# ─── Application Definition ─────────────────────────────────────────────────
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Third-party
    'rest_framework',
    'corsheaders',

    # Custom Apps — order matters for migration dependencies
    'core',
    'institutes',
    'accounts',
    'academics',
    'students',
    'finance',
    'public',
    'communications',
    'promotions',
]

# ─── Middleware Stack ────────────────────────────────────────────────────────
# ORDER MATTERS: SecurityMiddleware must be first, CORS before CommonMiddleware.
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',      # Security headers (HSTS, etc.)
    'django.contrib.sessions.middleware.SessionMiddleware',
    'corsheaders.middleware.CorsMiddleware',               # CORS headers before CommonMiddleware
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',           # CSRF token verification
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',  # X-Frame-Options header
    'core.security_headers.SecurityHeadersMiddleware',     # CSP, Permissions-Policy, X-XSS-Protection
    'core.middleware.CorrelationIdMiddleware',               # Correlation IDs + tracing
    'core.middleware.InstituteActiveMiddleware',            # Block suspended institutes
    'core.middleware.TenantMiddleware',                     # Multi-tenant data isolation
    'core.middleware.DemoModeMiddleware',                   # Read-only demo sandbox
    'core.middleware.TrialAccessMiddleware',                # Trial expiry enforcement
    'core.middleware.SaaSAnalyticsMiddleware',              # Usage event tracking
    'core.middleware.AuditLogMiddleware',                   # Audit trail for data changes
]

ROOT_URLCONF = 'config.urls'

# ─── Template Configuration ─────────────────────────────────────────────────
TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'core.context_processors.notification_counts',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

# ─── Database ────────────────────────────────────────────────────────────────
# Default: SQLite for local development. Overridden in prod.py for PostgreSQL.
# WHY SQLite default: Zero-config for new developers running setup.bat.
_DATABASE_URL = env("DATABASE_URL", default="")
if _DATABASE_URL:
    # CI / production: parse a postgres://... URL.
    DATABASES = {"default": env.db_url("DATABASE_URL")}
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

# ─── Password Validation ────────────────────────────────────────────────────
# WHY: Enforces password complexity rules to prevent brute-force attacks.
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# ─── Internationalization ───────────────────────────────────────────────────
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Kolkata'
USE_I18N = True
USE_TZ = True  # WHY: Prevents timezone-related data corruption in multi-region deployments.

# ─── Static & Media Files ───────────────────────────────────────────────────
# STATIC_URL must start with '/' for absolute path resolution from any URL depth.
STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# ─── Primary Key ─────────────────────────────────────────────────────────────
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ─── Custom User Model ──────────────────────────────────────────────────────
AUTH_USER_MODEL = 'accounts.User'

# ─── Authentication Redirects ───────────────────────────────────────────────
LOGIN_REDIRECT_URL = 'dashboard'
LOGIN_URL = 'login'
LOGOUT_REDIRECT_URL = 'login'

# ─── Security Headers (applied by SecurityMiddleware) ────────────────────────
# These are baseline headers. prod.py enables stricter values (HSTS, SSL redirect).
SECURE_BROWSER_XSS_FILTER = True       # WHY: Instructs browsers to block reflected XSS.
SECURE_CONTENT_TYPE_NOSNIFF = True      # WHY: Prevents MIME-type sniffing attacks.
X_FRAME_OPTIONS = 'DENY'                # WHY: Prevents clickjacking by blocking iframe embedding.

# ─── Session Security ───────────────────────────────────────────────────────
# WHY: Session fixation and hijacking are top OWASP risks for SaaS platforms.
SESSION_COOKIE_AGE = 86400              # 24 hours — balances security and usability.
SESSION_COOKIE_HTTPONLY = True           # WHY: Prevents JavaScript access to session cookie.
SESSION_EXPIRE_AT_BROWSER_CLOSE = False # WHY: Users stay logged in for the session duration.
SESSION_COOKIE_SAMESITE = 'Lax'         # WHY: Protects against CSRF via cross-site requests.

# ─── Field-Level Encryption ─────────────────────────────────────────────────
# RISK: Sensitive fields (API keys, tokens) stored in plaintext in the DB
#       are exposed if the database is compromised.
# MITIGATION: Fernet symmetric encryption at the field level.
FERNET_KEYS = [env('FIELD_ENCRYPTION_KEY')]

# django-cryptography supports multiple keys for rotation:
# first key is used for new writes; remaining keys are attempted for decrypt.
# Populate `FIELD_ENCRYPTION_LEGACY_KEYS` temporarily (comma-separated) to read
# previously-encrypted rows, then re-encrypt and remove.
for _k in env.list('FIELD_ENCRYPTION_LEGACY_KEYS', default=[]):
    _k = (_k or "").strip()
    if _k:
        FERNET_KEYS.append(_k)

# ─── Django REST Framework ──────────────────────────────────────────────────
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
        'rest_framework.authentication.SessionAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
    'DEFAULT_PAGINATION_CLASS': 'core.pagination.StandardPagination',
    'PAGE_SIZE': 20,
    'DEFAULT_FILTER_BACKENDS': [
        'django_filters.rest_framework.DjangoFilterBackend',
        'rest_framework.filters.SearchFilter',
        'rest_framework.filters.OrderingFilter',
    ],
    # WHY: Rate limiting prevents API abuse (credential stuffing, data scraping).
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.UserRateThrottle',
        'rest_framework.throttling.AnonRateThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {
        'user': '1000/day',
        'anon': '100/day',
        'burst': '50/min',
    },
    # WHY: Prevents exception details from leaking in production API responses.
    'EXCEPTION_HANDLER': 'rest_framework.views.exception_handler',
}

# ─── JWT Configuration ──────────────────────────────────────────────────────
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=60),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=1),
    'AUTH_HEADER_TYPES': ('Bearer',),
}

# ─── Caching (Redis) ────────────────────────────────────────────────────────
# WHY: Redis-backed caching improves response times and enables rate limiting.
# Falls back to local memory cache if Redis is unavailable (dev environments).
CACHES = {
    'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': env('REDIS_URL', default='redis://127.0.0.1:6379/1'),
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
        },
    }
}

# ─── CORS ────────────────────────────────────────────────────────────────────
# WHY: Restricts which external domains can make API requests.
# RISK: CORS_ALLOW_ALL_ORIGINS=True allows any website to read API responses.
CORS_ALLOW_ALL_ORIGINS = False
CORS_ALLOWED_ORIGINS = env.list('CORS_ALLOWED_ORIGINS', default=[])

# ─── Email Configuration ────────────────────────────────────────────────────
# WHY: Email is used for password resets, notifications, and admin alerts.
# All credentials are read from .env to avoid hardcoding.
EMAIL_BACKEND = env(
    'EMAIL_BACKEND',
    default='django.core.mail.backends.console.EmailBackend'  # Safe default: prints to console
)
EMAIL_HOST = env('EMAIL_HOST', default='smtp.gmail.com')
EMAIL_PORT = env.int('EMAIL_PORT', default=587)
EMAIL_HOST_USER = env('EMAIL_HOST_USER', default='')
EMAIL_HOST_PASSWORD = env('EMAIL_HOST_PASSWORD', default='')
EMAIL_USE_TLS = env.bool('EMAIL_USE_TLS', default=True)
DEFAULT_FROM_EMAIL = env('DEFAULT_FROM_EMAIL', default='EduSuite IMS <noreply@edusuite.io>')

# ─── Telegram Notification Settings ─────────────────────────────────────────
# NOTE: Per-institute Telegram tokens are stored in the Institute model.
# This global fallback token is used ONLY for system-level admin alerts.
TELEGRAM_BOT_TOKEN = env('TELEGRAM_BOT_TOKEN', default='')

# ─── Logging Configuration ──────────────────────────────────────────────────
# WHY: Centralized logging is critical for debugging, incident response,
#      and compliance auditing in a multi-tenant SaaS platform.
#
# ARCHITECTURE:
#   - Console handler:  Always active (visible in dev terminal and Docker logs)
#   - File handler:     Rotating file at logs/ims.log (general application logs)
#   - Error handler:    Rotating file at logs/errors.log (ERROR+ only, for alerts)
#   - Security handler: Rotating file at logs/security.log (auth, CSRF, permission events)
#
# ROTATION: Each file rotates at 5 MB, keeping 5 backups (≈25 MB per log type).

# Ensure the logs directory exists at startup
LOGS_DIR = BASE_DIR / 'logs'
LOGS_DIR.mkdir(exist_ok=True)

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'filters': {
        'redact_secrets': {
            '()': 'core.logging_filters.SecretRedactionFilter',
        },
        'correlation_id': {
            '()': 'core.logging_filters.CorrelationIdFilter',
        },
    },

    # ── Formatters ───────────────────────────────────────────────────────
    'formatters': {
        'verbose': {
            # Full context for file logs: timestamp, level, module, PID, thread
            'format': '[{asctime}] {levelname} {name} (PID:{process:d}) [cid:{correlation_id}] {message}',
            'style': '{',
            'datefmt': '%Y-%m-%d %H:%M:%S',
        },
        'simple': {
            # Compact format for console output during development
            'format': '{levelname} {asctime} [{name}] [cid:{correlation_id}] {message}',
            'style': '{',
            'datefmt': '%H:%M:%S',
        },
    },

    # ── Handlers ─────────────────────────────────────────────────────────
    'handlers': {
        # Console: always-on, simple format
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'simple',
            'level': 'DEBUG',
            'filters': ['redact_secrets', 'correlation_id'],
        },

        # General application log — rotates at 5 MB, keeps 5 backups
        'file': {
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': str(LOGS_DIR / 'ims.log'),
            'maxBytes': 5 * 1024 * 1024,  # 5 MB
            'backupCount': 5,
            'formatter': 'verbose',
            'level': 'INFO',
            'encoding': 'utf-8',
            'filters': ['redact_secrets', 'correlation_id'],
        },

        # Error-only log — fast triage during incidents
        'error_file': {
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': str(LOGS_DIR / 'errors.log'),
            'maxBytes': 5 * 1024 * 1024,  # 5 MB
            'backupCount': 5,
            'formatter': 'verbose',
            'level': 'ERROR',
            'encoding': 'utf-8',
            'filters': ['redact_secrets', 'correlation_id'],
        },

        # Security-specific log — auth failures, CSRF violations, permission denials
        'security_file': {
            'class': 'logging.handlers.RotatingFileHandler',
            'filename': str(LOGS_DIR / 'security.log'),
            'maxBytes': 5 * 1024 * 1024,  # 5 MB
            'backupCount': 5,
            'formatter': 'verbose',
            'level': 'WARNING',
            'encoding': 'utf-8',
            'filters': ['redact_secrets', 'correlation_id'],
        },
    },

    # ── Loggers ──────────────────────────────────────────────────────────
    'loggers': {
        # Django core — captures ORM, template, and request lifecycle warnings
        'django': {
            'handlers': ['console', 'file', 'error_file'],
            'level': 'WARNING',
            'propagate': True,
        },
        # Django request logger — captures 4xx/5xx HTTP errors with full context
        'django.request': {
            'handlers': ['console', 'file', 'error_file'],
            'level': 'WARNING',
            'propagate': False,
        },
        # Security events — CSRF failures, suspicious session activity
        'django.security': {
            'handlers': ['console', 'security_file'],
            'level': 'WARNING',
            'propagate': False,
        },
        # Application core module — business logic logging
        'core': {
            'handlers': ['console', 'file'],
            'level': 'INFO',
            'propagate': False,
        },
        # Authentication module — login/logout/permission events
        'accounts': {
            'handlers': ['console', 'security_file'],
            'level': 'INFO',
            'propagate': False,
        },
        # Institute module — tenant lifecycle events
        'institutes': {
            'handlers': ['console', 'file'],
            'level': 'INFO',
            'propagate': False,
        },
        # Finance module — payment and billing events
        'finance': {
            'handlers': ['console', 'file', 'error_file'],
            'level': 'INFO',
            'propagate': False,
        },
    },
}
