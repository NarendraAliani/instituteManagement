import logging
from datetime import date
from django.core.cache import cache
from django.db.models import Sum
from celery import shared_task
from students.models import Student
from institutes.models import Institute
from finance.models import FeeReceipt
from core.models import SystemMetrics

logger = logging.getLogger(__name__)

@shared_task
def update_global_metrics():
    """
    Computes real-time global metrics and caches them to prevent heavy DB load on Dashboard.
    Runs frequently (e.g. every 5 minutes).
    """
    total_revenue = FeeReceipt.objects.aggregate(total=Sum('amount'))['total'] or 0

    data = {
        "total_students": Student.objects.count(),
        "total_revenue": float(total_revenue),
        "active_institutes": Institute.objects.filter(is_active=True).count(),
        "total_institutes": Institute.objects.count()
    }
    cache.set("global_metrics", data, timeout=300)
    return "Global metrics updated"

@shared_task
def generate_daily_metrics():
    """
    Takes a snapshot of the current metrics and saves it for historical trends.
    Runs daily at midnight.
    """
    total_revenue = FeeReceipt.objects.aggregate(total=Sum('amount'))['total'] or 0
    
    SystemMetrics.objects.update_or_create(
        date=date.today(),
        defaults={
            'total_students': Student.objects.count(),
            'total_revenue': total_revenue,
            'active_institutes': Institute.objects.filter(is_active=True).count()
        }
    )
    return "Daily metrics snapshot generated"
