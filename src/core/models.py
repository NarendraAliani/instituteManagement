import uuid
from django.db import models

from core.tenant import get_current_institute, get_tenant_bypass

class TenantQuerySet(models.QuerySet):
    def get_queryset(self):
        qs = super().get_queryset()
        if get_tenant_bypass():
            return qs
        institute = get_current_institute()
        if institute:
            return qs.filter(institute=institute)
        # If no institute and not bypass (e.g. malformed user), return nothing to be safe
        return qs.none()

class TenantManager(models.Manager):
    def get_queryset(self):
        qs = TenantQuerySet(self.model, using=self._db)
        if get_tenant_bypass():
            return qs
        institute = get_current_institute()
        if institute:
            return qs.filter(institute=institute)
        return qs.none()

class BaseTenantModel(models.Model):
    """
    Abstract Base Model that enforces multi-tenancy.
    """
    institute = models.ForeignKey('institutes.Institute', on_delete=models.CASCADE, related_name='%(class)s_records')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = TenantManager()
    all_objects = models.Manager()

    class Meta:
        abstract = True

from django.conf import settings

class AuditLog(BaseTenantModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    module = models.CharField(max_length=100)
    action = models.CharField(max_length=50) # e.g. 'CREATE', 'UPDATE', 'DELETE'
    description = models.TextField()
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    
    def __str__(self):
        return f"{self.user} - {self.action} {self.module} at {self.created_at}"

class Suggestion(BaseTenantModel):
    """Suggestions from Institutes to Super Admin."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    description = models.TextField()
    screenshot = models.ImageField(upload_to='suggestions/screenshots/', null=True, blank=True)
    status = models.CharField(max_length=20, choices=[
        ('Pending', 'Pending'), 
        ('Reviewed', 'Reviewed'), 
        ('Implemented', 'Implemented')
    ], default='Pending')
    is_read = models.BooleanField(default=False)

    def __str__(self):
        return self.title

class SystemNotification(models.Model):
    """Global notifications from Super Admin to Institutes."""
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    message = models.TextField()
    image = models.ImageField(upload_to='notifications/images/', null=True, blank=True)
    target_institutes = models.ManyToManyField('institutes.Institute', blank=True, related_name='received_notifications', help_text="Empty means ALL institutes")
    read_by = models.ManyToManyField('institutes.Institute', blank=True, related_name='read_notifications')
    is_global = models.BooleanField(default=True, help_text="If true, visible to all institutes regardless of targets")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title

class SystemMetrics(models.Model):
    """
    Precomputed daily snapshots of global system metrics for the SuperAdmin Dashboard.
    Prevents heavy aggregation queries on the dashboard load.
    """
    date = models.DateField(unique=True)
    total_students = models.IntegerField(default=0)
    total_revenue = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    active_institutes = models.IntegerField(default=0)
    
    class Meta:
        ordering = ['-date']

    def __str__(self):
        return f"Metrics for {self.date}"

class SaaSAnalytics(models.Model):
    """
    Tracks critical onboarding and conversion events.
    """
    EVENT_TYPES = [
        ('DEMO_SESSION', 'Demo Session Started'),
        ('TRIAL_SIGNUP', 'Trial Signup'),
        ('CONVERSION', 'Converted to Pro'),
        ('TRIAL_EXPIRY', 'Trial Expired'),
        ('PAGE_VISIT', 'Page Visit'),
    ]
    
    event_type = models.CharField(max_length=50, choices=EVENT_TYPES)
    institute = models.ForeignKey('institutes.Institute', on_delete=models.SET_NULL, null=True, blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "SaaS Analytics"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.event_type} - {self.created_at}"
