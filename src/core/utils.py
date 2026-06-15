import logging
from django.utils import timezone

logger = logging.getLogger(__name__)

def get_client_ip(request):
    """
    Utility function to extract the real IP address from the request.
    """
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0]
    else:
        ip = request.META.get('REMOTE_ADDR')
    return ip

def log_activity(request, module, action, description):
    """
    Utility to create an AuditLog record.
    """
    from core.models import AuditLog

    try:
        user = getattr(request, 'user', None)
        institute = getattr(user, 'institute', None) if user and getattr(user, 'is_authenticated', False) else None
        if not institute:
            return

        ip_address = get_client_ip(request)
        correlation_id = getattr(request, "correlation_id", None)

        AuditLog.objects.create(
            institute=institute,
            user=user,
            module=module,
            action=action,
            description=(f"[cid:{correlation_id}] " if correlation_id else "") + description,
            ip_address=ip_address
        )
    except Exception as e:
        logger.error(f"Failed to log activity: {str(e)}")
