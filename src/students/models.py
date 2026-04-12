from django.db import models
from core.models import BaseTenantModel

class Student(BaseTenantModel):
    class Status(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Active'
        DROPPED = 'DROPPED', 'Dropped'
        ALUMNI = 'ALUMNI', 'Alumni'

    enrollment_no = models.CharField(max_length=50, unique=True)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    dob = models.DateField()
    gender = models.CharField(max_length=10, null=True, blank=True)
    phone = models.CharField(max_length=20)
    email = models.EmailField(null=True, blank=True)
    address = models.TextField(null=True, blank=True)
    
    # Media
    photo = models.ImageField(upload_to='students/photos/', null=True, blank=True)
    id_proof = models.FileField(upload_to='students/documents/', null=True, blank=True)
    
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)

    def get_full_name(self):
        return f"{self.first_name} {self.last_name}"

    def __str__(self):
        return f"{self.enrollment_no} - {self.get_full_name()}"
