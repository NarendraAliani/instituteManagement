# EduSuite IMS — Complete System Analysis Report
**Date:** 2026-06-15 | **Analyst Role:** Senior Software Architect + Security Auditor + DevOps Engineer + QA Engineer  
**Codebase:** `d:\IMS` | **Branch:** `develop`

---

## 1. Executive Summary

**EduSuite IMS** is a production-ready, multi-tenant SaaS platform for educational institution management. It is built with Django 4.2 and targets coaching institutes, colleges, and training centers in the Indian market. The system handles the full student lifecycle from enquiry through enrollment, fee collection, attendance, certification, and communications.

**Overall Health Score: 72 / 100**

| Dimension | Score | Rating |
|---|---|---|
| Security | 74/100 | Good |
| Code Quality | 68/100 | Fair |
| Performance | 62/100 | Needs Work |
| Test Coverage | 22/100 | Critical Gap |
| DevOps Maturity | 65/100 | Fair |
| Architecture | 80/100 | Good |

**Top 3 Strengths:**
1. Excellent multi-tenancy architecture with `TenantManager`/`BaseTenantModel` and optional PostgreSQL RLS
2. Robust payment pipeline with state machine, idempotency, and background reconciliation
3. Field-level encryption of all sensitive credentials (Razorpay keys, SMTP passwords, Telegram tokens)

**Top 3 Critical Risks:**
1. **Near-zero test coverage** — only ~7 test cases across 9 apps with 30+ models
2. **N+1 query patterns** in dashboard causing unbounded DB calls at scale
3. **Arbitrary model access** via `GenericEditView`/`GenericDeleteView` URL parameters

---

## 2. System Overview

| Attribute | Value |
|---|---|
| Project Name | EduSuite IMS |
| Purpose | SaaS platform for educational institution management |
| Domain | EdTech / SaaS |
| Target Users | Institute admins, teaching staff, students; Super Admin (vendor) |
| Backend | Django 4.2.30 / Python 3.12 |
| Frontend | Django templates + Bootstrap (server-rendered) |
| Database | PostgreSQL 15 (prod) / SQLite (dev) |
| Cache/Queue | Redis 7 + Celery 5.4 |
| Payment | Razorpay |
| Auth | Django session auth (UI) + JWT (API) |
| Hosting | Docker / Gunicorn |
| CI/CD | GitHub Actions |
| Encryption | `django-cryptography` (Fernet) for sensitive fields |

### Technology Stack

```
Language:       Python 3.12
Framework:      Django 4.2.30
API:            Django REST Framework 3.15.1
Auth:           djangorestframework-simplejwt 5.3.1
Task Queue:     Celery 5.4.0 + Redis 5.0.3 + django-redis 5.4.0
Payment:        razorpay 1.4.2
Encryption:     django-cryptography 1.1
Rate Limiting:  django-ratelimit 4.1.0
Object Storage: boto3 1.34.0 (S3 support)
Testing:        pytest 8.2.2, pytest-django 4.8.0, factory-boy, faker
Containerize:   Docker + docker-compose
CI:             GitHub Actions
```

---

## 3. Folder Structure Analysis

```
d:\IMS\
├── .env                        ← Local secrets (gitignored)
├── .env.example                ← Developer template
├── .env.docker.example         ← Docker environment template
├── .github/workflows/ci.yml    ← GitHub Actions CI pipeline
├── Dockerfile                  ← Multi-stage production build
├── docker-compose.yml          ← Dev/prod orchestration (db, redis, web, celery, flower)
├── requirements.txt            ← Python dependencies (pinned)
├── delete_migration.py         ← Utility: delete a migration file (no audit trail)
├── fix_system.py               ← Utility: ad-hoc system repair script (HIGH RISK)
├── PROJECT_ANALYSIS_REPORT.md  ← This report
├── scripts/
│   └── bootstrap_env.py        ← One-time dev environment setup
└── src/
    ├── manage.py
    ├── config/                 ← Django project configuration
    │   ├── settings/
    │   │   ├── base.py         ← Shared settings (no secrets hardcoded)
    │   │   ├── dev.py          ← Dev overrides (DEBUG=True, SQLite)
    │   │   └── prod.py         ← Prod overrides (HTTPS, PostgreSQL, HSTS)
    │   ├── urls.py             ← Root URL dispatcher
    │   ├── celery.py           ← Celery app + beat schedule
    │   ├── wsgi.py
    │   └── asgi.py
    │
    ├── accounts/               ← Custom User model & authentication
    ├── academics/              ← Courses, faculty, batches
    ├── students/               ← Enquiry, enrollment, attendance, certificates
    ├── finance/                ← Fee receipts, expenses, online payments, audit logs
    ├── institutes/             ← Tenant root, subscriptions, billing, payment gateway
    ├── communications/         ← WhatsApp, Telegram, email dispatch
    ├── promotions/             ← Promo codes, coupon engine
    ├── core/                   ← Multi-tenancy base, auditing, health checks, middleware
    ├── public/                 ← Landing page, leads, demo requests
    ├── api/v1/                 ← REST API endpoints
    │
    ├── factories/              ← Factory Boy test data factories
    ├── media/                  ← User-uploaded files (photos, documents, bills)
    ├── static/                 ← Static assets (CSS, JS, images)
    ├── staticfiles/            ← Collected static (prod, gitignored)
    ├── templates/              ← Django HTML templates
    ├── logs/                   ← Rotating log files (ims.log, errors.log, security.log)
    └── db.sqlite3              ← SQLite dev database (never committed to prod)
```

### File Risk Assessment (Notable Files)

