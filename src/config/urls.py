from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path, include
from django.views.generic import TemplateView
from django.shortcuts import redirect
from django.views.static import serve
from django.conf import settings as django_settings
import os

from core.views import (
    DashboardView, GenericEditView, GenericDeleteView, NotificationView, 
    AuditLogListView, DataManagementView, SuggestionView, SystemNotificationView,
    clear_notifications, verify_production_integrity, SuperAdminSettingsView,
    DiagnosticsView, diagnostics_json
)
from institutes.views import (
    InstituteListView,
    ToggleInstituteStatusView,
    ApproveSubscriptionView,
    InstituteSettingsView,
    SubscriptionView,
    UpgradePlanView,
)
from accounts.views import UserListView
from academics.views import CourseListView, BatchListView, FacultyListView
from students.views import (
    StudentListView, EnrollmentListView, AttendanceListView,
    IDCardListView, IDCardPDFView, CertificateListView, CertificatePDFView, CertificatePreviewView,
    EnquiryListView, EnquiryWebhookView
)
from finance.views import (
    EnrollmentFeeView, ReceiptListView, ReceiptPDFView, ExpenseListView, 
    ExpenseCategoryListView, PaymentDashboardView
)
from finance.views_razorpay import create_razorpay_order, verify_razorpay_payment
from core.import_export import (
    StudentTemplateDownloadView, StudentImportView, StudentExportView,
    EnquiryTemplateDownloadView, EnquiryImportView, EnquiryExportView,
    CourseTemplateDownloadView, CourseImportView, CourseExportView,
    BatchTemplateDownloadView, BatchImportView, BatchExportView,
    EnrollmentTemplateDownloadView, EnrollmentImportView, EnrollmentExportView,
    FeesTemplateDownloadView, FeesImportView, FeesExportView,
    ExpenditureTemplateDownloadView, ExpenditureImportView, ExpenditureExportView,
    AttendanceTemplateDownloadView, AttendanceImportView, AttendanceExportView,
    FacultyExportView, CategoryExportView,
)

from core.health import health_check
from core.health import readiness_check, liveness_check
from promotions import urls as promo_urls

