import logging
from django.shortcuts import redirect
from django.contrib import messages
from django.contrib.auth import logout
from django.http import JsonResponse
from django.db import connection, transaction, DatabaseError
from django.utils import timezone
from django.utils.deprecation import MiddlewareMixin

from core.trace import generate_correlation_id, set_correlation_id


class CorrelationIdMiddleware(MiddlewareMixin):
    """
    Adds/propagates correlation IDs.
    - Incoming: reads `X-Correlation-Id`
    - Outgoing: sets `X-Correlation-Id` and `X-Request-Id`
    - Stores in thread-local for log filters
    """

    header_name = "HTTP_X_CORRELATION_ID"
    response_header = "X-Correlation-Id"

    def process_request(self, request):
        incoming = (request.META.get(self.header_name) or "").strip()
        cid = incoming or generate_correlation_id()
        request.correlation_id = cid
        set_correlation_id(cid)

    def process_response(self, request, response):
        cid = getattr(request, "correlation_id", None)
        if cid:
            response[self.response_header] = cid
            response["X-Request-Id"] = cid
        set_correlation_id(None)
        return response

    def process_exception(self, request, exception):
        set_correlation_id(None)
        return None

class InstituteActiveMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated and not request.user.is_superadmin:
            if hasattr(request.user, 'institute') and request.user.institute:
                if not request.user.institute.is_currently_valid:
                    logout(request)
                    messages.error(request, "Your institute services are currently suspended or the subscription has expired. Please contact the Super Admin to reactivate your system.")
                    return redirect('login')
        
        response = self.get_response(request)
        return response

class DemoModeMiddleware:
    """
    Prevents data modification for the demo user and flags the request.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Flag demo requests for templates/views
        request.is_demo = False
        if request.user.is_authenticated and request.user.username == 'demo':
            request.is_demo = True
            
            # 1. Block Admin Panel access
            if request.path.startswith('/admin/'):
                messages.error(request, "Access Denied: The Django Admin panel is disabled in Demo Mode.")
                return redirect('dashboard')
            
            # 2. Block modifications (POST, PUT, DELETE, PATCH)
            if request.method in ['POST', 'PUT', 'DELETE', 'PATCH']:
                # Always allow logout and specific safe POSTs if any
                path = request.path.lower()
                
                # Check for API writes
                is_api = path.startswith('/api/')
                
                if 'logout' not in path and 'login' not in path:
                    if is_api:
                        from django.http import JsonResponse
                        return JsonResponse({"error": "Demo Mode: Data modification is disabled."}, status=403)
                        
                    messages.warning(request, "Demo Mode: Data modification is disabled in this shared sandbox.")
                    return redirect(request.META.get('HTTP_REFERER', 'dashboard'))
        
        return self.get_response(request)

class TrialAccessMiddleware:
    """
    Enforces subscription/trial access rules with backward compatibility.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.trial_expired = False
        request.subscription_in_grace = False

        if request.user.is_authenticated and not request.user.is_superadmin:
            institute = getattr(request.user, 'institute', None)
            if institute:
                subscription = institute.current_subscription
                path = (request.path or "").lower()
                is_upgrade_path = path.endswith('/upgrade-plan/') or path.endswith('/subscription.html')
                is_public_trial_page = path.startswith('/trial-expired/')
                is_logout_path = 'logout' in path

                if subscription:
                    # Auto-expire subscriptions once end_date is crossed.
                    if (
                        subscription.status in [subscription.Status.TRIAL, subscription.Status.ACTIVE]
                        and subscription.end_date
                        and subscription.end_date < timezone.now()
                    ):
                        subscription.status = subscription.Status.EXPIRED
                        subscription.save(update_fields=['status', 'updated_at'])
                        if institute.is_trial:
                            institute.is_trial = False
                            institute.save(update_fields=['is_trial', 'updated_at'])

                    if subscription.status in [subscription.Status.EXPIRED, subscription.Status.SUSPENDED]:
                        request.trial_expired = True
                        if subscription.in_grace_period:
                            request.subscription_in_grace = True
                            if request.method in ['POST', 'PUT', 'DELETE', 'PATCH'] and not (is_upgrade_path or is_logout_path):
                                messages.warning(request, "Subscription grace period is active. Upgrades are required to continue data modifications.")
                                return redirect('upgrade_plan')
                        elif not (is_upgrade_path or is_public_trial_page or is_logout_path):
                            messages.error(request, "Your subscription has expired. Please upgrade to continue.")
                            return redirect('upgrade_plan')
                else:
                    # Fallback behavior for institutes created before subscription launch.
                    if institute.is_trial and institute.days_remaining is not None and institute.days_remaining < 0:
                        request.trial_expired = True
                        if not (is_upgrade_path or is_public_trial_page or is_logout_path):
                            messages.error(request, "Your trial has expired. Please upgrade to continue.")
                            return redirect('upgrade_plan')
        
        return self.get_response(request)

