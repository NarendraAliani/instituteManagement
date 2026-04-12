import uuid
from django.contrib.auth.models import AbstractUser
from django.db import models

class User(AbstractUser):
    """
    Custom user model supporting global SuperAdmins and Tenant-specific users (InstituteAdmin, Staff).
    """
    class Role(models.TextChoices):
        SUPER_ADMIN = 'SUPER_ADMIN', 'Super Admin'
        INSTITUTE_ADMIN = 'INSTITUTE_ADMIN', 'Institute Admin'
        STAFF = 'STAFF', 'Staff'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    institute = models.ForeignKey('institutes.Institute', on_delete=models.CASCADE, null=True, blank=True, related_name='users')
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.STAFF)
    
    # Phone number addition
    phone = models.CharField(max_length=20, null=True, blank=True)

    def is_superadmin(self):
        return self.role == self.Role.SUPER_ADMIN

    def __str__(self):
        return f"{self.username} - {self.role}"