urlpatterns = [
    path('health/', health_check, name='health_check'),
    path('health/readyz', readiness_check, name='readyz'),
    path('health/livez', liveness_check, name='livez'),
    path('admin/', admin.site.urls),

    # ── Well-known / crawl files ─────────────────────────────────────────
    path('robots.txt', serve, {
        'path': 'robots.txt',
        'document_root': os.path.join(django_settings.BASE_DIR, 'static'),
    }, name='robots_txt'),
    path('.well-known/security.txt', serve, {
        'path': 'security.txt',
        'document_root': os.path.join(django_settings.BASE_DIR, 'static'),
    }, name='security_txt'),
    
    # Auth
    path('login/', auth_views.LoginView.as_view(template_name='accounts/login.html', redirect_authenticated_user=True), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='login'), name='logout'),

    # Public Landing Page
    path('', include('public.urls')),
    
    # PWA Routes
    path('sw.js', TemplateView.as_view(template_name='sw.js', content_type='application/javascript'), name='sw'),
    path('offline.html', TemplateView.as_view(template_name='offline.html'), name='offline'),
    
    path('action/edit/<str:app_label>/<str:model_name>/<str:pk>/', GenericEditView.as_view(), name='generic_edit'),
    path('action/delete/<str:app_label>/<str:model_name>/<str:pk>/', GenericDeleteView.as_view(), name='generic_delete'),
    
    # UI Templates Routing via mapped Django Apps
    path('dashboard.html', DashboardView.as_view(), name='dashboard'),
    path('institutes.html', InstituteListView.as_view(), name='institutes'),
    path('institute/toggle/<uuid:pk>/', ToggleInstituteStatusView.as_view(), name='toggle_institute'),
    path('subscription/approve/<int:pk>/', ApproveSubscriptionView.as_view(), name='approve_subscription'),
    path('institute_settings.html', InstituteSettingsView.as_view(), name='institute_settings'),
    path('subscription.html', SubscriptionView.as_view(), name='subscription'),
    path('upgrade-plan/', UpgradePlanView.as_view(), name='upgrade_plan'),
    path('enquiries.html', EnquiryListView.as_view(), name='enquiries'),
    path('expenses.html', ExpenseListView.as_view(), name='expenses'),
    path('expense_categories.html', ExpenseCategoryListView.as_view(), name='expense_categories'),
    path('students.html', StudentListView.as_view(), name='students'),
    path('users.html', UserListView.as_view(), name='users'),
    
    # Wired Modules
    path('courses.html', CourseListView.as_view(), name='courses'),
    path('batches.html', BatchListView.as_view(), name='batches'),
    path('enrollments.html', EnrollmentListView.as_view(), name='enrollments'),
    path('fees.html', EnrollmentFeeView.as_view(), name='fees'),
    path('receipts.html', ReceiptListView.as_view(), name='receipts'),
    path('receipt/pdf/<int:pk>/', ReceiptPDFView.as_view(), name='receipt_pdf'),
    path('attendance.html', AttendanceListView.as_view(), name='attendance'),
    path('faculty.html', FacultyListView.as_view(), name='faculty'),
    path('payment_dashboard.html', PaymentDashboardView.as_view(), name='payment_dashboard'),
    path('idcards.html', IDCardListView.as_view(), name='idcards'),
    path('idcard/pdf/<int:pk>/', IDCardPDFView.as_view(), name='idcard_pdf'),
    path('certificates.html', CertificateListView.as_view(), name='certificates'),
    path('certificate/preview/', CertificatePreviewView.as_view(), name='certificate_preview'),
    path('certificate/pdf/<int:pk>/', CertificatePDFView.as_view(), name='certificate_pdf'),
    path('notifications.html', NotificationView.as_view(), name='notifications'),
    path('suggestions.html', SuggestionView.as_view(), name='suggestions'),
    path('system-notifications.html', SystemNotificationView.as_view(), name='system_notifications'),
    path('clear-notifications/', clear_notifications, name='clear_notifications'),
    path('audit_logs.html', AuditLogListView.as_view(), name='audit_logs'),
    path('data_management.html', DataManagementView.as_view(), name='data_management'),
    path('verify-integrity.html', verify_production_integrity, name='verify_integrity'),
    path('superadmin_settings.html', SuperAdminSettingsView.as_view(), name='superadmin_settings'),
    path('diagnostics.html', DiagnosticsView.as_view(), name='diagnostics'),
    path('diagnostics.json', diagnostics_json, name='diagnostics_json'),
    
    # Razorpay Payments
    path('finance/razorpay/order/<int:enrollment_id>/', create_razorpay_order, name='razorpay_create_order'),
    path('finance/razorpay/verify/', verify_razorpay_payment, name='razorpay_verify_payment'),
    path('finance/razorpay/webhook/', include('finance.webhooks_urls')),
    
    # API Endpoints
    path('communications/', include('communications.urls')),
    path('api/v1/', include('api.v1.urls')),
    path('', include(promo_urls)),
    path('api/enquiry/webhook/<str:secret_key>/', EnquiryWebhookView.as_view(), name='enquiry_webhook'),

    # ── Import / Export ─────────────────────────────────────────────────────
    # Students
    path('import/students/template/', StudentTemplateDownloadView.as_view(), name='student_template'),
    path('import/students/upload/',   StudentImportView.as_view(),           name='student_import'),
    # Enquiries
    path('import/enquiries/template/', EnquiryTemplateDownloadView.as_view(), name='enquiry_template'),
    path('import/enquiries/upload/',   EnquiryImportView.as_view(),           name='enquiry_import'),
    # Courses
    path('import/courses/template/', CourseTemplateDownloadView.as_view(), name='course_template'),
    path('import/courses/upload/',   CourseImportView.as_view(),           name='course_import'),
    # Batches
    path('import/batches/template/', BatchTemplateDownloadView.as_view(), name='batch_template'),
    path('import/batches/upload/',   BatchImportView.as_view(),           name='batch_import'),
    # Enrollments
    path('import/enrollments/template/', EnrollmentTemplateDownloadView.as_view(), name='enrollment_template'),
    path('import/enrollments/upload/',   EnrollmentImportView.as_view(),           name='enrollment_import'),
    # Fees
    path('import/fees/template/', FeesTemplateDownloadView.as_view(), name='fees_template'),
    path('import/fees/upload/',   FeesImportView.as_view(),           name='fees_import'),
    # Expenditure
    path('import/expenditure/template/', ExpenditureTemplateDownloadView.as_view(), name='expenditure_template'),
    path('import/expenditure/upload/',   ExpenditureImportView.as_view(),           name='expenditure_import'),
    # Attendance
    path('import/attendance/template/', AttendanceTemplateDownloadView.as_view(), name='attendance_template'),
    path('import/attendance/upload/',   AttendanceImportView.as_view(),           name='attendance_import'),

    # ── Full Exports ─────────────────────────────────────────────────────────
    path('export/students/',    StudentExportView.as_view(),    name='student_export'),
    path('export/enquiries/',   EnquiryExportView.as_view(),   name='enquiry_export'),
    path('export/courses/',     CourseExportView.as_view(),     name='course_export'),
    path('export/batches/',     BatchExportView.as_view(),     name='batch_export'),
    path('export/enrollments/', EnrollmentExportView.as_view(), name='enrollment_export'),
    path('export/fees/',        FeesExportView.as_view(),        name='fees_export'),
    path('export/expenditure/', ExpenditureExportView.as_view(), name='expenditure_export'),
    path('export/attendance/',  AttendanceExportView.as_view(),  name='attendance_export'),
    path('export/faculty/',     FacultyExportView.as_view(),     name='faculty_export'),
    path('export/categories/',  CategoryExportView.as_view(),    name='category_export'),
]

from django.conf import settings
from django.conf.urls.static import static

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
