import threading
from contextlib import contextmanager
from django.db import connection

_thread_locals = threading.local()

def set_current_institute(institute):
    _thread_locals.institute = institute

def get_current_institute():
    return getattr(_thread_locals, 'institute', None)

def set_tenant_bypass(bypass: bool):
    _thread_locals.bypass_tenant = bypass

def get_tenant_bypass():
    return getattr(_thread_locals, 'bypass_tenant', False)


def set_db_tenant_context(*, is_superadmin=False, institute_id=None):
    """
    Set PostgreSQL RLS context for the current transaction.
    Uses SET LOCAL so values are automatically scoped to transaction lifetime.
    """
    if connection.vendor != 'postgresql':
        return

    with connection.cursor() as cursor:
        if is_superadmin:
            cursor.execute("SET LOCAL app.is_superadmin = 'true';")
            cursor.execute("SET LOCAL app.current_institute = '';")
        elif institute_id:
            cursor.execute("SET LOCAL app.is_superadmin = 'false';")
            cursor.execute("SET LOCAL app.current_institute = %s;", [str(institute_id)])
        else:
            cursor.execute("SET LOCAL app.is_superadmin = 'false';")
            cursor.execute("SET LOCAL app.current_institute = '';")


@contextmanager
def tenant_db_context(*, is_superadmin=False, institute_id=None):
    """
    Context manager for background tasks/commands to apply tenant RLS context safely.
    """
    set_db_tenant_context(is_superadmin=is_superadmin, institute_id=institute_id)
    try:
        yield
    finally:
        # SET LOCAL is transaction-scoped and auto-clears on transaction end.
        pass