class SaaSAnalyticsMiddleware:
    """
    Tracks page visits and feature usage analytics.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        
        # Only track successful GET requests for authenticated users to avoid noise
        if request.user.is_authenticated and request.method == 'GET' and response.status_code == 200:
            path = request.path.lower()
            # Ignore static, media, admin, and common noise
            if not any(path.startswith(x) for x in ['/static/', '/media/', '/admin/', '/__reload__/']):
                from core.models import SaaSAnalytics
                from institutes.models import Institute
                
                # Identify "Feature" from URL
                feature = path.strip('/').split('/')[0] if path.strip('/') else 'dashboard'
                
                SaaSAnalytics.objects.create(
                    event_type='PAGE_VISIT',
                    user=request.user,
                    institute=getattr(request.user, 'institute', None),
                    metadata={
                        'path': path,
                        'feature': feature,
                        'is_demo': getattr(request, 'is_demo', False),
                        'user_agent': request.META.get('HTTP_USER_AGENT', 'unknown')
                    }
                )
        
        return response

from core.tenant import set_current_institute, set_tenant_bypass, set_db_tenant_context

logger = logging.getLogger(__name__)

class TenantMiddleware:
    """
    Middleware to extract the current user's institute and save it in thread-local storage.
    Also injects PostgreSQL session variables for Row-Level Security (RLS).
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def _set_db_context(self, is_superadmin=False, institute_id=None):
        set_db_tenant_context(is_superadmin=is_superadmin, institute_id=institute_id)

    def _validate_authenticated_context(self, user):
        if not user or not user.is_authenticated:
            return
        if getattr(user, 'is_superadmin', False):
            return
        if not getattr(user, 'institute', None):
            raise RuntimeError(f"Authenticated tenant user '{user}' has no institute context.")

    def _is_rls_permission_error(self, exc):
        if connection.vendor != 'postgresql':
            return False
        candidate = getattr(exc, "__cause__", None) or exc
        return getattr(candidate, "pgcode", None) == "42501"

    def _handle_rls_error(self, request):
        path = (request.path or "").lower()
        user_msg = "You do not have permission to access this data in the current tenant context."
        if path.startswith("/api/"):
            return JsonResponse({"error": user_msg}, status=403)
        messages.error(request, user_msg)
        if request.user.is_authenticated:
            return redirect("dashboard")
        return redirect("login")

    def _process_request(self, request, user):
        self._validate_authenticated_context(user)

        if user and user.is_authenticated:
            if getattr(user, 'is_superadmin', False):
                set_current_institute(None)
                set_tenant_bypass(True)
                self._set_db_context(is_superadmin=True)
            else:
                if hasattr(user, 'institute') and user.institute:
                    set_current_institute(user.institute)
                    set_tenant_bypass(False)
                    self._set_db_context(institute_id=user.institute.id)
                else:
                    set_current_institute(None)
                    set_tenant_bypass(False)
                    self._set_db_context()
        else:
            set_current_institute(None)
            set_tenant_bypass(True)  # Allow login etc.
            self._set_db_context()

        logger.debug(
            "Tenant context set path=%s user=%s institute_id=%s is_superadmin=%s",
            request.path,
            getattr(user, "username", "anonymous"),
            str(getattr(getattr(user, "institute", None), "id", "")),
            bool(getattr(user, "is_superadmin", False)) if user and user.is_authenticated else False,
        )

        return self.get_response(request)

    def __call__(self, request):
        user = getattr(request, 'user', None)

        # Bridge JWT -> RLS: If this is an API request with a Bearer token, Django AuthMiddleware 
        # won't have parsed the user yet. We manually authenticate via simplejwt.
        if (not user or not user.is_authenticated) and 'HTTP_AUTHORIZATION' in request.META:
            try:
                from rest_framework_simplejwt.authentication import JWTAuthentication
                auth_result = JWTAuthentication().authenticate(request)
                if auth_result:
                    user, _ = auth_result
                    request.user = user  # Attach it for downstream
            except Exception:
                pass

        try:
            try:
                if connection.vendor == 'postgresql':
                    # RLS session variables must live for the entire request. Django runs in
                    # autocommit mode, so SET LOCAL only survives if we keep the request inside
                    # a real transaction boundary.
                    with transaction.atomic():
                        response = self._process_request(request, user)
                else:
                    response = self._process_request(request, user)
            except DatabaseError as exc:
                if self._is_rls_permission_error(exc):
                    logger.warning(
                        "RLS permission denied path=%s user=%s",
                        request.path,
                        getattr(getattr(request, "user", None), "username", "anonymous"),
                    )
                    response = self._handle_rls_error(request)
                else:
                    raise
        finally:
            # Thread-local cleanup is still required even though the PostgreSQL session
            # variables are transaction-scoped and automatically cleared on commit/rollback.
            set_current_institute(None)
            set_tenant_bypass(False)
            
        return response

from core.utils import log_activity

class AuditLogMiddleware:
    """
    Automatically logs POST, PUT, DELETE requests that modify data.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # We capture the response first so we know if it succeeded
        response = self.get_response(request)
        
        # Log successful modifying requests (status codes 200-399)
        if request.method in ['POST', 'PUT', 'DELETE', 'PATCH'] and 200 <= response.status_code < 400:
            # Skip logging for the log view itself or login/logout to prevent noise
            path = request.path.lower()
            if 'login' not in path and 'logout' not in path and 'audit' not in path:
                # Infer module from the first part of the URL path or app name
                module = path.strip('/').split('/')[0].title() if path.strip('/') else 'System'
                
                # We skip detailed description in middleware (can be enhanced),
                # just noting the endpoint hit.
                log_activity(
                    request=request,
                    module=module,
                    action=request.method,
                    description=f"Action via {path}"
                )
                
        return response
