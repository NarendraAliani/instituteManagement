from django.contrib import admin
from django.urls import path
from django.views.generic import TemplateView
from django.shortcuts import redirect

from core.views import DashboardView
from institutes.views import InstituteListView
from students.views import StudentListView

urlpatterns = [
    path('admin/', admin.site.urls),
    # Redirect root to dashboard
    path('', lambda request: redirect('dashboard.html')),
    
    # UI Templates Routing via mapped Django Apps
    path('dashboard.html', DashboardView.as_view(), name='dashboard'),
    path('institutes.html', InstituteListView.as_view(), name='institutes'),
    path('students.html', StudentListView.as_view(), name='students'),
    
    # Static fallbacks for remaining modules currently being wired
    path('users.html', TemplateView.as_view(template_name='users.html')),
    path('courses.html', TemplateView.as_view(template_name='courses.html')),
    path('batches.html', TemplateView.as_view(template_name='batches.html')),
    path('enrollments.html', TemplateView.as_view(template_name='enrollments.html')),
    path('fees.html', TemplateView.as_view(template_name='fees.html')),
    path('receipts.html', TemplateView.as_view(template_name='receipts.html')),
    path('attendance.html', TemplateView.as_view(template_name='attendance.html')),
    path('faculty.html', TemplateView.as_view(template_name='faculty.html')),
    path('idcards.html', TemplateView.as_view(template_name='idcards.html')),
    path('certificates.html', TemplateView.as_view(template_name='certificates.html')),
    path('notifications.html', TemplateView.as_view(template_name='notifications.html')),
    path('audit_logs.html', TemplateView.as_view(template_name='audit_logs.html')),
]
