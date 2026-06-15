from django.core.exceptions import PermissionDenied
from functools import wraps
from django.contrib.auth.mixins import UserPassesTestMixin
from django.shortcuts import redirect
from django.contrib import messages
from django.contrib.messages.api import MessageFailure
from rest_framework.permissions import BasePermission

from core.rbac import has_perm

def role_required(allowed_roles):
    """
    Decorator for views that checks whether a user has a specific role.
    Usage: @role_required(['SUPER_ADMIN', 'INSTITUTE_ADMIN'])
    """
    if isinstance(allowed_roles, str):
        allowed_roles = [allowed_roles]
    else:
        allowed_roles = list(allowed_roles or [])

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect('login')
            if request.user.role in allowed_roles or request.user.is_superadmin:
                return view_func(request, *args, **kwargs)
            try:
                messages.error(request, "You do not have permission to access this resource.")
            except MessageFailure:
                pass
            return redirect('dashboard')
        return _wrapped_view
    return decorator

class RoleRequiredMixin(UserPassesTestMixin):
    """
    Mixin for class-based views to enforce role checks.
    """
    allowed_roles = []

    def test_func(self):
        user = self.request.user
        if not user.is_authenticated:
            return False
        if user.is_superadmin:
            return True
        return user.role in self.allowed_roles

    def handle_no_permission(self):
        try:
            messages.error(self.request, "You do not have permission to access this resource.")
        except MessageFailure:
            pass
        return redirect('dashboard')


class PermissionRequiredMixin(UserPassesTestMixin):
    """CBV mixin that gates access on a single RBAC permission string.

    Usage::

        class MyView(PermissionRequiredMixin, ListView):
            required_permission = P.STUDENTS_VIEW
    """
    required_permission: str = ""

    def test_func(self):
        return has_perm(self.request.user, self.required_permission)

    def handle_no_permission(self):
        if not self.request.user.is_authenticated:
            return redirect('login')
        try:
            messages.error(self.request, "You do not have permission to access this resource.")
        except MessageFailure:
            pass
        return redirect('dashboard')


def permission_required(perm: str):
    """Decorator for function-based views.

    Usage::

        @permission_required(P.FEES_ADD)
        def my_view(request): ...
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect('login')
            if not has_perm(request.user, perm):
                try:
                    messages.error(request, "You do not have permission to access this resource.")
                except MessageFailure:
                    pass
                return redirect('dashboard')
            return view_func(request, *args, **kwargs)
        return _wrapped
    return decorator


class HasPermission(BasePermission):
    """DRF permission class for API views.

    Usage::

        class MyAPIView(APIView):
            permission_classes = [IsAuthenticated, HasPermission]
            required_permission = P.STUDENTS_VIEW
    """

    def has_permission(self, request, view):
        perm = getattr(view, 'required_permission', '')
        return has_perm(request.user, perm)


class ActionHasPermission(BasePermission):
    """DRF permission for ViewSets that maps action names to RBAC permission strings.

    Usage::

        class MyViewSet(viewsets.ModelViewSet):
            permission_classes = [IsAuthenticated, ActionHasPermission]
            action_permissions = {
                'list':           P.STUDENTS_VIEW,
                'retrieve':       P.STUDENTS_VIEW,
                'create':         P.STUDENTS_ADD,
                'update':         P.STUDENTS_CHANGE,
                'partial_update': P.STUDENTS_CHANGE,
                'destroy':        P.STUDENTS_DELETE,
            }

    Falls back to ``required_permission`` if ``action_permissions`` is absent or
    the current action has no entry.
    """

    def has_permission(self, request, view):
        action = getattr(view, 'action', None)
        action_map = getattr(view, 'action_permissions', {})
        if action_map and action is not None:
            perm = action_map.get(action, '')
        else:
            perm = getattr(view, 'required_permission', '')
        return has_perm(request.user, perm)
