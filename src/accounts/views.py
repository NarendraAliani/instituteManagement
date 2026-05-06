from django.views.generic import ListView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib import messages
from django.shortcuts import redirect
from django.contrib.auth.hashers import make_password
from .models import User
from institutes.models import Institute

class UserListView(LoginRequiredMixin, ListView):
    model = User
    template_name = 'users.html'
    context_object_name = 'users'
    
    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_superadmin:
            messages.error(request, "Access Denied: Only Super Admin can manage users and roles.")
            return redirect('dashboard')
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        if self.request.user.is_superadmin:
            return User.objects.all()
        return User.objects.filter(institute=self.request.user.institute)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.request.user.is_superadmin:
            context['institutes'] = Institute.objects.filter(is_active=True)
        elif self.request.user.institute:
            context['institutes'] = Institute.objects.filter(id=self.request.user.institute.id)
        else:
            context['institutes'] = Institute.objects.none()
        return context

    def post(self, request, *args, **kwargs):
        full_name = request.POST.get('full_name', '')
        email = request.POST.get('email')
        role = request.POST.get('role', User.Role.STAFF)
        
        # Security: Only SuperAdmins can create other SuperAdmins
        if role == User.Role.SUPER_ADMIN and not request.user.is_superadmin:
            role = User.Role.STAFF
        password = request.POST.get('password')
        
        if not email or not password:
            messages.error(request, "Email and password are required.")
            return redirect('users')

        if request.user.is_superadmin:
            institute_id = request.POST.get('institute_id')
            institute = Institute.objects.filter(id=institute_id).first()
        else:
            institute = request.user.institute

        # Split full_name
        names = full_name.split(' ', 1)
        first_name = names[0]
        last_name = names[1] if len(names) > 1 else ''

        User.objects.create_user(
            username=email,
            email=email,
            first_name=first_name,
            last_name=last_name,
            role=role,
            institute=institute,
            password=password
        )
        messages.success(request, f"User '{email}' created successfully.")
        return redirect('users')
