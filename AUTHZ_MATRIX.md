# EduSuite IMS — Authorization Coverage Matrix

**Part A deliverable for Work Order #2**
Generated: 2026-06-15. No code was modified to produce this document.

Legend: ✓ OK | ⚠️ GAP | — Not applicable

---

## 1. Public / Anonymous Routes (intentionally no auth)

| URL Pattern | View | Auth | Tenant-scoped | Notes |
|---|---|---|---|---|
| `/health/` | `health_check` | None | — | Load-balancer liveness. OK. |
| `/health/readyz` | `readiness_check` | None | — | k8s readiness probe. OK. |
| `/health/livez` | `liveness_check` | None | — | k8s liveness probe. OK. |
| `/robots.txt` | `serve` (static) | None | — | Static file. OK. |
| `/.well-known/security.txt` | `serve` (static) | None | — | Static file. OK. |
| `/sw.js` | `TemplateView` | None | — | PWA service worker. OK. |
| `/offline.html` | `TemplateView` | None | — | PWA offline page. OK. |
| `/login/` | Django `LoginView` | None | — | Auth entry-point. OK. |
| `/logout/` | Django `LogoutView` | None | — | OK. |
| `/admin/` | Django admin | Django admin auth | Per-model | OK. |
| `/` | `home_view` | None | — | Public landing page. OK. |
| `/signup/` | `signup_view` | None | — | Institute sign-up. OK. |
| `/demo-login/` | `demo_login_view` | None | — | Seeds and auto-logs in demo user. OK. |
| `/faq/` | `faq_view` | None | — | OK. |
| `/privacy-policy/` | `privacy_policy_view` | None | — | OK. |
| `/terms-of-service/` | `terms_of_service_view` | None | — | OK. |
| `/cookie-policy/` | `cookie_policy_view` | None | — | OK. |
| `/trial-expired/` | `trial_expired_view` | None | — | OK. |
| `/demo-request/` | `demo_request_view` | None | — | Lead capture. Must remain public. |
| `/api/v1/token/` | `CustomTokenView` | None (credential grant) | — | JWT obtain. OK. |
| `/api/v1/token/refresh/` | `TokenRefreshView` | JWT refresh token | — | JWT refresh. OK. |

---

## 2. HMAC / Secret-key Authenticated Webhooks (no session/JWT — correct by design)

| URL Pattern | View | Auth Mechanism | Tenant-scoped | Notes |
|---|---|---|---|---|
| `/finance/razorpay/webhook/` | `razorpay_webhook` | `@csrf_exempt` + HMAC two-phase signature (global secret then per-institute) | Resolved from order_id → institute FK | Signature checked BEFORE any DB reads. OK. ✓ |
| `/api/v1/payment/webhook/` | `payment_webhook` (billing) | `AllowAny` + `_is_valid_signature()` HMAC-SHA256 | Resolved from payload institute_id | Signature is first check; rejects 403 on mismatch. OK. ✓ |
| `/api/enquiry/webhook/<secret_key>/` | `EnquiryWebhookView` | Secret key in URL matched against `Institute.google_form_webhook_secret` | Resolved from secret key → institute | Google Form webhook. Key must match active institute. OK. ✓ |

---

## 3. SuperAdmin-Only Routes (SA check via decorator or mixin)

| URL Pattern | View | Auth Guard | Tenant-scoped | Notes |
|---|---|---|---|---|
| `/superadmin_settings.html` | `SuperAdminSettingsView` | `@method_decorator(user_passes_test(is_superadmin))` + `LoginRequiredMixin` | — (global config) | ✓ |
| `/diagnostics.html` | `DiagnosticsView` | `@method_decorator(user_passes_test(is_superadmin))` + `LoginRequiredMixin` | — | ✓ |
| `/institutes.html` | `InstituteListView` | `PermissionRequiredMixin(P.INSTITUTES_VIEW)` (SA-only perm) | — (all institutes) | ✓ |
| `/institute/toggle/<uuid>/` | `ToggleInstituteStatusView` | SA-only (verified via test log) | By URL pk | ✓ |
| `/subscription/approve/<int>/` | `ApproveSubscriptionView` | SA-only | By URL pk | ✓ |
| `/leads/` | `lead_list_view` | `@user_passes_test(is_superadmin)` | — (all leads) | ✓ |
| `/leads/status/` | `update_lead_status` | `@user_passes_test(is_superadmin)` | — | ✓ |
| `/leads/demo-status/` | `update_demo_status` | `@user_passes_test(is_superadmin)` | — | ✓ |
| `/leads/toggle/` | `toggle_lead_status` | `@user_passes_test(is_superadmin)` | — | ✓ |
| `/promotions/` | `PromoDashboardView` | `LoginRequiredMixin` + `SuperAdminOnlyMixin` | — (no tenant data) | ✓ |
| `/promotions/offers/new/` | `PromoOfferCreateView` | `LoginRequiredMixin` + `SuperAdminOnlyMixin` | — | ✓ |
| `/promotions/offers/<id>/generate-codes/` | `PromoCodeBulkGenerateView` | `LoginRequiredMixin` + `SuperAdminOnlyMixin` | — | ✓ |
| `/api/v1/health/` | `superadmin_health` | `[IsAuthenticated]` + `@role_required('superadmin')` | — (platform-wide) | ✓ |
| `/api/v1/payment/test-credentials/` | `test_razorpay_credentials` | `[IsAuthenticated]` + manual `is_superadmin` check | — | ✓ |
| `/api/v1/billing/coupons/analytics/` | `coupon_analytics` | `[IsAuthenticated]` + manual `_require_superadmin` check | — (platform-wide) | ✓ |

