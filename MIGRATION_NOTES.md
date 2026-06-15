# EduSuite IMS — Migration & Deployment Notes

## This milestone (Multi-Institute Hardening + RBAC)

### Database changes

**None.** All changes in this milestone are application-layer only:

- New Python files: `core/rbac.py`, `core/templatetags/rbac_tags.py`
- Modified Python files: `core/permissions.py`, `core/views.py`, `core/import_export.py`, `accounts/views.py`, `academics/views.py`, `students/views.py`, `finance/views.py`, `institutes/views.py`
- New management command: `core/management/commands/seed_test_data.py` (dev/test only)

No new Django migrations were created. No existing migrations were touched.

### Deployment checklist

1. `pip install -r requirements.txt` — no new packages added
2. `python manage.py migrate` — no-op (no new migrations)
3. `python manage.py collectstatic` — no new static assets
4. Restart application server

### Breaking changes

None. All API surface, URL patterns, and template names are unchanged.

---

## Planned follow-ups (not shipped in this milestone)

### PostgreSQL Row-Level Security (RLS)

The application currently enforces tenant isolation at the Django ORM layer via `TenantManager` (filters `SELECT` by `institute`). This is authoritative and correct.

PostgreSQL RLS would add a *second line of defense* at the database level, preventing any raw SQL or ORM bypass from leaking cross-tenant data. It is not required for the current threat model but is recommended before production.

**Activation steps (when ready):**

```sql
-- Enable RLS on each tenant table
ALTER TABLE students_student ENABLE ROW LEVEL SECURITY;
ALTER TABLE students_enrollment ENABLE ROW LEVEL SECURITY;
-- ... repeat for all BaseTenantModel tables ...

-- Create a policy that checks against a session variable set by Django
CREATE POLICY tenant_isolation ON students_student
  USING (institute_id = current_setting('app.current_institute_id')::uuid);

-- In TenantMiddleware, set the session variable at the start of each request:
-- with connection.cursor() as cursor:
--     cursor.execute("SET LOCAL app.current_institute_id = %s", [str(institute.id)])
```

The Django `TenantMiddleware` already sets `set_current_institute()` in thread-local. Extending it to also set the PostgreSQL session variable is a one-line addition.

**Bypass role:** Create a separate PostgreSQL role with `BYPASSRLS` for super-admin connections and for Celery workers (`TenantAwareTask` calls `set_tenant_bypass(True)`).

### Custom roles per institute

The current `User.Role` enum defines 4 system-level roles. The RBAC schema is designed so that per-institute custom roles can be added without migration pain:

1. Add a `CustomRole` model (e.g. `institute` FK, `name`, `permissions` JSONField)
2. Update `has_perm()` in `core/rbac.py` to check `CustomRole.permissions` if the user's role is not one of the 4 system roles
3. One migration needed for the new table — no changes to existing tables

### Student portal

The `STUDENT` role has a minimal `ROLE_PERMISSIONS` set defined (`receipts.view`, `attendance.view`, `enrollments.view`, `certificates.view`). The views for these are currently blocked at the RBAC layer because the frontend portal pages do not yet exist.

When the student portal is built:
1. Create student-facing views scoped to `request.user.student` (not `request.user.institute`)
2. Enable the corresponding `PermissionRequiredMixin` permissions
3. No DB migration required

### Student in-app fee payment (FEES_PAY_OWN — deferred)

`/finance/razorpay/order/<enrollment_id>/` and `/finance/razorpay/verify/` are currently gated at
`P.FEES_ADD` (STAFF / INSTITUTE_ADMIN), deferring student self-pay to a future milestone.

**Why deferred:** Tenant isolation alone is insufficient for a self-service payer. A student logged in to
institute A could create a payment order against a *different* student's enrollment in institute A —
there is no object-level ownership check (`enrollment.student.user == request.user`), and `Student`
has no `user` FK yet. Opening these to the STUDENT role before both conditions are met would be insecure.

**What "done" looks like when building the student portal:**
1. Add `user = models.OneToOneField(settings.AUTH_USER_MODEL, ...)` to `Student` (one migration).
2. Add `P.FEES_PAY_OWN = "fees.pay_own"` to `core/rbac.py` and grant it to `STUDENT`.
3. In `create_razorpay_order`: add `enrollment.student.user == request.user` ownership check before creating the order.
4. In `create_razorpay_order`: compute amount server-side from `enrollment.pending_fee`; never trust the `amount` POST param.
5. Gate both views with `@permission_required(P.FEES_PAY_OWN)`.
6. Add adversarial tests: student A cannot pay student B's enrollment; amount cannot be overridden.

### SMTP configuration encryption

`PaymentGatewayConfig.key_id` (Razorpay public key) is currently stored in plaintext. Low risk (it's a public key), but could be encrypted for consistency. Add `encrypt()` wrapper — requires a migration with a data migration step to re-encrypt existing values.
