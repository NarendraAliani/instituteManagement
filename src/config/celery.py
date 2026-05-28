import os
from celery import Celery, Task
from celery.schedules import crontab
from django.db import connection, transaction
from core.tenant import tenant_db_context
from core.trace import set_correlation_id

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings.prod')

app = Celery('ims')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()

app.conf.beat_schedule = {
    "daily-db-backup": {
        "task": "core.tasks.backup.backup_database",
        "schedule": crontab(hour=2, minute=0),
    },
    "cleanup-backups": {
        "task": "core.tasks.backup.cleanup_old_backups",
        "schedule": crontab(hour=3, minute=0),
    },
    "update-global-metrics": {
        "task": "core.tasks.metrics.update_global_metrics",
        "schedule": crontab(minute='*/5'),
    },
    "daily-metrics-snapshot": {
        "task": "core.tasks.metrics.generate_daily_metrics",
        "schedule": crontab(hour=23, minute=55),
    },
    # ── Payment reconciliation ────────────────────────────────────────────
    # Recovers PENDING payments whose webhook was missed or delayed.
    # Runs every 30 minutes; only touches payments older than 1 hour.
    "reconcile-stale-payments": {
        "task": "finance.tasks.reconcile_stale_payments",
        "schedule": crontab(minute="*/30"),
    },
    # Archives very old PENDING orders (>7 days) to keep the reconciler
    # query fast. Runs once daily at 04:00.
    "cleanup-expired-orders": {
        "task": "finance.tasks.cleanup_expired_orders",
        "schedule": crontab(hour=4, minute=0),
    },
}

class TenantAwareTask(Task):
    """
    Custom Celery Base Task that automatically injects the PostgreSQL
    RLS session variables into the worker's database connection.
    """
    def __call__(self, *args, **kwargs):
        correlation_id = kwargs.get("correlation_id")
        if correlation_id:
            set_correlation_id(str(correlation_id))
        # Extract tenant context passed via kwargs (e.g., institute_id=..., is_superadmin=...)
        institute_id = kwargs.get('institute_id')
        is_superadmin = kwargs.get('is_superadmin', False)

        # STRICT MODE: Fail fast if context is missing to prevent silent data leaks
        if not institute_id and not is_superadmin:
            raise Exception("Tenant context missing in Celery task (no institute_id or is_superadmin)")

        if connection.vendor == 'postgresql':
            with transaction.atomic():
                with tenant_db_context(is_superadmin=is_superadmin, institute_id=institute_id):
                    try:
                        return super().__call__(*args, **kwargs)
                    finally:
                        set_correlation_id(None)

        try:
            return super().__call__(*args, **kwargs)
        finally:
            set_correlation_id(None)