---

## 4. RBAC-Gated UI Views (PermissionRequiredMixin or equivalent)

| URL Pattern | View | Permission | Tenant-scoped | Notes |
|---|---|---|---|---|
| `/dashboard.html` | `DashboardView` | `LoginRequiredMixin` | Yes (by user.institute) | Dashboard.view implicit for all logged-in users. ✓ |
| `/users.html` | `UserListView` | `PermissionRequiredMixin(P.USERS_VIEW)` | Yes | IA sees own institute only. ✓ |
| `/students.html` | `StudentListView` | `PermissionRequiredMixin(P.STUDENTS_VIEW)` | Yes | ✓ |
| `/enrollments.html` | `EnrollmentListView` | `PermissionRequiredMixin(P.ENROLLMENTS_VIEW)` | Yes | ✓ |
| `/courses.html` | `CourseListView` | `PermissionRequiredMixin(P.COURSES_VIEW)` | Yes | ✓ |
| `/batches.html` | `BatchListView` | `PermissionRequiredMixin(P.BATCHES_VIEW)` | Yes | ✓ |
| `/faculty.html` | `FacultyListView` | `PermissionRequiredMixin(P.FACULTY_VIEW)` | Yes | ✓ |
| `/attendance.html` | `AttendanceListView` | `PermissionRequiredMixin(P.ATTENDANCE_VIEW)` | Yes | ✓ |
| `/enquiries.html` | `EnquiryListView` | `PermissionRequiredMixin(P.ENQUIRIES_VIEW)` | Yes | ✓ |
| `/idcards.html` | `IDCardListView` | `PermissionRequiredMixin(P.IDCARDS_VIEW)` | Yes | ✓ |
| `/idcard/pdf/<pk>/` | `IDCardPDFView` | `PermissionRequiredMixin(P.IDCARDS_VIEW)` | `get_object_or_404(pk, institute=user.institute)` | ✓ |
| `/certificates.html` | `CertificateListView` | `PermissionRequiredMixin(P.CERTIFICATES_VIEW)` | Yes | ✓ |
| `/certificate/preview/` | `CertificatePreviewView` | `PermissionRequiredMixin(P.CERTIFICATES_VIEW)` | Yes | ✓ |
| `/certificate/pdf/<pk>/` | `CertificatePDFView` | `PermissionRequiredMixin(P.CERTIFICATES_VIEW)` | `get_object_or_404(pk, institute=user.institute)` | ✓ |
| `/fees.html` | `EnrollmentFeeView` | `PermissionRequiredMixin(P.FEES_VIEW)` | Yes | ✓ |
| `/receipts.html` | `ReceiptListView` | `PermissionRequiredMixin(P.RECEIPTS_VIEW)` | Yes | ✓ |
| `/receipt/pdf/<pk>/` | `ReceiptPDFView` | `PermissionRequiredMixin(P.RECEIPTS_PDF)` | `get_object_or_404(pk, institute=user.institute)` | ✓ |
| `/expenses.html` | `ExpenseListView` | `PermissionRequiredMixin(P.EXPENSES_VIEW)` | Yes | ✓ |
| `/expense_categories.html` | `ExpenseCategoryListView` | `PermissionRequiredMixin(P.EXPENSE_CATEGORIES_VIEW)` | Yes | ✓ |
| `/payment_dashboard.html` | `PaymentDashboardView` | `PermissionRequiredMixin(P.PAYMENT_DASHBOARD_VIEW)` | SA sees all; others see own | ✓ |
| `/audit_logs.html` | `AuditLogListView` | `LoginRequiredMixin` + `dispatch()` → `has_perm(P.AUDIT_LOGS_VIEW)` | SA sees all; IA sees own | ✓ |
| `/institute_settings.html` | `InstituteSettingsView` | `PermissionRequiredMixin(P.INSTITUTE_SETTINGS_VIEW)` | Yes | ✓ |
| `/subscription.html` | `SubscriptionView` | `PermissionRequiredMixin(P.SUBSCRIPTION_VIEW)` | Yes | ✓ |
| `/upgrade-plan/` | `UpgradePlanView` | `PermissionRequiredMixin(P.SUBSCRIPTION_VIEW)` | Yes | ✓ |
| `/data_management.html` | `DataManagementView` | `RoleRequiredMixin(['INSTITUTE_ADMIN'])` | Yes | ✓ |
| `/action/edit/<app>/<model>/<pk>/` | `GenericEditView` | `LoginRequiredMixin` + ALLOWED_GENERIC_MODELS allowlist + SA-only for Institute/PaymentGatewayConfig | TenantManager filter | ✓ |
| `/action/delete/<app>/<model>/<pk>/` | `GenericDeleteView` | `LoginRequiredMixin` + ALLOWED_GENERIC_MODELS allowlist | TenantManager filter | ✓ |
| `/notifications.html` | `NotificationView` | `LoginRequiredMixin` | Yes (by user.institute) | Low-sensitivity. ✓ |
| `/suggestions.html` | `SuggestionView` | `LoginRequiredMixin` | Yes | ✓ |
| `/system-notifications.html` | `SystemNotificationView` | `LoginRequiredMixin` | Yes | ✓ |
| `/clear-notifications/` | `clear_notifications` | `LoginRequiredMixin` | Yes | ✓ |

