from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.core.cache import cache
from students.models import Student, Enquiry, Enrollment
from academics.models import Batch, Course, Faculty
from finance.models import FeeReceipt, Expense

# We'll listen to any models that affect the dashboard calculations
TRACKED_MODELS = [
    Student, Enquiry, Enrollment, Batch, Course, Faculty, FeeReceipt, Expense
]

for model in TRACKED_MODELS:
    @receiver(post_save, sender=model)
    @receiver(post_delete, sender=model)
    def invalidate_dashboard_cache(sender, instance, **kwargs):
        """
        Invalidates the dashboard cache for the specific institute when data changes.
        """
        if hasattr(instance, 'institute') and instance.institute:
            cache_key = f'dashboard_institute_{instance.institute.id}'
            cache.delete(cache_key)
            
        # Always invalidate the global superadmin dashboard just in case
        cache.delete('dashboard_global_superadmin')
