"""
RBAC — Permission catalog and role→permission mapping for EduSuite IMS.

Usage:
    from core.rbac import P, has_perm

    # In a view
    if not has_perm(request.user, P.STUDENTS_ADD):
        raise PermissionDenied

    # Via mixin / decorator / DRF class — see core/permissions.py
"""

# ---------------------------------------------------------------------------
# Permission string constants
# Each constant is a dot-namespaced string: "<resource>.<action>"
# ---------------------------------------------------------------------------

class P:
    # ── Dashboard ────────────────────────────────────────────────────────
    DASHBOARD_VIEW = "dashboard.view"

    # ── Institute management (Super Admin only) ──────────────────────────
    INSTITUTES_VIEW   = "institutes.view"
    INSTITUTES_ADD    = "institutes.add"
    INSTITUTES_CHANGE = "institutes.change"
    INSTITUTES_TOGGLE = "institutes.toggle"
    APPROVE_SUBSCRIPTION = "institutes.approve_subscription"

    # ── Institute settings (own institute) ───────────────────────────────
    INSTITUTE_SETTINGS_VIEW   = "institute_settings.view"
    INSTITUTE_SETTINGS_CHANGE = "institute_settings.change"

    # ── Subscription / billing ───────────────────────────────────────────
    SUBSCRIPTION_VIEW   = "subscription.view"
    SUBSCRIPTION_CHANGE = "subscription.change"   # upgrade / downgrade

    # ── User management ──────────────────────────────────────────────────
    USERS_VIEW   = "users.view"
    USERS_ADD    = "users.add"
    USERS_CHANGE = "users.change"
    USERS_DELETE = "users.delete"

    # ── Academics — Courses ──────────────────────────────────────────────
    COURSES_VIEW   = "courses.view"
    COURSES_ADD    = "courses.add"
    COURSES_CHANGE = "courses.change"
    COURSES_DELETE = "courses.delete"

    # ── Academics — Batches ──────────────────────────────────────────────
    BATCHES_VIEW   = "batches.view"
    BATCHES_ADD    = "batches.add"
    BATCHES_CHANGE = "batches.change"
    BATCHES_DELETE = "batches.delete"

    # ── Academics — Faculty ──────────────────────────────────────────────
    FACULTY_VIEW   = "faculty.view"
    FACULTY_ADD    = "faculty.add"
    FACULTY_CHANGE = "faculty.change"
    FACULTY_DELETE = "faculty.delete"

    # ── Students ─────────────────────────────────────────────────────────
    STUDENTS_VIEW   = "students.view"
    STUDENTS_ADD    = "students.add"
    STUDENTS_CHANGE = "students.change"
    STUDENTS_DELETE = "students.delete"

    # ── Enquiries ────────────────────────────────────────────────────────
    ENQUIRIES_VIEW   = "enquiries.view"
    ENQUIRIES_ADD    = "enquiries.add"
    ENQUIRIES_CHANGE = "enquiries.change"
    ENQUIRIES_DELETE = "enquiries.delete"

    # ── Enrollments ──────────────────────────────────────────────────────
    ENROLLMENTS_VIEW   = "enrollments.view"
    ENROLLMENTS_ADD    = "enrollments.add"
    ENROLLMENTS_CHANGE = "enrollments.change"
    ENROLLMENTS_DELETE = "enrollments.delete"

    # ── Attendance ───────────────────────────────────────────────────────
    ATTENDANCE_VIEW   = "attendance.view"
    ATTENDANCE_ADD    = "attendance.add"
    ATTENDANCE_CHANGE = "attendance.change"

    # ── Certificates & ID cards ──────────────────────────────────────────
    CERTIFICATES_VIEW = "certificates.view"
    CERTIFICATES_ADD  = "certificates.add"
    IDCARDS_VIEW      = "idcards.view"

    # ── Finance — Fees ───────────────────────────────────────────────────
    FEES_VIEW = "fees.view"
    FEES_ADD  = "fees.add"

    # ── Finance — Receipts ───────────────────────────────────────────────
    RECEIPTS_VIEW    = "receipts.view"
    RECEIPTS_PDF     = "receipts.pdf"

    # ── Finance — Expenses ───────────────────────────────────────────────
    EXPENSES_VIEW   = "expenses.view"
    EXPENSES_ADD    = "expenses.add"
    EXPENSES_CHANGE = "expenses.change"
    EXPENSES_DELETE = "expenses.delete"

    EXPENSE_CATEGORIES_VIEW   = "expense_categories.view"
    EXPENSE_CATEGORIES_ADD    = "expense_categories.add"
    EXPENSE_CATEGORIES_CHANGE = "expense_categories.change"
    EXPENSE_CATEGORIES_DELETE = "expense_categories.delete"

    PAYMENT_DASHBOARD_VIEW = "payment_dashboard.view"

    # ── Communications ───────────────────────────────────────────────────
    COMMUNICATIONS_VIEW = "communications.view"

    # ── Import / Export ──────────────────────────────────────────────────
    IMPORT_VIEW = "import.view"   # download blank templates
    IMPORT_ADD  = "import.add"    # upload CSV
    EXPORT_VIEW = "export.view"   # download data exports

    # ── Data Management ──────────────────────────────────────────────────
    DATA_MANAGEMENT_VIEW    = "data_management.view"
    DATA_MANAGEMENT_BACKUP  = "data_management.backup"
    DATA_MANAGEMENT_RESTORE = "data_management.restore"
    DATA_MANAGEMENT_WIPE    = "data_management.wipe"

    # ── Audit Logs ───────────────────────────────────────────────────────
    AUDIT_LOGS_VIEW = "audit_logs.view"

    # ── Suggestions ──────────────────────────────────────────────────────
    SUGGESTIONS_VIEW = "suggestions.view"
    SUGGESTIONS_ADD  = "suggestions.add"

    # ── Promotions ───────────────────────────────────────────────────────
    PROMOTIONS_VIEW   = "promotions.view"
    PROMOTIONS_ADD    = "promotions.add"
    PROMOTIONS_CHANGE = "promotions.change"

    # ── System (Super Admin only) ─────────────────────────────────────────
    SUPERADMIN_SETTINGS_VIEW = "superadmin_settings.view"
    DIAGNOSTICS_VIEW         = "diagnostics.view"
    VERIFY_INTEGRITY_VIEW    = "verify_integrity.view"