---

## 5. Import / Export Routes

| URL Pattern | View | Auth Guard | Tenant-scoped | Notes |
|---|---|---|---|---|
| `/import/students/template/` | `StudentTemplateDownloadView` | `LoginRequiredMixin` | — | Template download. ✓ |
| `/import/students/upload/` | `StudentImportView` | `LoginRequiredMixin` | `request.user.institute` | ✓ |
| `/import/enquiries/template/` | `EnquiryTemplateDownloadView` | `LoginRequiredMixin` | — | ✓ |
| `/import/enquiries/upload/` | `EnquiryImportView` | `LoginRequiredMixin` | `request.user.institute` | ✓ |
| `/import/courses/template/` | `CourseTemplateDownloadView` | `LoginRequiredMixin` | — | ✓ |
| `/import/courses/upload/` | `CourseImportView` | `LoginRequiredMixin` | `request.user.institute` | ✓ |
| `/import/batches/template/` | `BatchTemplateDownloadView` | `LoginRequiredMixin` | — | ✓ |
| `/import/batches/upload/` | `BatchImportView` | `LoginRequiredMixin` | `request.user.institute` | ✓ |
| `/import/enrollments/template/` | `EnrollmentTemplateDownloadView` | `LoginRequiredMixin` | — | ✓ |
| `/import/enrollments/upload/` | `EnrollmentImportView` | `LoginRequiredMixin` | `request.user.institute` | ✓ |
| `/import/fees/template/` | `FeesTemplateDownloadView` | `LoginRequiredMixin` | — | ✓ |
| `/import/fees/upload/` | `FeesImportView` | `LoginRequiredMixin` | `request.user.institute` | ✓ |
| `/import/expenditure/template/` | `ExpenditureTemplateDownloadView` | `LoginRequiredMixin` | — | ✓ |
| `/import/expenditure/upload/` | `ExpenditureImportView` | `LoginRequiredMixin` | `request.user.institute` | ✓ |
| `/import/attendance/template/` | `AttendanceTemplateDownloadView` | `LoginRequiredMixin` | — | ✓ |
| `/import/attendance/upload/` | `AttendanceImportView` | `LoginRequiredMixin` | `request.user.institute` | ✓ |
| `/export/students/` | `StudentExportView` | `LoginRequiredMixin` | `request.user.institute` | ✓ |
| `/export/enquiries/` | `EnquiryExportView` | `LoginRequiredMixin` | `request.user.institute` | ✓ |
| `/export/courses/` | `CourseExportView` | `LoginRequiredMixin` | `request.user.institute` | ✓ |
| `/export/batches/` | `BatchExportView` | `LoginRequiredMixin` | `request.user.institute` | ✓ |
| `/export/enrollments/` | `EnrollmentExportView` | `LoginRequiredMixin` | `request.user.institute` | ✓ |
| `/export/fees/` | `FeesExportView` | `LoginRequiredMixin` | `request.user.institute` | ✓ |
| `/export/expenditure/` | `ExpenditureExportView` | `LoginRequiredMixin` | `request.user.institute` | ✓ |
| `/export/attendance/` | `AttendanceExportView` | `LoginRequiredMixin` | `request.user.institute` | ✓ |
| `/export/faculty/` | `FacultyExportView` | `LoginRequiredMixin` | `request.user.institute` | ✓ |
| `/export/categories/` | `CategoryExportView` | `LoginRequiredMixin` | `request.user.institute` | ✓ |

