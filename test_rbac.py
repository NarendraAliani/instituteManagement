import os, sys
sys.path.insert(0, "d:\\IMS\\src")
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.dev"
os.environ["FIELD_ENCRYPTION_KEY"] = "1234567890abcdef1234567890abcdef"
os.environ["SECRET_KEY"] = "dev-secret-key-for-local-testing-only"
os.environ["DEBUG"] = "True"
os.environ["ALLOWED_HOSTS"] = "*"

import django
django.setup()
import logging; logging.disable(logging.CRITICAL)

from core.rbac import P, has_perm, ROLE_PERMISSIONS
from core.permissions import PermissionRequiredMixin, permission_required, HasPermission

class FakeUser:
    is_authenticated = True
    is_superadmin = False
    role = "STAFF"

u = FakeUser()

# Staff checks
assert has_perm(u, P.STUDENTS_VIEW) is True,  "Staff should see students"
assert has_perm(u, P.USERS_VIEW) is False,     "Staff cannot manage users"
assert has_perm(u, P.COURSES_DELETE) is False, "Staff cannot delete courses"
assert has_perm(u, P.DATA_MANAGEMENT_VIEW) is False, "Staff cannot use data management"

# Institute Admin checks
u.role = "INSTITUTE_ADMIN"
assert has_perm(u, P.USERS_VIEW) is True,           "IA can manage users"
assert has_perm(u, P.DATA_MANAGEMENT_VIEW) is True, "IA can use data management"
assert has_perm(u, P.INSTITUTES_VIEW) is False,     "IA cannot see all institutes"
assert has_perm(u, P.COURSES_DELETE) is True,       "IA can delete courses"
assert has_perm(u, P.AUDIT_LOGS_VIEW) is True,      "IA can view audit logs"

# Super admin bypass
u.is_superadmin = True
assert has_perm(u, P.INSTITUTES_VIEW) is True, "SuperAdmin bypasses all checks"
assert has_perm(u, P.SUPERADMIN_SETTINGS_VIEW) is True

# Student
u.is_superadmin = False
u.role = "STUDENT"
assert has_perm(u, P.STUDENTS_VIEW) is False,  "Student cannot manage student list"
assert has_perm(u, P.RECEIPTS_VIEW) is True,   "Student can view own receipts"
assert has_perm(u, P.FEES_ADD) is False,       "Student cannot add fees"

# Unauthenticated
u.is_authenticated = False
assert has_perm(u, P.DASHBOARD_VIEW) is False, "Unauth user gets nothing"

print("\n=== RBAC smoke tests: ALL PASSED ===")
print(f"  STAFF permissions:           {len(ROLE_PERMISSIONS['STAFF'])}")
print(f"  INSTITUTE_ADMIN permissions: {len(ROLE_PERMISSIONS['INSTITUTE_ADMIN'])}")
print(f"  STUDENT permissions:         {len(ROLE_PERMISSIONS['STUDENT'])}")
