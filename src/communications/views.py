from django.views.generic import ListView
from django.contrib.auth.mixins import LoginRequiredMixin

from core.permissions import PermissionRequiredMixin
from core.rbac import P
from .models import CommunicationLog, CommunicationTemplate, WhatsAppProvider

class CommunicationDashboardView(PermissionRequiredMixin, LoginRequiredMixin, ListView):
    required_permission = P.COMMUNICATIONS_VIEW
    """
    Dashboard for monitoring WhatsApp communications, templates, and provider settings.
    """
    model = CommunicationLog
    template_name = 'communications/dashboard.html'
    context_object_name = 'logs'
    paginate_by = 50

    def get_queryset(self):
        # BaseTenantModel ensures isolation
        return CommunicationLog.objects.all().order_by('-created_at')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['templates'] = CommunicationTemplate.objects.filter(is_active=True)
        context['provider'] = WhatsAppProvider.objects.filter(is_active=True).first()
        
        # Simple metrics
        qs = self.get_queryset()
        context['metrics'] = {
            'total': qs.count(),
            'sent': qs.filter(status='SENT').count(),
            'delivered': qs.filter(status='DELIVERED').count(),
            'failed': qs.filter(status='FAILED').count(),
        }
        return context
