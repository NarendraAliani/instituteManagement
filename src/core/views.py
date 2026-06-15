from django.apps import apps
from django.core.exceptions import PermissionDenied
from django.urls import reverse
from django.views.generic import TemplateView, UpdateView, DeleteView, ListView, View
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.decorators import login_required
from django_ratelimit.decorators import ratelimit
from core.models import AuditLog, Suggestion, SystemNotification
from core.utils import log_activity
from django.shortcuts import redirect, render
from django import forms
from django.contrib import messages
from django.utils import timezone
from django.db.models import Sum
from django.http import HttpResponse, JsonResponse
from core.permissions import role_required
import time
from django.contrib.auth import authenticate, login as auth_login

from students.models import Student, Enquiry, Enrollment, Certificate, EnquiryFollowUp, Attendance
from academics.models import Batch, Course, Faculty
from finance.models import FeeReceipt, Expense, ExpenseCategory
from institutes.models import Institute
from public.models import Lead
import datetime
import json

from django.contrib.auth.decorators import user_passes_test
from django.core.cache import cache
from django.db import connection
from django.utils.decorators import method_decorator
from django.conf import settings
import os

from institutes.models import PaymentGatewayConfig
from institutes.utils import get_active_gateway_config
from core.config_governance import check_env_governance
from core.env_validation import validate_environment
from core.permissions import RoleRequiredMixin, PermissionRequiredMixin
from core.rbac import P