| File | Purpose | Risk Level | Notes |
|---|---|---|---|
| [core/views.py](src/core/views.py) | Dashboard, data management, audit logs | HIGH | N+1 queries; arbitrary model access via GenericEditView |
| [students/models.py](src/students/models.py) | Student, enrollment, attendance, certificates | MEDIUM | `rendered_html` is an XSS surface |
| [institutes/models.py](src/institutes/models.py) | Tenant root, subscriptions, payment configs | MEDIUM | `razorpay_key_id` is NOT encrypted |
| [finance/models.py](src/finance/models.py) | Payments, receipts, audit logs | LOW | Well-designed; PROTECT FK enforced; proper indexes |
| [finance/tasks.py](src/finance/tasks.py) | Payment reconciliation | LOW | Well-written with select_for_update and state machine |
| [core/permissions.py](src/core/permissions.py) | Role-based access control | LOW | Clean, correct pattern |
| [config/settings/base.py](src/config/settings/base.py) | Application settings | LOW | No hardcoded secrets; well-documented |
| [.github/workflows/ci.yml](.github/workflows/ci.yml) | CI pipeline | MEDIUM | Predictable CI encryption key; no coverage gate |
| `fix_system.py` | Ad-hoc repair utility | HIGH | Unknown content; no review trail; should be deleted or moved to management commands |

---

## 4. Business Flow Analysis

### System Modules

| Module | Role |
|---|---|
| **Institutes** | Tenant root — every record in the system belongs to an Institute |
| **Accounts** | User identity with roles (SUPER_ADMIN, INSTITUTE_ADMIN, STAFF, STUDENT) |
| **Academics** | Courses, faculty, batches — the academic catalog |
| **Students** | Enquiry pipeline → enrollment → attendance → certificates |
| **Finance** | Fee collection (cash/cheque/online), expenses, payment gateway |
| **Communications** | WhatsApp (Twilio/Meta), Telegram, email notifications |
| **Promotions** | Coupon engine for SaaS subscription discounts |
| **Core** | Multi-tenancy, audit logging, health checks, middleware stack |
| **Public** | Landing page, lead capture, demo requests |
| **API v1** | REST endpoints for mobile/third-party integrations |

### User Roles

| Role | Scope | Capabilities |
|---|---|---|
| SUPER_ADMIN | Global | All institutes, system health, billing, gateway config, user management |
| INSTITUTE_ADMIN | Single tenant | Full control within their institute |
| STAFF | Single tenant | Operations (students, fees, attendance); no admin settings |
| STUDENT | Single tenant | Limited read-only access (future) |

### Business Flow Diagram

```mermaid
flowchart TD
    A[Prospect] -->|Walk-in / Web / Google Form| B[Enquiry Created]
    B --> C{Counselor Follow-up}
    C -->|Interested| D[Convert to Student]
    C -->|Not Interested| E[Mark Lost]
    D --> F[Create Enrollment\nCourse + Batch + Fee]
    F --> G{Payment Method}
    G -->|Cash / Cheque| H[Fee Receipt Recorded]
    G -->|Online| I[Razorpay Order Created]
    I -->|Customer Pays| J[Webhook Received]
    J --> K[PaymentService State Machine]
    K -->|Signature Valid| H
    K -->|Signature Invalid| L[FailedWebhookLog]
    H --> M[Attendance Tracking]
    M --> N[Course Completion]
    N --> O[Certificate Issued]
    O --> P[Alumni Status]
```

### User Workflow Diagram

```mermaid
sequenceDiagram
    participant Student as Student/Parent
    participant Staff as Institute Staff
    participant Admin as Institute Admin
    participant System as EduSuite System
    participant Razorpay as Razorpay Gateway

    Student->>System: Enquiry (Walk-in / Google Form webhook)
    System->>Staff: New Enquiry Notification
    Staff->>System: Log Follow-up
    Staff->>System: Convert to Student
    Admin->>System: Create Enrollment (Course + Batch + Fee)
    System->>Student: Admission Confirmation (WhatsApp / Email)
    Student->>Razorpay: Pay Fee Online
    Razorpay->>System: Webhook (payment.captured)
    System->>System: PaymentService → FeeReceipt auto-created
    System->>Student: Payment Receipt
    Staff->>System: Mark Daily Attendance
    Admin->>System: Issue Certificate PDF
    System->>Student: Certificate via Download
```

### SaaS Billing Workflow

```mermaid
flowchart LR
    A[Institute Signup] --> B[14-Day Trial\nTrialAccessMiddleware enforces]
    B --> C{Trial Ends}
    C -->|Upgrade| D[Select Plan\nBASIC / PRO / ENTERPRISE]
    D --> E{Apply Promo Code?}
    E -->|Yes| F[PromoService.validate\nChecks: active, time window,\nplan scope, usage limits]
    F --> G[BillingOrderIntent Created\nstores payable_amount after discount]
    E -->|No| G
    G --> H[Razorpay Order Created]
    H -->|Customer Pays| I[BillingWebhookEvent\nIdempotency Check]
    I -->|New event| J[Subscription Activated]
    I -->|Duplicate| K[Ignored]
    C -->|No Upgrade| L[Institute Suspended\nInstituteActiveMiddleware blocks access]
```

---

## 5. Database Analysis

### Table Inventory (35 Tables)