---

## 6. API v1 — DRF Viewsets

| URL Pattern | View | Auth Guard | Role Gate | Tenant-scoped | Notes |
|---|---|---|---|---|---|
| `/api/v1/students/` (all methods) | `StudentViewSet` | `[IsAuthenticated]` | **NONE** ⚠️ | `get_queryset()` filters by `user.institute` | STUDENT role can call full CRUD on students. GAP. |
| `/api/v1/fees/` (GET) | `FeeReceiptViewSet` | `[IsAuthenticated]` | **NONE** ⚠️ | `get_queryset()` filters by `user.institute` | STUDENT role can list all institute fee receipts. GAP. |

---

## 7. API v1 — Function Views

| URL Pattern | View | Auth Guard | Role Gate | Tenant-scoped | Notes |
|---|---|---|---|---|---|
| `/api/v1/docs/` | `api_documentation` | `[IsAuthenticated]` | None | — | Doc listing only; not sensitive. ✓ |
| `/api/v1/health/` | `superadmin_health` | `[IsAuthenticated]` + `@role_required('superadmin')` | SA-only | — | ✓ |
| `/api/v1/payment/create-order/` | `create_order` | `[IsAuthenticated]` | **NONE** ⚠️ | `user.institute` | Any auth'd user (incl. STUDENT) can initiate a SaaS billing order. Should be IA-only. GAP. |
| `/api/v1/payment/webhook/` | `payment_webhook` | `AllowAny` + HMAC | — | Resolved from payload | ✓ |
| `/api/v1/payment/test-credentials/` | `test_razorpay_credentials` | `[IsAuthenticated]` + manual SA check | SA-only | — | ✓ |
| `/api/v1/finance/audit-log/<id>/` | `get_payment_audit_log` | `[IsAuthenticated]` | **NONE** ⚠️ | `get_object_or_404(id, institute=user.institute)` for non-SA | Any auth'd user can see payment audit logs. GAP. |
| `/api/v1/billing/coupons/validate/` | `validate_coupon` | `[IsAuthenticated]` | **NONE** ⚠️ | `user.institute` required | STUDENT can call coupon validation (rate-limited; low risk, but wrong). GAP. |
| `/api/v1/billing/coupons/apply/` | `apply_coupon` | `[IsAuthenticated]` | **NONE** ⚠️ | `user.institute` required | STUDENT can create a promo redemption record for a billing coupon. GAP. |
| `/api/v1/billing/coupons/analytics/` | `coupon_analytics` | `[IsAuthenticated]` + manual SA check | SA-only | — | ✓ |
| `/api/v1/billing/coupons/track/` | `track_coupon_event` | `[IsAuthenticated]` | None | `user.institute` | Analytics telemetry only; no state impact. Acceptable. |
| `/api/v1/token/` | `CustomTokenView` | None (credential grant) | — | — | ✓ |
| `/api/v1/token/refresh/` | `TokenRefreshView` | JWT refresh token | — | — | ✓ |

---

## 8. Communications & Finance Razorpay UI Routes

| URL Pattern | View | Auth Guard | Role Gate | Tenant-scoped | Notes |
|---|---|---|---|---|---|
| `/communications/` | `CommunicationDashboardView` | `LoginRequiredMixin` | **NONE** ⚠️ | None visible in view | Any logged-in user (STUDENT) can view communications dashboard. Missing `P.COMMUNICATIONS_VIEW`. GAP. |
| `/finance/razorpay/order/<enrollment_id>/` | `create_razorpay_order` | `@login_required` | **NONE** ⚠️ | `Enrollment` via `institute=user.institute` | Any logged-in user can initiate a Razorpay payment for a fee. Need `P.FEES_ADD`. GAP. |
| `/finance/razorpay/verify/` | `verify_razorpay_payment` | `@login_required` + `@csrf_exempt` | **NONE** ⚠️ | `OnlinePayment` via order_id | Any logged-in user can POST payment verification. `@csrf_exempt` required (Razorpay callback). Need `P.FEES_ADD`. GAP. |

---

