# EduSuite IMS — RBAC Reference

## Architecture

```
core/rbac.py          — Permission string constants (P.*) + ROLE_PERMISSIONS dict + has_perm()
core/permissions.py   — Enforcement primitives: PermissionRequiredMixin / permission_required / HasPermission
core/templatetags/
  rbac_tags.py        — {% has_perm user "perm" as can_do %} template tag
```

## Role Hierarchy

| Role | Description |
|---|---|
| `SUPER_ADMIN` | Platform-owner. Bypasses all permission checks. Manages all institutes. |
| `INSTITUTE_ADMIN` | Institute owner. Full control over own tenant. Cannot see other tenants or platform settings. |
| `STAFF` | Day-to-day operator. Read/write on academics/students/finance. No admin functions. |
| `STUDENT` | Read-only portal (receipts, attendance, certificates). |

## Permission Matrix

| Permission | SUPER_ADMIN | INSTITUTE_ADMIN | STAFF | STUDENT |
|---|:---:|:---:|:---:|:---:|
| **Dashboard** | ✓ | ✓ | ✓ | ✓ |
| **Institute management** (institutes list, toggle, approve subscription) | ✓ | ✗ | ✗ | ✗ |
| **Institute settings** (own) | ✓ | ✓ | ✗ | ✗ |
| **Subscription / billing** | ✓ | ✓ | ✗ | ✗ |
| **User management** | ✓ | ✓ (own tenant) | ✗ | ✗ |
| **Courses** (view/add/change) | ✓ | ✓ | ✓ | ✗ |
| **Courses** (delete) | ✓ | ✓ | ✗ | ✗ |
| **Batches** (view/add/change) | ✓ | ✓ | ✓ | ✗ |
| **Batches** (delete) | ✓ | ✓ | ✗ | ✗ |
| **Faculty** (view/add/change) | ✓ | ✓ | ✓ | ✗ |
| **Faculty** (delete) | ✓ | ✓ | ✗ | ✗ |
| **Students** (view/add/change) | ✓ | ✓ | ✓ | ✗ |
| **Students** (delete) | ✓ | ✓ | ✗ | ✗ |
| **Enquiries** (view/add/change) | ✓ | ✓ | ✓ | ✗ |
| **Enquiries** (delete) | ✓ | ✓ | ✗ | ✗ |
| **Enrollments** (view/add/change) | ✓ | ✓ | ✓ | ✓ (own only) |
| **Enrollments** (delete) | ✓ | ✓ | ✗ | ✗ |
| **Attendance** (view/add/change) | ✓ | ✓ | ✓ | ✓ (own only) |
| **Certificates / ID Cards** (view) | ✓ | ✓ | ✓ | ✓ (own only) |
| **Certificates** (issue) | ✓ | ✓ | ✓ | ✗ |
| **Fees** (view/add) | ✓ | ✓ | ✓ | ✗ |
| **Receipts** (view/PDF) | ✓ | ✓ | ✓ | ✓ (own only) |
| **Expenses** (view/add/change) | ✓ | ✓ | ✓ | ✗ |
| **Expenses** (delete) | ✓ | ✓ | ✗ | ✗ |
| **Expense categories** (view/add/change) | ✓ | ✓ | ✓ | ✗ |
| **Expense categories** (delete) | ✓ | ✓ | ✗ | ✗ |
| **Payment dashboard** | ✓ | ✓ | ✓ | ✗ |
| **Communications** (view) | ✓ | ✓ | ✓ | ✗ |
| **Import / Export** | ✓ | ✓ | ✓ | ✗ |
| **Data management** (backup/restore/wipe) | ✓ | ✓ | ✗ | ✗ |
| **Audit logs** | ✓ (all) | ✓ (own tenant) | ✗ | ✗ |
| **Suggestions** (view/add) | ✓ | ✓ | ✓ | ✓ (add only) |
| **Promotions** (view) | ✓ | ✓ | ✓ | ✗ |
| **Promotions** (add/change) | ✓ | ✓ | ✗ | ✗ |
| **SuperAdmin settings** | ✓ | ✗ | ✗ | ✗ |
| **Diagnostics** | ✓ | ✗ | ✗ | ✗ |

## Usage Guide

### Class-based views

```python
from core.permissions import PermissionRequiredMixin
from core.rbac import P

class MyView(PermissionRequiredMixin, ListView):
    required_permission = P.STUDENTS_VIEW
```

### Function-based views

```python
from core.permissions import permission_required
from core.rbac import P

@permission_required(P.FEES_ADD)
def my_view(request):
    ...
```

### DRF API views

```python
from rest_framework.permissions import IsAuthenticated
from core.permissions import HasPermission
from core.rbac import P

class MyAPIView(APIView):
    permission_classes = [IsAuthenticated, HasPermission]
    required_permission = P.STUDENTS_VIEW
```

### Templates

```html
{% load rbac_tags %}
{% has_perm request.user "students.add" as can_add %}
{% if can_add %}
  <a href="...">Add Student</a>
{% endif %}
```

### Checking in code

```python
from core.rbac import has_perm, P

if has_perm(request.user, P.USERS_DELETE):
    ...
```

## Adding custom roles in the future

1. Add the new role string to `User.Role` TextChoices in `accounts/models.py`
2. Add a corresponding `ROLE_PERMISSIONS` entry in `core/rbac.py`
3. No migration required for the permission dict — it lives in Python

## Notes

- `SUPER_ADMIN` always bypasses `has_perm()` — the `_SUPER_ADMIN_PERMISSIONS` set is for documentation only.
- Tenant isolation (ensuring a user can only see their own institute's data) is a separate concern handled by `TenantManager` + `GenericEditView`/`GenericDeleteView` allowlists. RBAC controls *which features* a role can access; tenant isolation controls *which records* they see within a feature.
- PostgreSQL Row-Level Security is documented as a planned follow-up in `MIGRATION_NOTES.md`.
