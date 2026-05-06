# Init for Celery tasks
from .backup import backup_database, cleanup_old_backups
from .metrics import update_global_metrics, generate_daily_metrics
