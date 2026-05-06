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
    Deep infrastructure inspection. Only accessible by SuperAdmin.
    """
    return JsonResponse({
        "status": "ok",
        "database": check_database(),
        "redis": check_redis(),
        "celery": check_celery(),
        "rls": check_rls_isolation(request.user),
    })