# ---------------------------------------------------------------------------
# Role → permission sets
# Roles match User.Role TextChoices values (string literals, no circular import).
# ---------------------------------------------------------------------------

_STAFF_PERMISSIONS = frozenset([
    P.DASHBOARD_VIEW,

    P.COURSES_VIEW, P.COURSES_ADD, P.COURSES_CHANGE,
    P.BATCHES_VIEW, P.BATCHES_ADD, P.BATCHES_CHANGE,
    P.FACULTY_VIEW, P.FACULTY_ADD, P.FACULTY_CHANGE,

    P.STUDENTS_VIEW, P.STUDENTS_ADD, P.STUDENTS_CHANGE,
    P.ENQUIRIES_VIEW, P.ENQUIRIES_ADD, P.ENQUIRIES_CHANGE,
    P.ENROLLMENTS_VIEW, P.ENROLLMENTS_ADD, P.ENROLLMENTS_CHANGE,

    P.ATTENDANCE_VIEW, P.ATTENDANCE_ADD, P.ATTENDANCE_CHANGE,

    P.CERTIFICATES_VIEW, P.CERTIFICATES_ADD,
    P.IDCARDS_VIEW,

    P.FEES_VIEW, P.FEES_ADD,
    P.RECEIPTS_VIEW, P.RECEIPTS_PDF,

    P.EXPENSES_VIEW, P.EXPENSES_ADD, P.EXPENSES_CHANGE,
    P.EXPENSE_CATEGORIES_VIEW, P.EXPENSE_CATEGORIES_ADD, P.EXPENSE_CATEGORIES_CHANGE,

    P.PAYMENT_DASHBOARD_VIEW,
    P.COMMUNICATIONS_VIEW,

    P.IMPORT_VIEW, P.IMPORT_ADD,
    P.EXPORT_VIEW,

    P.SUGGESTIONS_VIEW, P.SUGGESTIONS_ADD,

    P.PROMOTIONS_VIEW,
])

_INSTITUTE_ADMIN_PERMISSIONS = _STAFF_PERMISSIONS | frozenset([
    # Full CRUD on everything staff can only partially do
    P.COURSES_DELETE,
    P.BATCHES_DELETE,
    P.FACULTY_DELETE,
    P.STUDENTS_DELETE,
    P.ENQUIRIES_DELETE,
    P.ENROLLMENTS_DELETE,
    P.EXPENSES_DELETE,
    P.EXPENSE_CATEGORIES_DELETE,

    # Own-institute user management
    P.USERS_VIEW, P.USERS_ADD, P.USERS_CHANGE, P.USERS_DELETE,

    # Own-institute settings and billing
    P.INSTITUTE_SETTINGS_VIEW, P.INSTITUTE_SETTINGS_CHANGE,
    P.SUBSCRIPTION_VIEW, P.SUBSCRIPTION_CHANGE,

    # Data management
    P.DATA_MANAGEMENT_VIEW,
    P.DATA_MANAGEMENT_BACKUP,
    P.DATA_MANAGEMENT_RESTORE,
    P.DATA_MANAGEMENT_WIPE,

    # Audit logs (own tenant only — enforced in view)
    P.AUDIT_LOGS_VIEW,

    # Promotions management
    P.PROMOTIONS_ADD, P.PROMOTIONS_CHANGE,
])

_STUDENT_PERMISSIONS = frozenset([
    P.DASHBOARD_VIEW,
    P.ENROLLMENTS_VIEW,
    P.ATTENDANCE_VIEW,
    P.RECEIPTS_VIEW, P.RECEIPTS_PDF,
    P.CERTIFICATES_VIEW,
    P.IDCARDS_VIEW,
    P.SUGGESTIONS_ADD,
])

_SUPER_ADMIN_PERMISSIONS = frozenset([
    # Super admin gets every defined permission.
    # has_perm() short-circuits on is_superadmin, so this set is only
    # consulted for logging / documentation purposes.
    *[v for k, v in vars(P).items() if not k.startswith('_')],
])

ROLE_PERMISSIONS: dict[str, frozenset] = {
    "SUPER_ADMIN":      _SUPER_ADMIN_PERMISSIONS,
    "INSTITUTE_ADMIN":  _INSTITUTE_ADMIN_PERMISSIONS,
    "STAFF":            _STAFF_PERMISSIONS,
    "STUDENT":          _STUDENT_PERMISSIONS,
}


# ---------------------------------------------------------------------------
# Permission check function
# ---------------------------------------------------------------------------

def has_perm(user, perm: str) -> bool:
    """Return True if *user* holds *perm*.

    Super-admin users bypass the permission table entirely.
    Unauthenticated users always get False.
    """
    if not user or not user.is_authenticated:
        return False
    if getattr(user, 'is_superadmin', False):
        return True
    role = getattr(user, 'role', None)
    if role is None:
        return False
    return perm in ROLE_PERMISSIONS.get(role, frozenset())
