from django.core.exceptions import PermissionDenied
from functools import wraps
from django.contrib.auth.mixins import UserPassesTestMixin
from django.shortcuts import redirect
from django.contrib import messages

def role_required(allowed_roles):
    """
    Decorator for views that checks whether a user has a specific role.
    Usage: @role_required(['SUPER_ADMIN', 'INSTITUTE_ADMIN'])
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect('login')
            if request.user.role in allowed_roles or request.user.is_superadmin:
                return view_func(request, *args, **kwargs)
            messages.error(request, "You do not have permission to access this resource.")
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
        messages.error(self.request, "You do not have permission to access this resource.")
        return redirect('dashboard')
