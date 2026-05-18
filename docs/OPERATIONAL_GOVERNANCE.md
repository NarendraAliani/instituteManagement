# Operational Governance (Config, CI, Diagnostics)

## Environment profiles
Set `IMS_ENV_PROFILE`:
- `local`: SQLite dev runner (`setup.bat`, `setup.sh`, `dev.ps1`, `dev.sh`)
- `docker`: docker-compose stack
- `staging`: staging deployment
- `production`: production deployment

## Env schema versioning
- `IMS_ENV_SCHEMA_VERSION=2` is required by the config governance checker.
- If the version mismatches, startup validation and `check_system` will warn/error.

## Diagnostics
- SuperAdmin dashboard: `/diagnostics.html`
- JSON diagnostics: `/diagnostics.json`
- Health endpoints:
  - `/health/` (dependency summary)
  - `/health/readyz` (readiness)
  - `/health/livez` (liveness)

## CI enforcement
GitHub Actions workflow runs:
- `python src/manage.py check_system --strict --no-celery`
- `python src/manage.py makemigrations --check --dry-run`
- `pytest`

## Safe logging
- All log handlers apply secret redaction + correlation-id injection.
- Correlation ID is returned as `X-Correlation-Id` / `X-Request-Id`.

