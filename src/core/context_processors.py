from core.models import Suggestion, SystemNotification
from django.db.models import Q

def notification_counts(request):
    if not request.user.is_authenticated:
        return {}
    
    counts = {
        'unread_suggestions_count': 0,
        'unread_system_notifications_count': 0
    }
    
    if request.user.is_superadmin:
        # Super Admin sees Suggestions that haven't been opened yet
        counts['unread_suggestions_count'] = Suggestion.objects.filter(is_read=False).count()
    else:
        # Institute sees SystemNotifications targeted to them that they haven't read
        if request.user.institute:
            counts['unread_system_notifications_count'] = SystemNotification.objects.filter(
                Q(is_global=True) | Q(target_institutes=request.user.institute)
            ).exclude(read_by=request.user.institute).distinct().count()
            
    return counts