## 9. Infrastructure / Diagnostic Routes

| URL Pattern | View | Current Auth | Notes |
|---|---|---|---|
| `/verify-integrity.html` | `verify_production_integrity` | `@login_required` + `@user_passes_test(is_superadmin)` | ✓ Correctly SA-gated. Initial audit missed the decorators — corrected. |
| `/diagnostics.json` | `diagnostics_json` | `@login_required` + `@user_passes_test(is_superadmin)` | ✓ Correctly SA-gated. Initial audit missed the decorators — corrected. |

---

## 10. Code-level Data Integrity Issues

| Location | Issue | Impact |
|---|---|---|
| `core/utils.py:26` — `log_activity()` | `Institute.objects.first()` used as fallback for audit log attribution | In multi-tenant, audit logs for requests may be attributed to the alphabetically first institute instead of the user's institute. Not a security gap but a data integrity bug. |
| `students/models.py:204` — `Enrollment.total_paid` property + `core/import_export.py:524` | `total_paid` is a `@property` that hits the DB (FeeReceipt aggregate); called per row in CSV export loop | N+1 queries on large exports. Not a security gap but a performance bug. |

---

## Summary of Confirmed Gaps (Part B targets)

### HIGH — Incorrect role access
| # | Location | Gap | Fix |
|---|---|---|---|
| B1 | `communications/views.py` `CommunicationDashboardView` | `LoginRequiredMixin` only — STUDENT can access | Add `PermissionRequiredMixin(P.COMMUNICATIONS_VIEW)` |
| B2 | `api/v1/views.py` `StudentViewSet` | `[IsAuthenticated]` — STUDENT can CRUD other students | Add `HasPermission`, set `required_permission = P.STUDENTS_VIEW` |
| B3 | `api/v1/views.py` `FeeReceiptViewSet` | `[IsAuthenticated]` — STUDENT can list all institute receipts | Add `HasPermission`, set `required_permission = P.RECEIPTS_VIEW` |
| B4 | `api/v1/payment_views.py` `create_order` | `[IsAuthenticated]` — STUDENT can initiate SaaS billing orders | Add `HasPermission`, `required_permission = P.SUBSCRIPTION_VIEW` |
| B5 | `api/v1/payment_views.py` `get_payment_audit_log` | `[IsAuthenticated]` — STUDENT can read payment audit logs | Add `HasPermission`, `required_permission = P.PAYMENT_DASHBOARD_VIEW` |
| B6 | `api/v1/promo_views.py` `validate_coupon` / `apply_coupon` | `[IsAuthenticated]` — STUDENT can interact with SaaS billing coupons | Add `HasPermission`, `required_permission = P.SUBSCRIPTION_VIEW` |
| B7 | `finance/views_razorpay.py` `create_razorpay_order` | `@login_required` — any auth'd user can initiate fee payment | Add `@permission_required(P.FEES_ADD)` |
| B8 | `finance/views_razorpay.py` `verify_razorpay_payment` | `@login_required` — any auth'd user can call verify | Add `@permission_required(P.FEES_ADD)` (keep `@csrf_exempt`) |

### MEDIUM — Infrastructure endpoints (corrected: already guarded)
| # | Location | Finding | Status |
|---|---|---|---|
| B9 | `core/views.py` `verify_production_integrity` | Initial audit missed `@login_required` + `@user_passes_test(is_superadmin)` at lines 61-62 | ✓ Already correctly guarded. No fix needed. |
| B10 | `core/views.py` `diagnostics_json` | Initial audit missed decorators at lines 290-291 | ✓ Already correctly guarded. No fix needed. |

### LOW — Data integrity (not security)
| # | Location | Issue | Fix |
|---|---|---|---|
| B11 | `core/utils.py:26` `log_activity()` | `Institute.objects.first()` — wrong tenant in audit logs | Use `getattr(request, 'user', None)` → `user.institute` if authenticated, else skip |

---

## What is Intentionally Not Gated (per Work Order constraints)

The following routes must remain publicly accessible and were confirmed as intentionally unauthenticated:

- All public landing / marketing pages (`/`, `/signup/`, `/faq/`, etc.)
- `/demo-request/` — lead capture
- `/demo-login/` — trial onboarding
- Razorpay billing webhook `/api/v1/payment/webhook/` — authenticated by HMAC only ✓
- Finance Razorpay webhook `/finance/razorpay/webhook/` — authenticated by HMAC two-phase ✓
- Google Form enquiry webhook `/api/enquiry/webhook/<secret_key>/` — authenticated by URL secret ✓

---

*Part B (gap closure) and Part C (adversarial tests) proceed after this document is reviewed.*