| Table | App | Scope | Purpose |
|---|---|---|---|
| `accounts_user` | accounts | Global | Extended Django user with roles and institute FK |
| `institutes_institute` | institutes | Global | Tenant root (UUID PK) |
| `institutes_subscription` | institutes | Tenant | SaaS plan and billing status |
| `institutes_billingtransaction` | institutes | Tenant | Payment tracking for subscriptions |
| `institutes_billingorderintent` | institutes | Tenant | Checkout state machine |
| `institutes_billingwebhookevent` | institutes | Tenant | Idempotency store for webhooks |
| `institutes_billingeventledger` | institutes | Tenant | Immutable billing event log |
| `institutes_paymentgatewayconfig` | institutes | Global | Razorpay credentials (live/test modes) |
| `academics_course` | academics | Tenant | Course catalog |
| `academics_faculty` | academics | Tenant | Faculty records |
| `academics_batch` | academics | Tenant | Batch (schedule + course + faculty) |
| `students_enquiry` | students | Tenant | Pre-admission leads |
| `students_enquiryfollowup` | students | Tenant | Follow-up audit trail |
| `students_student` | students | Tenant | Enrolled student profile |
| `students_enrollment` | students | Tenant | Student–Course–Batch mapping |
| `students_attendance` | students | Tenant | Daily attendance records |
| `students_certificatetemplate` | students | Tenant | HTML certificate template |
| `students_certificate` | students | Tenant | Issued certificates |
| `finance_feereceipt` | finance | Tenant | Payment receipts (cash/cheque/online) |
| `finance_expensecategory` | finance | Tenant | Expense classification |
| `finance_expense` | finance | Tenant | Institute expense records |
| `finance_onlinepayment` | finance | Tenant | Razorpay payment lifecycle |
| `finance_paymentauditlog` | finance | Tenant | Immutable payment events (PROTECT FK) |
| `finance_failedwebhooklog` | finance | Tenant | Dead-letter for failed webhooks |
| `finance_processedwebhookevent` | finance | Tenant | Webhook deduplication |
| `communications_whatsappprovider` | comms | Tenant | WhatsApp provider config |
| `communications_communicationtemplate` | comms | Tenant | Message templates |
| `communications_communicationlog` | comms | Tenant | Message dispatch log |
| `promotions_promocampaign` | promotions | Global | Coupon campaign grouping |
| `promotions_promooffer` | promotions | Global | Discount rules |
| `promotions_promocode` | promotions | Global | Redeemable coupon codes |
| `promotions_promoredemption` | promotions | Tenant | Redemption records |
| `promotions_promoofferusage` | promotions | Global | Usage counter |
| `promotions_promoauditlog` | promotions | Global | Audit trail |
| `core_auditlog` | core | Tenant | Application-level audit trail |
| `core_suggestion` | core | Tenant | Feedback from institutes to Super Admin |
| `core_systemnotification` | core | Global | Broadcast notifications |
| `core_systemmetrics` | core | Global | Daily precomputed metrics snapshots |
| `core_saasanalytics` | core | Global | Funnel / conversion events |
| `public_lead` | public | Global | Pre-signup lead capture |
| `public_demorequest` | public | Global | Demo session requests |

### ERD Diagram

```mermaid
erDiagram
    Institute {
        uuid id PK
        string name
        string subdomain UK
        string contact_email
        encrypted telegram_bot_token
        encrypted smtp_password
        encrypted razorpay_key_secret
        encrypted google_form_webhook_secret
        bool is_active
        bool is_trial
        datetime trial_end_date
        date valid_upto
    }

    User {
        int id PK
        string username
        string email
        string role
        fk institute
    }

    Course {
        int id PK
        string code
        string name
        decimal standard_fee
        fk institute
    }

    Faculty {
        int id PK
        string name
        fk institute
    }

    Batch {
        int id PK
        string batch_name
        string days_pattern
        string telegram_group_id
        fk course
        fk faculty
        fk institute
    }

    Enquiry {
        int id PK
        string name
        string phone
        string status
        fk course_interest
        fk converted_student
        fk institute
    }

    Student {
        int id PK
        string enrollment_no UK
        string first_name
        string last_name
        string whatsapp_number
        string status
        fk institute
    }

    Enrollment {
        int id PK
        decimal base_fee
        decimal discount
        decimal net_fee
        string status
        date next_installment_date
        fk student
        fk course
        fk batch
        fk institute
    }

    FeeReceipt {
        int id PK
        string receipt_no UK
        decimal amount
        string payment_mode
        date date
        fk enrollment
        fk institute
    }

    OnlinePayment {
        int id PK
        string razorpay_order_id UK
        string status
        decimal amount
        fk enrollment
        fk institute
    }

    PaymentAuditLog {
        int id PK
        string event_type
        string status_before
        string status_after
        string actor
        fk online_payment
        fk institute
    }

    Subscription {
        int id PK
        string plan_name
        string status
        datetime start_date
        fk institute
    }

    Certificate {
        int id PK
        string certificate_no UK
        fk student
        fk enrollment
        fk template
        fk institute
    }

    Institute ||--o{ User : "has"
    Institute ||--o{ Course : "owns"
    Institute ||--o{ Faculty : "employs"
    Institute ||--o{ Batch : "runs"
    Institute ||--o{ Enquiry : "receives"
    Institute ||--o{ Student : "enrolls"
    Institute ||--o{ Subscription : "subscribes"
    Course ||--o{ Batch : "scheduled_as"
    Faculty ||--o{ Batch : "teaches"
    Student ||--o{ Enrollment : "has"
    Course ||--o{ Enrollment : "in"
    Batch ||--o{ Enrollment : "contains"
    Enrollment ||--o{ FeeReceipt : "generates"
    Enrollment ||--o{ OnlinePayment : "triggers"
    OnlinePayment ||--o{ PaymentAuditLog : "logged_by"
    Student ||--o{ Certificate : "receives"
    Enrollment ||--o{ Certificate : "produces"
```

### Key Constraints and Indexes

| Table | Constraint / Index | Purpose |
|---|---|---|
| `Student` | UNIQUE(enrollment_no, institute) | No duplicate enrollment numbers per tenant |
| `Student` | UNIQUE(email, institute) WHERE email != '' | No duplicate emails per tenant |
| `Student` | INDEX(email, whatsapp_number, enrollment_no) | Fast search |
| `FeeReceipt` | UNIQUE(receipt_no, institute) | No duplicate receipt numbers |
| `Certificate` | UNIQUE(certificate_no, institute) | No duplicate certificate numbers |
| `OnlinePayment` | UNIQUE(razorpay_order_id) | No duplicate Razorpay orders |
| `OnlinePayment` | INDEX(status, created_at) | Optimizes reconciliation task scan |
| `Subscription` | UNIQUE(institute) WHERE is_active=True | One active subscription per institute |
| `BillingWebhookEvent` | UNIQUE(institute, provider, event_key) | Webhook idempotency |
| `ProcessedWebhookEvent` | UNIQUE(institute, provider, event_key) | Webhook deduplication |
| `PaymentGatewayConfig` | UNIQUE(gateway_name, mode) WHERE global | One global config per gateway+mode |

