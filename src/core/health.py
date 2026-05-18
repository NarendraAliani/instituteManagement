from django.http import JsonResponse
from django.db import connection
from django_redis import get_redis_connection
from celery import current_app
import logging
from core.config_governance import check_env_governance

logger = logging.getLogger(__name__)

def check_database():
    try:
        connection.ensure_connection()
        return "up"
    except Exception as e:
        logger.error(f"DB Health Check Failed: {str(e)}")
        return f"down: {str(e)}"

def check_redis():
    try:
        get_redis_connection("default").ping()
        return "up"
    except Exception as e:
        logger.error(f"Redis Health Check Failed: {str(e)}")
        return f"down: {str(e)}"

def check_celery():
    try:
        inspector = current_app.control.inspect()
        active = inspector.active()
        return len(active) if active else 0
    except Exception as e:
        logger.error(f"Celery Health Check Failed: {str(e)}")
        return "unknown"

def check_rls_isolation(user):
    """
    Verifies if RLS session context is correctly applied to the current connection.
    """
    if connection.vendor != 'postgresql':
        return "not_applicable_sqlite"
        
    try:
        with connection.cursor() as cursor:
            cursor.execute("SHOW app.current_institute;")
            setting = cursor.fetchone()[0]
            return "active" if setting else "inactive"
    except Exception as e:
        return f"error: {str(e)}"

def health_check(request):
    """
    Consolidated health check for Monitoring (uptime, dependencies).
    """
    gov = check_env_governance()
    db_status = check_database()
    redis_status = check_redis()
    celery_status = check_celery()
    
    health = {
        'status': 'healthy' if db_status == 'up' and redis_status == 'up' else 'unhealthy',
        'database': db_status,
        'redis': redis_status,
        'celery_workers': celery_status,
        'env_profile': gov.profile,
        'env_schema_version': gov.schema_version,
        'version': '1.0.0-production'
    }

    status_code = 200 if health['status'] == 'healthy' else 503
    return JsonResponse(health, status=status_code)


def readiness_check(request):
    """
    Readiness probe: strict dependency checks for orchestration (K8s, uptime monitors).
    """
    db_status = check_database()
    redis_status = check_redis()
    ok = db_status == "up" and redis_status == "up"
    return JsonResponse(
        {"ready": ok, "database": db_status, "redis": redis_status},
        status=200 if ok else 503,
    )


def liveness_check(request):
    """
    Liveness probe: app process is responsive.
    """
    return JsonResponse({"alive": True}, status=200)
