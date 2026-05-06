import time
from django.db import connection, transaction
from django.core.cache import cache
from celery.app.control import Inspect

def check_database():
    start = time.time()
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1;")
        latency = round((time.time() - start) * 1000, 2)
        return {"status": "ok", "latency_ms": latency}
    except Exception as e:
        return {"status": "error", "message": str(e)}

def check_redis():
    try:
        cache.set("health_check", "ok", timeout=5)
        return {"status": "ok"}
    except Exception as e:
        return {"status": "error", "message": str(e)}

def check_celery():
    try:
        i = Inspect()
        active = i.active()
        return {"status": "ok", "workers": len(active) if active else 0}
    except Exception as e:
        return {"status": "error", "message": str(e)}


def check_rls_isolation(current_user=None):
    """
    Validate that tenant context variables scope visibility to one institute.
    This is read-only and lightweight (EXISTS probes).
    """
    if connection.vendor != "postgresql":
        return {"status": "skipped", "reason": "rls_check_requires_postgresql"}

    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                institute_id = None
                if current_user and current_user.is_authenticated and not getattr(current_user, "is_superadmin", False):
                    institute = getattr(current_user, "institute", None)
                    institute_id = str(institute.id) if institute else None

                if not institute_id:
                    cursor.execute("SELECT id::text FROM institutes_institute ORDER BY created_at ASC LIMIT 1;")
                    row = cursor.fetchone()
                    institute_id = row[0] if row else None

                if not institute_id:
                    return {"status": "warning", "message": "no_institute_found_for_rls_probe"}

                cursor.execute("SET LOCAL app.is_superadmin = 'false';")
                cursor.execute("SET LOCAL app.current_institute = %s;", [institute_id])

                checks = {}
                for table_name in [
                    "students_student",
                    "students_enrollment",
                    "finance_feereceipt",
                    "core_auditlog",
                ]:
                    cursor.execute(
                        f"SELECT EXISTS(SELECT 1 FROM {table_name} WHERE institute_id::text <> %s LIMIT 1);",
                        [institute_id],
                    )
                    leakage_seen = cursor.fetchone()[0]
                    checks[table_name] = not leakage_seen

                return {
                    "status": "ok" if all(checks.values()) else "error",
                    "institute_id": institute_id,
                    "checks": checks,
                }
    except Exception as e:
        return {"status": "error", "message": str(e)}
