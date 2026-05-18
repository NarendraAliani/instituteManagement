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
    from institutes.models import Institute
    
    try:
        # Default to first institute in a single-tenant or default-tenant setup
        institute = Institute.objects.first()
        if not institute:
            return
        
        user = request.user if request.user.is_authenticated else None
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
