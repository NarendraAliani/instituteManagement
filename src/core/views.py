from django.views.generic import TemplateView

class DashboardView(TemplateView):
    template_name = 'dashboard.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Mocking dynamic data injection until DB is fully seeded
        context['active_students_count'] = 1248
        context['admissions_today'] = 24
        context['active_batches'] = 42
        context['monthly_revenue'] = "8.4L"
        return context