@ratelimit(key='ip', rate='10/m', block=True)
def login(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
        
    if request.method == 'POST':
        u = request.POST.get('username')
        p = request.POST.get('password')
        user = authenticate(request, username=u, password=p)
        if user is not None:
            auth_login(request, user)
            log_activity(request, 'System', 'LOGIN', f"User {user.username} logged in")
            return redirect('dashboard')
        else:
            messages.error(request, "Invalid username or password.")
            
    return render(request, 'login.html')


@login_required
@user_passes_test(lambda u: getattr(u, "is_superadmin", False))
def verify_production_integrity(request):
    """
    Lightweight production integrity check endpoint for SuperAdmin.

    NOTE: Keep this fast and dependency-safe so it can run during setup and
    while the system is degraded. For deeper checks use the management command
    `python manage.py audit_system`.
    """
    result = {
        "database": False,
        "redis": False,
        "rls": "not_applicable_sqlite",
    }

    # Database connectivity
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        result["database"] = True
    except Exception:
        result["database"] = False

    # Redis/cache connectivity (best-effort)
    try:
        cache.set("integrity_ping", "1", 5)
        result["redis"] = cache.get("integrity_ping") == "1"
    except Exception:
        result["redis"] = False

    # RLS session context visibility (PostgreSQL only)
    if connection.vendor == "postgresql":
        try:
            with connection.cursor() as cursor:
                cursor.execute("SHOW app.current_institute;")
                setting = cursor.fetchone()[0]
            result["rls"] = "active" if setting else "inactive"
        except Exception as exc:
            result["rls"] = f"error:{exc.__class__.__name__}"

    ok = bool(result["database"] and result["redis"])
    return JsonResponse(
        {"status": "ok" if ok else "degraded", "checks": result},
        status=200 if ok else 503,
    )


@method_decorator(user_passes_test(lambda u: getattr(u, "is_superadmin", False)), name="dispatch")
class SuperAdminSettingsView(LoginRequiredMixin, TemplateView):
    template_name = "superadmin_settings.html"

    def _test_credentials(self, key_id, key_secret):
        """Attempt a minimal Razorpay API call. Returns 'ok', 'failed', or 'missing'."""
        if not key_id or not key_secret:
            return 'missing'
        try:
            import razorpay
            client = razorpay.Client(auth=(key_id, key_secret))
            client.order.all({"count": 1})
            return 'ok'
        except Exception as e:
            err = str(e).lower()
            if 'authentication' in err or 'unauthorized' in err or '401' in err:
                return 'failed'
            return 'ok'

    def get_context_data(self, **kwargs):
        from institutes.utils import get_gateway_config_for_mode, get_active_mode
        ctx = super().get_context_data(**kwargs)

        live_cfg = get_gateway_config_for_mode("razorpay", mode="live")
        test_cfg = get_gateway_config_for_mode("razorpay", mode="test")
        active_mode = get_active_mode("razorpay")

        ctx["live_cfg"] = live_cfg
        ctx["test_cfg"] = test_cfg
        ctx["active_mode"] = active_mode

        # Connection status for whichever mode is currently active
        active_cfg = live_cfg if active_mode == "live" else test_cfg
        ctx["gateway_cfg"] = active_cfg  # kept for backward compat

        if active_cfg and active_cfg.key_id and active_cfg.key_secret:
            ctx["connection_status"] = self._test_credentials(active_cfg.key_id, active_cfg.key_secret)
        else:
            ctx["connection_status"] = "missing"

        return ctx

    def post(self, request, *args, **kwargs):
        from institutes.models import PaymentGatewayConfig
        from institutes.utils import set_active_mode, get_gateway_config_for_mode

        action = request.POST.get("action", "save")

        # ── Switch active mode ────────────────────────────────────────────
        if action == "switch_mode":
            new_mode = request.POST.get("new_mode", "live")
            if new_mode in (PaymentGatewayConfig.MODE_LIVE, PaymentGatewayConfig.MODE_TEST):
                set_active_mode("razorpay", mode=new_mode)
                label = "Live Mode" if new_mode == "live" else "Test Mode"
                messages.success(request, f"Switched to {label}. All new payments will use {label} credentials.")
            return redirect("superadmin_settings")

        # ── Save credentials for a specific mode ─────────────────────────
        mode = request.POST.get("mode", "live")
        if mode not in (PaymentGatewayConfig.MODE_LIVE, PaymentGatewayConfig.MODE_TEST):
            mode = "live"

        key_id = (request.POST.get("razorpay_key_id") or "").strip()
        key_secret = (request.POST.get("razorpay_key_secret") or "").strip()
        webhook_secret = (request.POST.get("razorpay_webhook_secret") or "").strip()

        cfg = get_gateway_config_for_mode("razorpay", mode=mode)
        if not cfg:
            cfg = PaymentGatewayConfig.objects.create(
                gateway_name="razorpay",
                institute=None,
                mode=mode,
                key_id=key_id or "missing",
                key_secret=key_secret or "missing",
                webhook_secret=webhook_secret or "missing",
                is_active=True,
            )
        else:
            if key_id:
                cfg.key_id = key_id
            if key_secret:
                cfg.key_secret = key_secret
            if webhook_secret:
                cfg.webhook_secret = webhook_secret
            cfg.save(update_fields=["key_id", "key_secret", "webhook_secret", "updated_at"])

        # Validate immediately if we have both pieces
        test_key_id = key_id or (cfg.key_id if cfg else "")
        if test_key_id and key_secret:
            status = self._test_credentials(test_key_id, key_secret)
            mode_label = "Live" if mode == "live" else "Test"
            if status == 'ok':
                messages.success(request, f"{mode_label} Mode credentials saved and verified. Connection OK.")
            elif status == 'failed':
                messages.error(
                    request,
                    f"{mode_label} Mode credentials saved, but Razorpay returned Authentication Failed. "
                    "Please double-check your Key ID and Key Secret."
                )
            else:
                messages.success(request, f"{mode_label} Mode credentials saved.")
        else:
            mode_label = "Live" if mode == "live" else "Test"
            messages.success(request, f"{mode_label} Mode credentials saved.")

        return redirect("superadmin_settings")


@method_decorator(user_passes_test(lambda u: getattr(u, "is_superadmin", False)), name="dispatch")
class DiagnosticsView(LoginRequiredMixin, TemplateView):
    template_name = "core/diagnostics.html"

    def _collect(self, request):
        from django_redis import get_redis_connection
        from celery import current_app
        from django.db.migrations.executor import MigrationExecutor

        gov = check_env_governance()
        env_issues = validate_environment(strict=False)

        result = {
            "profile": gov.profile,
            "schema_version": gov.schema_version,
            "governance_ok": gov.ok,
            "env_warnings": [f"{i.key}: {i.message}" for i in env_issues if i.level != "ERROR"],
            "db": {"ok": None, "vendor": connection.vendor},
            "redis": {"ok": None},
            "celery": {"ok": None, "workers": 0},
            "migrations": {"pending": None},
            "sentry": {"enabled": bool((getattr(settings, "SENTRY_DSN", "") or os.getenv("SENTRY_DSN", "")).strip())},
            "webhooks": {},
        }

        try:
            connection.ensure_connection()
            result["db"]["ok"] = True
        except Exception as exc:
            result["db"]["ok"] = False
            result["db"]["error"] = exc.__class__.__name__

        try:
            get_redis_connection("default").ping()
            result["redis"]["ok"] = True
        except Exception as exc:
            result["redis"]["ok"] = False
            result["redis"]["error"] = exc.__class__.__name__

        try:
            executor = MigrationExecutor(connection)
            targets = executor.loader.graph.leaf_nodes()
            plan = executor.migration_plan(targets)
            result["migrations"]["pending"] = len(plan)
        except Exception as exc:
            result["migrations"]["pending"] = None
            result["migrations"]["error"] = exc.__class__.__name__

        try:
            replies = current_app.control.ping(timeout=1.5)
            result["celery"]["workers"] = len(replies or [])
            result["celery"]["ok"] = bool(replies)
        except Exception as exc:
            result["celery"]["ok"] = False
            result["celery"]["error"] = exc.__class__.__name__

        try:
            from institutes.models import BillingWebhookEvent

            total = BillingWebhookEvent.all_objects.count()
            unprocessed = BillingWebhookEvent.all_objects.filter(processed_at__isnull=True).count()
            result["webhooks"] = {"total_events": total, "unprocessed": unprocessed}
        except Exception as exc:
            result["webhooks"] = {"error": exc.__class__.__name__}

        return result

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["diagnostics"] = self._collect(self.request)
        return ctx


@login_required
@user_passes_test(lambda u: getattr(u, "is_superadmin", False))
def diagnostics_json(request):
    payload = DiagnosticsView()._collect(request)
    return JsonResponse(payload)

class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = 'dashboard.html'
    
    def get_context_data(self, **kwargs):
        from django.core.cache import cache
        context = super().get_context_data(**kwargs)
        user = self.request.user
        
        # Determine cache key based on role
        if user.is_superadmin:
            cache_key = 'dashboard_global_superadmin'
        else:
            if not user.institute:
                return context
            cache_key = f'dashboard_institute_{user.institute.id}'
            
        cached_data = cache.get(cache_key)
        if cached_data:
            context.update(cached_data)
            return context

        today = timezone.now().date()
        current_month = today.month
        current_year = today.year
        dashboard_data = {}

        if user.is_superadmin:
            # ─── PERIOD FILTERING ───
            period = self.request.GET.get('period', 'month')
            now = timezone.now()
            
            if period == 'today':
                start_date = now.replace(hour=0, minute=0, second=0, microsecond=0)
                prev_start = start_date - datetime.timedelta(days=1)
                prev_end = start_date
            elif period == 'week':
                start_date = now - datetime.timedelta(days=7)
                prev_start = start_date - datetime.timedelta(days=7)
                prev_end = start_date
            elif period == 'year':
                start_date = now.replace(month=1, day=1, hour=0, minute=0)
                prev_start = start_date.replace(year=start_date.year - 1)
                prev_end = start_date
            else: # month
                start_date = now.replace(day=1, hour=0, minute=0)
                prev_start = (start_date - datetime.timedelta(days=1)).replace(day=1)
                prev_end = start_date

            # ─── REAL KPIs & GROWTH ───
            def get_stats(start, end=None):
                q = FeeReceipt.objects.all()
                if end: q = q.filter(created_at__gte=start, created_at__lt=end)
                else: q = q.filter(created_at__gte=start)
                rev = q.aggregate(Sum('amount'))['amount__sum'] or 0
                
                s_q = Student.objects.all()
                if end: s_q = s_q.filter(created_at__gte=start, created_at__lt=end)
                else: s_q = s_q.filter(created_at__gte=start)
                studs = s_q.count()
                return float(rev), studs

            curr_rev, curr_studs = get_stats(start_date)
            prev_rev, prev_studs = get_stats(prev_start, prev_end)

            def calc_growth(curr, prev):
                if prev == 0: return 100 if curr > 0 else 0
                return round(((curr - prev) / prev) * 100, 1)

            dashboard_data['rev_growth'] = calc_growth(curr_rev, prev_rev)
            dashboard_data['stud_growth'] = calc_growth(curr_studs, prev_studs)
            dashboard_data['total_revenue_global'] = curr_rev
            dashboard_data['total_students_global'] = curr_studs
            dashboard_data['total_institutes'] = Institute.objects.count()
            dashboard_data['online_enquiries_count'] = Lead.objects.filter(is_processed=False).count()
            dashboard_data['current_period'] = period.title()

            # ─── SYSTEM HEALTH ───
            import time
            from django.db import connection
            
            # DB Latency
            start_time = time.time()
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
            db_latency = round((time.time() - start_time) * 1000, 2)
            
            # Redis Status
            redis_ok = False
            try:
                cache.set('health_check', 'ok', 10)
                redis_ok = cache.get('health_check') == 'ok'
            except: pass

            dashboard_data['system_health'] = {
                'db_latency': db_latency,
                'db_status': 'OK' if db_latency < 100 else 'Slow',
                'redis_status': 'Connected' if redis_ok else 'Disconnected',
                'redis_ok': redis_ok,
                'uptime': None
            }

            # ─── SYSTEM ALERTS ───
            alerts = []
            # 1. Expiring Institutes
            expiring = Institute.objects.filter(valid_upto__lte=now.date() + datetime.timedelta(days=7))
            for inst in expiring:
                alerts.append({'level': 'danger', 'msg': f"Institute '{inst.name}' expires on {inst.valid_upto}"})
            
            # 2. High Dues
            # We aggregate net fees and receipts separately to avoid double-counting net_fee in a single JOIN
            net_fees_data = Enrollment.objects.values('institute__name').annotate(total_net=Sum('net_fee'))
            receipts_data = FeeReceipt.objects.values('institute__name').annotate(total_received=Sum('amount'))
            
            # Map receipts for quick lookup
            receipts_map = {item['institute__name']: item['total_received'] for item in receipts_data}
            
            for item in net_fees_data:
                name = item['institute__name']
                total_net = item['total_net'] or 0
                total_received = receipts_map.get(name, 0) or 0
                pending = float(total_net) - float(total_received)
                
                if pending > 50000:
                    alerts.append({
                        'level': 'warning', 
                        'msg': f"High pending dues: {name} (₹{pending:,.0f})"
                    })

            dashboard_data['system_alerts'] = alerts

            # ─── GROWTH TRENDS ───
            from core.models import SystemMetrics
            metrics = list(SystemMetrics.objects.all().order_by('-date')[:12].values())
            for m in metrics:
                m['date'] = m['date'].strftime('%b %d')
                m['total_revenue'] = float(m['total_revenue'])
            dashboard_data['growth_trends'] = json.dumps(metrics[::-1]) # Chronological order

            # ─── INSTITUTE OVERVIEW ───
            from django.db.models import Count
            institutes = Institute.objects.annotate(
                _student_count=Count('student_records', distinct=True),
                total_revenue=Sum('feereceipt_records__amount'),
            ).order_by('-created_at')[:10]
            summary = []
            for inst in institutes:
                risk = 'Low'
                if inst.valid_upto:
                    days_left = (inst.valid_upto - now.date()).days
                    if days_left < 7: risk = 'Critical'
                    elif days_left < 30: risk = 'Medium'
                summary.append({
                    'name': inst.name,
                    'students': inst._student_count,
                    'revenue': float(inst.total_revenue or 0),
                    'is_active': inst.is_active,
                    'risk_level': risk,
                    'id': inst.id
                })
            dashboard_data['institutes_summary'] = summary
            dashboard_data['recent_security_events'] = list(AuditLog.objects.filter(
                action__in=["DELETE", "LOGIN_FAILED", "SECURITY_ALERT"]
            ).order_by("-created_at")[:10].values('created_at', 'action', 'description'))
            
        else:
            # Institute Admin / Staff Tenant View
            inst = user.institute
            dashboard_data['active_students_count'] = Student.objects.filter(institute=inst, status='ACTIVE').count()
            dashboard_data['new_enquiries'] = Enquiry.objects.filter(institute=inst, status='NEW').count()
            dashboard_data['active_batches'] = Batch.objects.filter(institute=inst, is_active=True).count()
            
            monthly_revenue = FeeReceipt.objects.filter(
                institute=inst, date__month=current_month, date__year=current_year
            ).aggregate(Sum('amount'))['amount__sum'] or 0
            dashboard_data['monthly_revenue'] = f"{monthly_revenue:,.0f}"
            
            monthly_expense = Expense.objects.filter(
                institute=inst, date__month=current_month, date__year=current_year
            ).aggregate(Sum('amount'))['amount__sum'] or 0
            dashboard_data['monthly_expense'] = f"{monthly_expense:,.0f}"
            
            days_7 = [today - datetime.timedelta(days=i) for i in range(6, -1, -1)]
            admission_stats = []
            chart_labels = []
            for d in days_7:
                count = Student.objects.filter(institute=inst, created_at__date=d).count()
                admission_stats.append(count)
                chart_labels.append(d.strftime('%a'))
            
            dashboard_data['chart_labels'] = json.dumps(chart_labels)
            dashboard_data['chart_data'] = json.dumps(admission_stats)
            
            total_expected = Enrollment.objects.filter(institute=inst).aggregate(
                s=Sum('net_fee')
            )['s'] or 0
            total_collected = FeeReceipt.objects.filter(institute=inst).aggregate(
                s=Sum('amount')
            )['s'] or 0
            dashboard_data['fees_collected'] = int(total_collected)
            dashboard_data['fees_pending'] = int(total_expected - total_collected)
            
            from django.db.models import Q
            day_name = today.strftime('%a')
            day_map = {'Mon': 'M', 'Tue': 'T', 'Wed': 'W', 'Thu': 'T', 'Fri': 'F', 'Sat': 'S', 'Sun': 'S'}
            short_day = day_map.get(day_name, '')
            
            dashboard_data['todays_schedule'] = list(Batch.objects.filter(
                institute=inst, is_active=True
            ).filter(
                Q(days_pattern__icontains=day_name) | Q(days_pattern__icontains=short_day)
            ).order_by('start_time'))
            
            dues = Enrollment.objects.filter(
                institute=inst, next_installment_date__lte=today
            ).select_related('student', 'course').order_by('next_installment_date')
            dashboard_data['dues_today'] = [enr for enr in dues if enr.pending_fee > 0]
            
        # ─── ONBOARDING & WELCOME ───
        # Show welcome modal for demo users OR first-time trial users in this session
        context['show_welcome_modal'] = False
        if getattr(self.request, 'is_demo', False):
            if not self.request.session.get('demo_welcome_shown'):
                context['show_welcome_modal'] = True
                self.request.session['demo_welcome_shown'] = True
        elif user.is_authenticated and not user.is_superadmin:
            if not self.request.session.get('onboarding_shown'):
                context['show_welcome_modal'] = True
                self.request.session['onboarding_shown'] = True

        # Cache for 5 minutes
        cache.set(cache_key, dashboard_data, timeout=300)
        context.update(dashboard_data)
        
        return context

class NotificationView(LoginRequiredMixin, TemplateView):
    template_name = 'notifications.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        inst = self.request.user.institute
        context['batches'] = Batch.objects.filter(institute=inst, is_active=True)
        return context
    
    def post(self, request, *args, **kwargs):
        title = request.POST.get('title')
        message = request.POST.get('message')
        audience_val = request.POST.get('audience')
        
        channels = []
        if request.POST.get('telegram'): channels.append('Telegram')
        if request.POST.get('email'): channels.append('Email')
        
        institute = request.user.institute
        if not institute:
            messages.error(request, "Institute not found.")
            return redirect('notifications')
            
        full_message = f"📢 *{title}*\n\n{message}"
        success_count = 0
        error_msgs = []
        
        if 'Telegram' in channels:
            import requests
            bot_token = institute.telegram_bot_token
            
            if not bot_token:
                error_msgs.append("Telegram Bot Token is not configured in Institute settings.")
            else:
                target_chat_ids = []
                
                if audience_val == 'all':
                    if institute.telegram_chat_id:
                        target_chat_ids.append(institute.telegram_chat_id)
                    else:
                        error_msgs.append("Global Telegram Chat ID is not configured.")
                elif audience_val and audience_val.startswith('batch_'):
                    batch_id = audience_val.split('_')[1]
                    batch = Batch.objects.filter(id=batch_id, institute=institute).first()
                    if batch and batch.telegram_group_id:
                        target_chat_ids.append(batch.telegram_group_id)
                    else:
                        error_msgs.append(f"Batch '{batch.batch_name if batch else 'Unknown'}' does not have a Telegram Group ID configured.")
                else:
                    error_msgs.append("Unsupported audience type for Telegram broadcast.")
                
                # Dispatch messages
                for chat_id in target_chat_ids:
                    try:
                        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
                        payload = {'chat_id': chat_id, 'text': full_message, 'parse_mode': 'Markdown'}
                        r = requests.post(url, json=payload, timeout=10)
                        if r.status_code == 200:
                            success_count += 1
                        else:
                            error_msgs.append(f"Telegram API Error: {r.json().get('description')}")
                    except Exception as e:
                        error_msgs.append(f"Telegram Connection Error: {str(e)}")

        if success_count > 0:
            messages.success(request, f"Telegram Broadcast sent successfully.")
        if error_msgs:
            for err in error_msgs:
                messages.error(request, err)
                
        return redirect('notifications')

def get_dynamic_form_class(model_class):
    class DynamicForm(forms.ModelForm):
        class Meta:
            model = model_class
            exclude = ['institute']
            widgets = {}

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            for field_name, field in self.fields.items():
                # Apply Bootstrap classes
                if not isinstance(field.widget, forms.CheckboxInput):
                    field.widget.attrs.update({'class': 'form-control'})
                
                # Force browser date picker for DateFields
                if isinstance(field, forms.DateField):
                    field.widget = forms.DateInput(attrs={
                        'type': 'date',
                        'class': 'form-control'
                    })
    return DynamicForm

# Models accessible via GenericEditView / GenericDeleteView.
# Anything outside this set gets PermissionDenied so that URL-crafting
# cannot reach auth, contenttypes, or other sensitive models.
_TENANT_GENERIC_MODELS = frozenset([
    ('students', 'student'),
    ('students', 'enquiry'),
    ('students', 'enrollment'),
    ('students', 'attendance'),
    ('students', 'enquiryfollowup'),
    ('students', 'certificate'),
    ('academics', 'course'),
    ('academics', 'batch'),
    ('academics', 'faculty'),
    ('finance', 'feereceipt'),
    ('finance', 'expense'),
    ('finance', 'expensecategory'),
    ('accounts', 'user'),
])

# Models that have no institute FK — only super admins may access them.
_SUPERADMIN_ONLY_GENERIC_MODELS = frozenset([
    ('institutes', 'institute'),
])

ALLOWED_GENERIC_MODELS = _TENANT_GENERIC_MODELS | _SUPERADMIN_ONLY_GENERIC_MODELS


class GenericEditView(LoginRequiredMixin, UpdateView):
    template_name = 'core/generic_edit.html'

    def get_model(self):
        key = (self.kwargs['app_label'], self.kwargs['model_name'])
        if key not in ALLOWED_GENERIC_MODELS:
            raise PermissionDenied
        if key in _SUPERADMIN_ONLY_GENERIC_MODELS and not self.request.user.is_superadmin:
            raise PermissionDenied
        return apps.get_model(self.kwargs['app_label'], self.kwargs['model_name'])

    def get_queryset(self):
        if self.request.user.is_superadmin:
            return self.get_model().objects.all()
        return self.get_model().objects.filter(institute=self.request.user.institute)

    def get_form_class(self):
        return get_dynamic_form_class(self.get_model())

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        # Security: Only SuperAdmins can assign the 'SUPER_ADMIN' role
        if self.kwargs['model_name'] == 'user' and not self.request.user.is_superadmin:
            if 'role' in form.fields:
                choices = [c for c in form.fields['role'].choices if c[0] != 'SUPER_ADMIN']
                form.fields['role'].choices = choices
        return form

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['entity_name'] = self.kwargs['model_name'].replace('_', ' ').title()
        context['return_url'] = self.request.META.get('HTTP_REFERER', reverse('dashboard'))
        return context

    def get_success_url(self):
        messages.success(self.request, f"{self.kwargs['model_name'].title()} updated successfully.")
        return self.request.POST.get('next', reverse('dashboard'))

    def form_valid(self, form):
        response = super().form_valid(form)
        log_activity(self.request, self.kwargs['model_name'].title(), 'UPDATE', f"Updated record ID {self.object.id}")
        return response

class GenericDeleteView(LoginRequiredMixin, DeleteView):
    template_name = 'core/generic_delete.html'

    def get_model(self):
        key = (self.kwargs['app_label'], self.kwargs['model_name'])
        if key not in ALLOWED_GENERIC_MODELS:
            raise PermissionDenied
        if key in _SUPERADMIN_ONLY_GENERIC_MODELS and not self.request.user.is_superadmin:
            raise PermissionDenied
        return apps.get_model(self.kwargs['app_label'], self.kwargs['model_name'])

    def get_queryset(self):
        if self.request.user.is_superadmin:
            return self.get_model().objects.all()
        return self.get_model().objects.filter(institute=self.request.user.institute)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['entity_name'] = self.kwargs['model_name'].replace('_', ' ').title()
        context['return_url'] = self.request.META.get('HTTP_REFERER', reverse('dashboard'))
        return context

    def get_success_url(self):
        messages.success(self.request, f"{self.kwargs['model_name'].title()} deleted successfully.")
        return self.request.POST.get('next', reverse('dashboard'))

    def form_valid(self, form):
        # Safety Check: Prevent deleting Super Admins
        if self.kwargs['model_name'] == 'user' and self.object.is_superadmin:
            messages.error(self.request, "Critical Safety: Super Admin accounts cannot be deleted to prevent system lockout.")
            return redirect(self.request.POST.get('next', reverse('dashboard')))
            
        model_name = self.kwargs['model_name'].title()
        obj_id = self.object.id
        response = super().form_valid(form)
        log_activity(self.request, model_name, 'DELETE', f"Deleted record ID {obj_id}")
        return response

class AuditLogListView(LoginRequiredMixin, ListView):
    model = AuditLog
    template_name = 'audit_logs.html'
    context_object_name = 'logs'
    ordering = ['-created_at']

    def dispatch(self, request, *args, **kwargs):
        from core.rbac import has_perm, P
        if not has_perm(request.user, P.AUDIT_LOGS_VIEW):
            messages.error(request, "You do not have permission to view audit logs.")
            return redirect('dashboard')
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        if self.request.user.is_superadmin:
            return AuditLog.objects.all().order_by('-created_at')
        # Institute admins see only their own institute's logs
        return AuditLog.objects.filter(
            institute=self.request.user.institute
        ).order_by('-created_at')

class DataManagementView(RoleRequiredMixin, TemplateView):
    allowed_roles = ['INSTITUTE_ADMIN']
    template_name = 'data_management.html'
    
    def post(self, request, *args, **kwargs):
        action = request.POST.get('action')
        institute = request.user.institute
        
        if not institute:
            messages.error(request, 'No active institute associated with your account.')
            return redirect('data_management')
            
        if action == 'wipe':
            # Wipe all transactional records for the institute
            Student.objects.filter(institute=institute).delete()
            Enquiry.objects.filter(institute=institute).delete()
            Enrollment.objects.filter(institute=institute).delete()
            FeeReceipt.objects.filter(institute=institute).delete()
            Expense.objects.filter(institute=institute).delete()
            ExpenseCategory.objects.filter(institute=institute).delete()
            Batch.objects.filter(institute=institute).delete()
            Course.objects.filter(institute=institute).delete()
            Faculty.objects.filter(institute=institute).delete()
            Attendance.objects.filter(institute=institute).delete()
            Certificate.objects.filter(institute=institute).delete()
            EnquiryFollowUp.objects.filter(institute=institute).delete()
            
            messages.success(request, 'All transactional data has been completely wiped.')
            log_activity(request, 'Data Management', 'DELETE', 'Wiped all transactional records')
            
        elif action == 'backup':
            from django.core import serializers
            # Serialize all models
            models_to_backup = [
                Enquiry, Student, Enrollment, FeeReceipt, Expense, ExpenseCategory, Batch, 
                Course, Faculty, Attendance, Certificate, EnquiryFollowUp
            ]
            
            combined_data = []
            for model in models_to_backup:
                qs = model.objects.filter(institute=institute)
                json_str = serializers.serialize('json', qs)
                combined_data.extend(json.loads(json_str))
                
            response = HttpResponse(json.dumps(combined_data), content_type='application/json')
            response['Content-Disposition'] = f'attachment; filename="ims_backup_{datetime.datetime.now().strftime("%Y%m%d_%H%M%S")}.json"'
            log_activity(request, 'Data Management', 'EXPORT', 'Downloaded system backup')
            return response
            
        elif action == 'restore':
            if 'backup_file' not in request.FILES:
                messages.error(request, 'No backup file provided.')
                return redirect('data_management')

            backup_file = request.FILES['backup_file']

            # 10 MB hard cap
            if backup_file.size > 10 * 1024 * 1024:
                messages.error(request, 'Backup file exceeds the 10 MB limit.')
                return redirect('data_management')

            # Only models produced by the backup action are accepted.
            _RESTORE_ALLOWED_MODELS = frozenset([
                'students.student', 'students.enquiry', 'students.enrollment',
                'students.attendance', 'students.enquiryfollowup', 'students.certificate',
                'academics.course', 'academics.batch', 'academics.faculty',
                'finance.feereceipt', 'finance.expense', 'finance.expensecategory',
            ])

            from django.core.serializers import deserialize
            from django.db import transaction

            try:
                raw = backup_file.read().decode('utf-8')
                data = json.loads(raw)
            except (UnicodeDecodeError, json.JSONDecodeError) as e:
                messages.error(request, f'Invalid backup file: {e}')
                return redirect('data_management')

            # Validate model types BEFORE touching the database.
            disallowed = {item.get('model', '') for item in data
                         if item.get('model', '') not in _RESTORE_ALLOWED_MODELS}
            if disallowed:
                messages.error(request, f'Backup contains disallowed model types: {", ".join(sorted(disallowed))}')
                return redirect('data_management')

            # Deserialize all objects first so any format errors surface before wiping.
            try:
                pending = []
                for obj in deserialize('json', json.dumps(data)):
                    obj.object.pk = None           # Force INSERT; prevents overwriting other tenants' rows by PK
                    obj.object.institute = institute  # Bind to the requesting user's institute
                    pending.append(obj)
            except Exception as e:
                messages.error(request, f'Could not parse backup: {e}')
                return redirect('data_management')

            try:
                with transaction.atomic():
                    # Wipe existing data for this institute only.
                    Student.objects.filter(institute=institute).delete()
                    Enquiry.objects.filter(institute=institute).delete()
                    Enrollment.objects.filter(institute=institute).delete()
                    FeeReceipt.objects.filter(institute=institute).delete()
                    Expense.objects.filter(institute=institute).delete()
                    ExpenseCategory.objects.filter(institute=institute).delete()
                    Batch.objects.filter(institute=institute).delete()
                    Course.objects.filter(institute=institute).delete()
                    Faculty.objects.filter(institute=institute).delete()
                    Attendance.objects.filter(institute=institute).delete()
                    Certificate.objects.filter(institute=institute).delete()
                    EnquiryFollowUp.objects.filter(institute=institute).delete()

                    for obj in pending:
                        obj.save()

                messages.success(request, 'Data successfully restored from backup.')
                log_activity(request, 'Data Management', 'IMPORT', 'Restored system backup')
            except Exception as e:
                messages.error(request, f'Failed to restore backup: {str(e)}')
                
        return redirect('data_management')

class SuggestionView(LoginRequiredMixin, TemplateView):
    template_name = 'suggestions.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        if user.is_superadmin:
            suggestions = Suggestion.objects.all().order_by('-created_at')
            # Mark all as read when Super Admin views the list
            suggestions.filter(is_read=False).update(is_read=True)
            context['suggestions'] = suggestions
        else:
            context['suggestions'] = Suggestion.objects.filter(institute=user.institute).order_by('-created_at')
        return context

    def post(self, request, *args, **kwargs):
        if request.user.is_superadmin:
            # Super Admin updating status
            suggestion_id = request.POST.get('suggestion_id')
            new_status = request.POST.get('status')
            suggestion = Suggestion.objects.get(id=suggestion_id)
            suggestion.status = new_status
            suggestion.save()
            messages.success(request, f"Status for '{suggestion.title}' updated to {new_status}.")
        else:
            # Institute submitting suggestion
            title = request.POST.get('title')
            description = request.POST.get('description')
            screenshot = request.FILES.get('screenshot')

            if screenshot and screenshot.size > 1024 * 1024:
                messages.error(request, "Screenshot size must be less than 1MB.")
                return redirect('suggestions')

            Suggestion.objects.create(
                institute=request.user.institute,
                user=request.user,
                title=title,
                description=description,
                screenshot=screenshot
            )
            messages.success(request, "Your suggestion/support request has been submitted successfully.")
        return redirect('suggestions')

class SystemNotificationView(LoginRequiredMixin, TemplateView):
    template_name = 'system_notifications.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        if user.is_superadmin:
            context['sent_notifications'] = SystemNotification.objects.all().order_by('-created_at')
            context['institutes'] = Institute.objects.all()
        else:
            # Show notifications targeted to this institute OR global ones
            from django.db.models import Q
            notifications = SystemNotification.objects.filter(
                Q(is_global=True) | Q(target_institutes=user.institute)
            ).distinct().order_by('-created_at')
            
            # Mark as read for this specific institute
            if user.institute:
                for note in notifications:
                    note.read_by.add(user.institute)
            
            context['notifications'] = notifications
        return context

    def post(self, request, *args, **kwargs):
        if not request.user.is_superadmin:
            messages.error(request, "Only Super Admin can send system notifications.")
            return redirect('system_notifications')

        title = request.POST.get('title')
        message = request.POST.get('message')
        target_type = request.POST.get('target_type') # 'all' or 'selected'
        institute_ids = request.POST.getlist('institute_ids')
        image = request.FILES.get('image')

        if image and image.size > 1024 * 1024:
            messages.error(request, "Broadcast image size must be less than 1MB.")
            return redirect('system_notifications')

        notification = SystemNotification.objects.create(
            sender=request.user,
            title=title,
            message=message,
            image=image,
            is_global=(target_type == 'all')
        )

        if target_type == 'selected' and institute_ids:
            notification.target_institutes.set(institute_ids)
            notification.is_global = False
            notification.save()
            
        messages.success(request, "System Broadcast sent successfully.")
        return redirect('system_notifications')

@login_required
def clear_notifications(request):
    if request.user.is_superadmin:
        SystemNotification.objects.all().delete()
        messages.success(request, "Broadcast history cleared successfully.")
    else:
        if request.user.institute:
            from django.db.models import Q
            notifications = SystemNotification.objects.filter(
                Q(is_global=True) | Q(target_institutes=request.user.institute)
            ).distinct()
            for note in notifications:
                note.read_by.add(request.user.institute)
            messages.success(request, "All notifications marked as read.")
    
    return redirect('system_notifications')