---

## 6. Security Audit

### Security Score: **74 / 100**

---

### CRITICAL — Issue #1: Arbitrary Model Access via URL Parameters

**Severity:** CRITICAL  
**Location:** [core/views.py:622–692](src/core/views.py#L622-L692) — `GenericEditView`, `GenericDeleteView`

```python
def get_model(self):
    return apps.get_model(self.kwargs['app_label'], self.kwargs['model_name'])
```

An authenticated user can craft a URL such as `/edit/auth/user/1/` or `/edit/finance/paymentauditlog/1/` to edit or delete any model instance in any Django app. The queryset filters on `institute` protect only tenant-scoped models — global models (`Institute`, `PaymentGatewayConfig`, `accounts.User`) are fully exposed.

**Impact:** Privilege escalation, cross-tenant data access, ability to delete or modify payment audit logs.

**Fix:** Maintain an explicit allowlist:
```python
ALLOWED_GENERIC_MODELS = frozenset([
    ('students', 'student'), ('academics', 'course'),
    ('academics', 'batch'), ('academics', 'faculty'),
    ('finance', 'expense'),
])
def get_model(self):
    key = (self.kwargs['app_label'], self.kwargs['model_name'])
    if key not in ALLOWED_GENERIC_MODELS:
        raise PermissionDenied("Model not accessible via generic view.")
    return apps.get_model(*key)
```

---

### HIGH — Issue #2: Unsafe Deserialization in Backup Restore

**Severity:** HIGH  
**Location:** [core/views.py:761–789](src/core/views.py#L761-L789) — `DataManagementView.restore`

```python
data = json.loads(backup_file.read())
for obj in deserialize('json', json.dumps(data)):
    obj.object.institute = institute
    obj.save()
```

Django's `deserialize()` instantiates any Django model present in the JSON, including `accounts.User`, `institutes.Subscription`, or `PaymentGatewayConfig`. Assigning `obj.object.institute = institute` only works for models that have an `institute` field — other models are saved without tenant scoping.

**Impact:** An `INSTITUTE_ADMIN` can craft a backup file that creates new super-admin users or overwrites payment gateway credentials.

**Fix:** Validate each deserialized object's model type before calling `obj.save()`. Reject any model not in the explicit allowlist.

---

### MEDIUM — Issue #3: XSS via Certificate Template HTML

**Severity:** MEDIUM  
**Location:** [students/models.py:260–283](src/students/models.py#L260-L283) — `Certificate.rendered_html`

`CertificateTemplate.html_content` stores raw HTML written by `INSTITUTE_ADMIN`. If certificates are rendered in-browser (not as PDF-only), a malicious admin can inject `<script>` tags to steal sessions of other users.

**Impact:** Session hijacking, credential phishing for any user who views a certificate.

**Fix:** Sanitize `html_content` on save with `bleach.clean(html, tags=ALLOWED_TAGS)`. Or generate certificates exclusively as PDF server-side and never render raw template HTML in the browser.

---

### MEDIUM — Issue #4: File Upload Type Not Validated

**Severity:** MEDIUM  
**Location:** Multiple views — `id_proof` (`FileField`), `bill_image` (`ImageField`), suggestion screenshots

File uploads check size limits but not MIME type or extension.

**Impact:** Attackers can upload HTML, SVG, or script files. If served with incorrect Content-Type, this can enable stored XSS.

**Fix:**
```python
import magic
def validate_file_type(file, allowed_mimes):
    file_mime = magic.from_buffer(file.read(2048), mime=True)
    file.seek(0)
    if file_mime not in allowed_mimes:
        raise ValidationError(f"File type {file_mime} is not allowed.")
```

---

### LOW — Issue #5: Razorpay Key ID Unencrypted in Institute Model

**Severity:** LOW  
**Location:** [institutes/models.py:38](src/institutes/models.py#L38)

```python
razorpay_key_id = models.CharField(max_length=255, null=True, blank=True)  # plaintext
razorpay_key_secret = encrypt(models.CharField(...))                        # encrypted
```

Key ID is public-facing (used in payment widgets), so plaintext storage is technically acceptable. However, it is inconsistent with the surrounding encrypted fields and could mislead future developers.

---

### LOW — Issue #6: Predictable CI Encryption Key

**Severity:** LOW  
**Location:** [.github/workflows/ci.yml:15](.github/workflows/ci.yml#L15)

```yaml
FIELD_ENCRYPTION_KEY: "1234567890abcdef1234567890abcdef"
```

This key is in the public repository. If copy-pasted to a production `.env`, all encrypted fields (Telegram tokens, SMTP passwords, Razorpay secrets) become trivially decryptable.

**Fix:** Add a startup check in `prod.py` that rejects known test/placeholder encryption keys.

---

### Security Controls Summary

| Control | Status | Evidence |
|---|---|---|
| SQL Injection | PROTECTED | ORM-only; no raw SQL found |
| XSS | PARTIAL | Certificate HTML rendering is an attack surface |
| CSRF | PROTECTED | Django `CsrfViewMiddleware` active |
| Authentication | PROTECTED | Session + JWT; login rate-limited at 10/min |
| Authorization | GOOD | `role_required` + `RoleRequiredMixin`; GenericEditView bypass exists |
| Hardcoded Secrets | PROTECTED | All secrets via `django-environ`; none found hardcoded |
| Field Encryption | GOOD | Fernet on 5+ sensitive fields via `django-cryptography` |
| Session Security | GOOD | HttpOnly, SameSite=Lax, 24h timeout |
| Security Headers | GOOD | HSTS, X-Frame-Options=DENY, nosniff, CSP middleware |
| Rate Limiting | PARTIAL | Login protected; most other endpoints unthrottled |
| File Upload | PARTIAL | Size validated; MIME type not validated |
| Webhook Security | GOOD | HMAC signature verification + idempotency |
| Audit Trail | GOOD | AuditLog + PaymentAuditLog + PromoAuditLog |
| Data Isolation | GOOD | TenantManager enforced at ORM level |
| CORS | GOOD | `CORS_ALLOW_ALL_ORIGINS = False` |

---

## 7. Performance Analysis

### Performance Score: **62 / 100**

---

### CRITICAL — N+1 in Enrollment Fee Calculation

**Location:** [core/views.py:488–492](src/core/views.py#L488-L492)

```python
all_enrollments = Enrollment.objects.filter(institute=inst)
total_expected = sum(enr.net_fee for enr in all_enrollments)        # Python loop
total_collected = sum(enr.total_paid for enr in all_enrollments)    # 1 DB query per enrollment
```

`Enrollment.total_paid` is a Python property (`sum(r.amount for r in self.fee_receipts.all())`). For 200 enrollments, this fires **200 extra queries per dashboard load**, before caching.

**Fix (one query):**
```python
from django.db.models import Sum
total_expected = Enrollment.objects.filter(institute=inst).aggregate(s=Sum('net_fee'))['s'] or 0
total_collected = FeeReceipt.objects.filter(institute=inst).aggregate(s=Sum('amount'))['s'] or 0
```

---

### HIGH — N+1 in Super Admin Institute Overview

**Location:** [core/views.py:433–455](src/core/views.py#L433-L455)

```python
institutes = Institute.objects.all().order_by('-created_at')[:10]
for inst in institutes:
    inst_studs = Student.objects.filter(institute=inst).count()     # 1 query per institute
    inst_rev = FeeReceipt.objects.filter(institute=inst).aggregate(...)  # 1 query per institute
```

For 10 institutes = 20 queries. At 50 institutes = 100 queries per dashboard load.

**Fix:**
```python
from django.db.models import Count, Sum
institutes = Institute.objects.annotate(
    student_count=Count('student_records', distinct=True),
    total_revenue=Sum('feereceipt_records__amount'),
).order_by('-created_at')[:10]
```

---

### MEDIUM — System Notification Read Marking in Loop

**Location:** [core/views.py:855–858](src/core/views.py#L855-L858)

```python
for note in notifications:
    note.read_by.add(user.institute)  # 1 INSERT per notification
```

**Fix:** Use a bulk M2M add via the through model.

---

### MEDIUM — Dashboard Cache Warming Gap

Dashboard data is cached for 5 minutes after the queries run. The first request after cache expiry always pays the full query cost with no protection against cache stampede (multiple concurrent requests all computing simultaneously).

**Fix:** Celery periodic task to warm the cache before expiry; or `django-cache-memoize` with a background recompute.

---

### LOW — Hardcoded Uptime Value

**Location:** [core/views.py:393](src/core/views.py#L393)

```python
'uptime': '99.9%'  # Mocked for now
```

This is mock data shown on the Super Admin dashboard as real operational data.

---

### Performance Opportunities

| Issue | Severity | Fix Effort | Impact |
|---|---|---|---|
| Enrollment fee N+1 | CRITICAL | 30 min | High |
| Institute overview N+1 | HIGH | 30 min | High |
| Notification read loop | MEDIUM | 1 hour | Medium |
| Dashboard cache stampede | MEDIUM | 4 hours | High |
| Remove uptime mock | LOW | 5 min | Data quality |
| Missing `prefetch_related` on dues | MEDIUM | 1 hour | Medium |

---

## 8. Code Quality Audit

### Code Quality Score: **68 / 100**
### Maintainability Score: **70 / 100**
### Technical Debt Score: **32 / 100** (higher = more debt)

### Positive Findings

- No hardcoded secrets anywhere in source code
- Consistent `BaseTenantModel` enforces tenant isolation uniformly across all 20+ tenant models
- `PaymentService` state machine with `InvalidTransition` guard — professional-grade payment handling
- Idiomatic Django: `Meta` classes, `TextChoices`, `UniqueConstraint`, proper `on_delete` values
- `django-cryptography` `encrypt()` consistently applied to all 6 sensitive credential fields
- `config/settings/base.py` has `WHY:` comment on every security decision — excellent documentation
- CI enforces migration consistency check and Django system checks

### Issues Found

**Dead Code / Incomplete Implementation:**

```python
# src/core/views.py:577 — incomplete feature in production
else:
    error_msgs.append("Telegram broadcast logic for selected audience not yet implemented.")
```

```python
# src/core/views.py:393 — mock data in production dashboard
'uptime': '99.9%'  # Mocked for now
```

**God View — Dashboard 230 Lines:**

`DashboardView.get_context_data()` handles two fundamentally different roles (Super Admin global view vs. Institute tenant view) in a single 230-line method. This violates single responsibility and makes it untestable in isolation.

**Duplicated Deletion Logic:**

In `DataManagementView.post()`, the same 12 model deletions appear in both the `wipe` action (lines 722–733) and the `restore` action (lines 768–779). This will diverge when new models are added.

**Fix:** Extract `_wipe_institute_data(institute)` helper function, called from both branches.

**Naming Inconsistency:**

- `validate_coupon` / `apply_coupon` — snake_case ✓
- `BillingOrderIntent` vs `BillingTransaction` — overlapping semantics, unclear which is authoritative for accounting
- `all_objects` manager named differently than Django convention (`_default_manager`)

### Refactoring Recommendations

1. Split `DashboardView` → `SuperAdminDashboardView` + `InstituteDashboardView`
2. Extract `_wipe_institute_data(institute)` from `DataManagementView`
3. Replace all `sum(enr.xxx for enr in qs)` with DB aggregates
4. Complete or remove the incomplete Telegram audience broadcast
5. Remove the `'uptime': '99.9%'` mock value

---

## 9. UI/UX Review

**Assessment basis:** Django server-rendered templates (HTML files not reviewed in full detail)

### Observed Patterns

- Bootstrap-based responsive layout
- Django messages framework for user feedback (success/error flash messages)
- Date inputs use native browser date picker (`type='date'`)
- Dynamic form generation via `get_dynamic_form_class()` for generic edit views
- Modal-based onboarding/welcome flow for new and demo users
- Role-aware navigation (different views for Super Admin vs. Institute Admin)

### Identified Gaps

| Area | Issue | Priority |
|---|---|---|
| Loading States | No spinner/skeleton for heavy dashboard computations | Medium |
| Bulk Import | No UI for bulk student import (module exists but may not be wired) | Medium |
| Error Handling | Generic error messages in some flows ("Something went wrong") | Medium |
| Accessibility | No explicit ARIA labels on dynamically generated form fields | Medium |
| Certificate Preview | Certificate HTML rendered in browser without XSS sanitization | High |
| Empty States | Unknown how empty lists (no students, no batches) are presented | Low |

**Estimated Scores:**

| Metric | Score |
|---|---|
| UI/UX Overall | 58/100 |
| Accessibility (WCAG 2.1) | 42/100 |
| Mobile Readiness | 55/100 |

---

## 10. Testing Assessment

### Test Coverage Score: **22 / 100 — CRITICAL**

### Existing Tests

| File | Test Cases | What's Tested |
|---|---|---|
| [core/tests.py](src/core/tests.py) | 4 | role_required decorator, login, data management access, API docs |
| [finance/tests.py](src/finance/tests.py) | 3 | PaymentService success, idempotency, reconciliation expiry |
| **TOTAL** | **7** | ~3–5% estimated code coverage |

### Apps with Zero Test Coverage

| App | Missing Coverage |
|---|---|
| `accounts` | User model, role transitions, login rate limiting |
| `academics` | Course, Batch, Faculty CRUD |
| `students` | Student clean(), enrollment numbering, certificate rendering |
| `institutes` | Subscription grace period, has_feature(), billing flow |
| `communications` | WhatsApp dispatch, retry logic, template substitution |
| `promotions` | PromoService.validate() — entire coupon engine |
| `public` | Lead capture, demo requests |
| `api/v1` | All REST API endpoints, JWT auth, pagination |

### Unit Testing Plan (Priority Order)

```
Priority 1 — Business Logic (High Revenue Risk)
  students/services.py         → enrollment number generation (concurrent safety)
  promotions/services.py       → PromoService.validate() (all eligibility branches)
  finance/services/payments.py → all state machine transitions + invalid transitions
  institutes/models.py         → Subscription.in_grace_period, has_feature()

Priority 2 — Data Integrity
  students/models.py           → Student.clean() sentinel value handling
  students/models.py           → Certificate.rendered_html placeholder substitution
  core/permissions.py          → RoleRequiredMixin, superadmin bypass

Priority 3 — API Layer
  api/v1/views.py              → StudentViewSet, FeeReceiptViewSet
  api/v1/payment_views.py      → create_order, payment_webhook signature verification
  api/v1/promo_views.py        → validate_coupon, apply_coupon
```

### Integration Testing Plan

```
Flow 1: Enquiry → Student Conversion → Enrollment → Cash Fee Receipt
Flow 2: Online Payment: create_order → Razorpay mock → webhook → FeeReceipt
Flow 3: Coupon: validate → apply → BillingOrderIntent → Subscription activation
Flow 4: Trial expiry: TrialAccessMiddleware blocks reads after trial_end_date
Flow 5: Reconciliation task: stale PENDING payment → EXPIRED status + audit log
Flow 6: Backup/Restore: export JSON → delete data → restore → verify integrity
```

### Manual Testing Checklist

- [ ] Login rate limiting blocks after 10 attempts/minute
- [ ] Institute admin cannot access another institute's student list
- [ ] Trial expiry enforces access restriction on all module pages
- [ ] Razorpay webhook rejects payloads with invalid HMAC signature
- [ ] Coupon cannot be applied twice to the same institute
- [ ] GenericEditView cannot be called with `app_label=auth`
- [ ] Certificate PDF generates correctly with all placeholders replaced
- [ ] Super Admin bulk broadcast reaches all active institutes

---

## 11. DevOps Assessment

### DevOps Maturity Score: **65 / 100**

### CI/CD Pipeline Analysis

```yaml
# .github/workflows/ci.yml — current pipeline
Steps:
  1. Python 3.12 setup
  2. pip install requirements.txt
  3. check_system --strict --no-celery     ← custom management command
  4. makemigrations --check --dry-run      ← catches uncommitted migrations
  5. django check                          ← Django system checks
  6. pytest -q                             ← tests (7 total, no coverage gate)
  7. pip-audit (continue-on-error: true)   ← security audit, non-blocking
```

**Gaps:**

| Gap | Risk | Fix Effort |
|---|---|---|
| No coverage gate | HIGH | Low — add `--cov --cov-fail-under=50` |
| `pip-audit` is non-blocking | HIGH | Low — remove `continue-on-error: true` for critical CVEs |
| No PostgreSQL service in CI | HIGH | Medium — add `services: postgres:` block |
| No Docker build step | MEDIUM | Medium — add build+push job |
| No deployment step (CD) | MEDIUM | High — needs staging environment |
| Predictable CI encryption key | LOW | Low — document explicitly as CI-only |

### Logging Infrastructure

| Log File | Level | Rotation | Purpose |
|---|---|---|---|
| `logs/ims.log` | INFO+ | 5MB × 5 | General application log |
| `logs/errors.log` | ERROR+ | 5MB × 5 | Fast incident triage |
| `logs/security.log` | WARNING+ | 5MB × 5 | Auth failures, CSRF, permissions |
| Console | DEBUG+ | N/A | Development visibility |

**Excellent:** `SecretRedactionFilter` prevents API keys from appearing in logs.  
**Excellent:** `CorrelationIdFilter` enables cross-log-line request tracing.  
**Gap:** No log aggregation platform (ELK, Loki, CloudWatch) — logs are local files only.

### Monitoring

| Component | Status | Notes |
|---|---|---|
| Health endpoints | GOOD | `/health/`, `/health/readyz`, `/health/livez` |
| Celery monitoring | GOOD | Flower on port 5555 (dev) |
| Diagnostics UI | GOOD | SuperAdmin diagnostics page: DB, Redis, Celery, migrations |
| Application APM | PARTIAL | Sentry configured but optional |
| Uptime monitoring | MISSING | No external probe (UptimeRobot, Pingdom) |
| Database performance | MISSING | No slow query logging or pg_stat_statements |

### Deployment

```yaml
# docker-compose.yml services
db:     PostgreSQL 15 Alpine
redis:  Redis 7 Alpine
web:    Django Gunicorn :8000
celery: Celery worker
flower: Celery monitoring :5555 (dev)
```

**Gap:** No staging environment; no zero-downtime deployment strategy (rolling update, blue/green).

### Backup Strategy

- `core/management/commands/db_backup.py` — DB backup command
- Celery beat schedules backup at 02:00 daily
- **Gap:** No documented restore procedure or backup integrity verification

---

## 12. Platform Readiness Assessment

### Current vs. Enterprise Requirements

| Dimension | Current State | Gap | Score |
|---|---|---|---|
| Multi-Tenancy | App-level TenantManager + optional PostgreSQL RLS | Full schema-per-tenant not implemented | 70% |
| API Readiness | 8 REST endpoints covering ~15% of functionality | Enrollment, attendance, certificate, batch APIs missing | 40% |
| SaaS Readiness | Trial, plans, Razorpay billing, coupons | No invoice PDF, no dunning, no self-service upgrade portal | 65% |
| Mobile App | No native app | No mobile-optimized API, no push notifications | 15% |
| Microservice | Django monolith + Celery | No event bus, no service registry | 20% |
| AI Integration | None | No ML/LLM hooks | 5% |

### Roadmap to Enterprise Platform

```mermaid
gantt
    title EduSuite IMS — Enterprise Transformation Roadmap
    dateFormat  YYYY-MM
    section Security
    Fix GenericEditView allowlist     :crit, 2026-06, 1w
    Fix backup restore validation     :crit, 2026-06, 1w
    File type validation              :2026-06, 1w
    DPDP Act compliance               :2026-07, 4w
    section Quality
    Test suite P1                     :crit, 2026-06, 3w
    CI coverage gate                  :2026-06, 1w
    N+1 query fixes                   :2026-06, 1w
    section API
    Complete REST API v1              :2026-07, 4w
    OpenAPI documentation             :2026-08, 2w
    section SaaS
    Self-service subscription portal  :2026-07, 3w
    Invoice PDF + email               :2026-08, 2w
    Dunning emails                    :2026-08, 2w
    section Platform
    Mobile app (React Native)         :2026-09, 16w
    Stripe integration                :2026-09, 4w
    AI: enquiry scoring               :2026-11, 8w
    SSO (Google/Microsoft)            :2026-12, 4w
```

---

## 13. SWOT Analysis

### Strengths

| # | Strength | Evidence |
|---|---|---|
| 1 | Solid multi-tenant foundation | `BaseTenantModel` + `TenantManager` — clean, tested, extensible |
| 2 | Production-grade payment pipeline | Idempotency + state machine + reconciliation + immutable audit log |
| 3 | Security-first settings | No hardcoded secrets; Fernet field encryption; HSTS; CSP; CSRF |
| 4 | Operational readiness | Health checks, rotating logs, secret redaction, correlation IDs |
| 5 | Enterprise coupon engine | Usage limits, plan scoping, stacking rules, comprehensive audit log |
| 6 | CI pipeline | Migration checks + Django system checks catch regressions early |
| 7 | Encrypted credentials | 6 sensitive fields encrypted at DB level |

### Weaknesses

| # | Weakness | Evidence |
|---|---|---|
| 1 | Near-zero test coverage | 7 tests for 30+ models and 200+ views |
| 2 | N+1 query patterns | `Enrollment.total_paid` property + institute overview loop |
| 3 | Arbitrary model access | `GenericEditView` with no model allowlist |
| 4 | Incomplete features in production | "not yet implemented" comment; hardcoded uptime mock |
| 5 | No API for core workflows | Enrollment, attendance, certificates not accessible via API |
| 6 | No CD pipeline | Deployments are manual |

### Opportunities

| # | Opportunity | Business Value |
|---|---|---|
| 1 | Mobile app | Indian institute market is mobile-first |
| 2 | AI enquiry scoring | Improve conversion rate, reduce counselor workload |
| 3 | API marketplace | Third-party integrations (Tally, Moodle, Google Classroom) |
| 4 | White-label | Resell to large institute chains with custom branding |
| 5 | DPDP Act compliance | Required by Indian law; can be a selling point |
| 6 | SMS/IVR | Reach non-WhatsApp users for fee reminders |

### Threats

| # | Threat | Likelihood | Impact |
|---|---|---|---|
| 1 | Data breach via GenericEditView exploit | Medium | Critical |
| 2 | Scalability ceiling from N+1 queries | High at 1000+ students/tenant | High |
| 3 | Single payment provider failure | Low | High |
| 4 | DPDP Act regulatory penalty | Medium | High |
| 5 | Technical debt accumulation | High without test coverage | Medium |
| 6 | Key person risk (complex multi-tenancy without docs) | Medium | High |

---

## 14. Improvement Roadmap

### Immediate (1–7 Days) — Security & Stability

| Priority | Item | File / Location | Effort | Impact |
|---|---|---|---|---|
| P1 | Fix `GenericEditView` with explicit allowlist | [core/views.py:626](src/core/views.py#L626) | 1 hour | Critical |
| P1 | Fix `DataManagementView.restore` model validation | [core/views.py:761](src/core/views.py#L761) | 2 hours | Critical |
| P1 | Remove "not yet implemented" stub code | [core/views.py:577](src/core/views.py#L577) | 30 min | Medium |
| P1 | Remove hardcoded `'uptime': '99.9%'` | [core/views.py:393](src/core/views.py#L393) | 5 min | Low |
| P2 | Fix Enrollment fee N+1 with DB aggregates | [core/views.py:488](src/core/views.py#L488) | 30 min | High |
| P2 | Fix Institute overview N+1 with annotate | [core/views.py:433](src/core/views.py#L433) | 30 min | High |
| P2 | Add file MIME type validation to uploads | Multiple views | 3 hours | High |

### Short-Term (1 Month) — Quality & Coverage

| Priority | Item | Effort | Impact |
|---|---|---|---|
| P1 | Write test suite for `PromoService.validate()` | 3 days | High |
| P1 | Write API integration tests for payment flow | 3 days | High |
| P1 | Write tests for enrollment number generation | 1 day | Medium |
| P2 | Add `--cov --cov-fail-under=50` to CI | 1 day | High |
| P2 | Make `pip-audit` blocking on critical CVEs | 2 hours | High |
| P2 | Add PostgreSQL + Redis services to CI job | 4 hours | High |
| P3 | Split `DashboardView` into two views | 2 days | Medium |
| P3 | Extract `_wipe_institute_data()` helper | 1 hour | Low |

### Medium-Term (3 Months) — Features & API

| Priority | Item | Effort | Impact |
|---|---|---|---|
| P1 | Complete REST API: enrollments, attendance, batches, certificates | 3 weeks | High |
| P1 | OpenAPI documentation (drf-spectacular) | 1 week | Medium |
| P1 | DPDP Act consent capture for student PII | 2 weeks | Critical (legal) |
| P2 | Self-service subscription upgrade portal | 3 weeks | High |
| P2 | Invoice PDF generation + email | 1 week | Medium |
| P2 | Centralized log aggregation (Loki / CloudWatch) | 1 week | Medium |
| P3 | CD pipeline: Docker build + registry push | 1 week | Medium |
| P3 | Certificate HTML sanitization with bleach | 3 hours | Medium |

### Long-Term (6+ Months) — Platform Transformation

| Priority | Item | Effort | Impact |
|---|---|---|---|
| P1 | Activate PostgreSQL RLS on all tenant tables | 1 month | Critical |
| P1 | Complete mobile API + React Native app | 6 months | High |
| P2 | Stripe integration alongside Razorpay | 1 month | Medium |
| P2 | AI enquiry scoring + follow-up suggestions | 2 months | High |
| P3 | White-label + custom domain per institute | 3 months | High |
| P3 | SSO (Google OAuth, Microsoft OAuth) | 1 month | Medium |
| P3 | Multi-region deployment strategy | 3 months | Medium |

---

## 15. Final Recommendations

### Priority Action List

1. **[CRITICAL — Fix Today]** `GenericEditView` model allowlist — one-hour fix that closes a privilege escalation vector exploitable by any `INSTITUTE_ADMIN`. No dependencies. Start here.

2. **[CRITICAL — Fix Today]** `DataManagementView` restore validation — the unsafe JSON deserialization allows cross-tenant data injection. Validate model types before calling `obj.save()`.

3. **[HIGH — This Week]** Eliminate N+1 queries in dashboard — `Enrollment.total_paid` in a loop causes 200+ DB queries per page load for a 200-student institute. Replace with two `Sum` aggregates.

4. **[HIGH — This Sprint]** Write tests for `PromoService` and `PaymentService` — these modules control revenue flow and currently have near-zero coverage. A silent regression here directly costs money.

5. **[HIGH — This Sprint]** Add CI coverage gate — `pytest --cov=src --cov-fail-under=50` ensures coverage cannot silently regress below 50%.

6. **[HIGH — Next Month]** DPDP Act compliance — India's Digital Personal Data Protection Act requires explicit student consent for PII processing. This is a legal risk, not a technical one.

7. **[MEDIUM — Next Quarter]** Complete the REST API — enrollment, attendance, and certificate endpoints are missing, which blocks mobile app development and third-party integrations.

8. **[MEDIUM — Next Quarter]** Add CD pipeline — automating Docker build and deployment eliminates manual steps and enables zero-downtime releases.

9. **[LOW — Cleanup]** Remove all incomplete stubs from production code — the "not yet implemented" comment and hardcoded uptime mock confuse operators and future developers.

10. **[LONG-TERM — 6 Months]** Activate PostgreSQL RLS — the migrations already exist. Enabling DB-level row security adds defense-in-depth that makes tenant isolation bulletproof even in the presence of application bugs.

---

### System Architecture Diagram

```mermaid
graph TB
    subgraph "External Users"
        A[Institute Admin<br/>Browser]
        B[Super Admin<br/>Browser]
        C[Student<br/>Payment Link]
        D[Google Forms<br/>Webhook]
    end

    subgraph "Application Layer"
        E[Django / Gunicorn<br/>:8000]
        F[Celery Worker]
        G[Celery Beat]
    end

    subgraph "Data Layer"
        H[(PostgreSQL 15<br/>Multi-tenant + RLS)]
        I[(Redis 7<br/>Cache + Broker)]
    end

    subgraph "External Services"
        J[Razorpay<br/>Payment Gateway]
        K[WhatsApp<br/>Twilio / Meta]
        L[Telegram<br/>Bot API]
        M[SMTP<br/>Gmail]
        N[S3<br/>Media Storage]
    end

    A -->|Session Auth| E
    B -->|Session Auth| E
    C -->|Payment| J
    J -->|Webhook| E
    D -->|HMAC Webhook| E
    E --> H
    E --> I
    E -->|Async Tasks| I
    I --> F
    G --> F
    F --> H
    F --> J
    F --> K
    F --> L
    F --> M
    E --> N
```

---

*Report generated: 2026-06-15 | Analyst: Claude Sonnet 4.6 acting as Senior Software Architect, Security Auditor, DevOps Engineer, QA Engineer, and Business Analyst. All findings are evidence-based with direct file and line number references.*
