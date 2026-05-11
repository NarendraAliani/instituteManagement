from django.http import JsonResponse
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from core.permissions import role_required
from core.health import check_database, check_redis, check_celery, check_rls_isolation

def public_health(request):
    """
    Basic health endpoint for load balancers.
    Fast, no DB required, purely indicates the web container is alive.
    """
    return JsonResponse({"status": "ok"})

@api_view(['GET'])
@permission_classes([IsAuthenticated])
@role_required('superadmin')
def superadmin_health(request):
    """
    Deep infrastructure inspection with payment metrics. Only accessible by SuperAdmin.
    """
    from finance.models import OnlinePayment, FailedWebhookLog
    from django.utils import timezone
    from datetime import timedelta
    
    last_24h = timezone.now() - timedelta(hours=24)
    success_count = OnlinePayment.all_objects.filter(status='SUCCESS', created_at__gt=last_24h).count()
    failed_count = OnlinePayment.all_objects.filter(status='FAILED', created_at__gt=last_24h).count()
    
    return JsonResponse({
        "status": "ok",
        "database": check_database(),
        "redis": check_redis(),
        "celery": check_celery(),
        "rls": check_rls_isolation(request.user),
        "payments_24h": {
            "success": success_count,
            "failed": failed_count,
            "success_rate": f"{(success_count / (success_count + failed_count) * 100) if (success_count + failed_count) > 0 else 100:.1f}%"
        },
        "dlq_size": FailedWebhookLog.all_objects.filter(is_resolved=False).count()
    })
