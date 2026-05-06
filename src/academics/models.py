from django.db import models
from core.models import BaseTenantModel

class Course(BaseTenantModel):
    class DurationType(models.TextChoices):
        MONTHS = 'Months', 'Months'
        HOURS = 'Hours', 'Hours'

    code = models.CharField(max_length=20)
    name = models.CharField(max_length=150)
    duration_value = models.IntegerField()
    duration_type = models.CharField(max_length=20, choices=DurationType.choices, default=DurationType.MONTHS)
    standard_fee = models.DecimalField(max_digits=10, decimal_places=2)
    
    brochure = models.FileField(upload_to='courses/brochures/', null=True, blank=True)
    details_url = models.URLField(null=True, blank=True)
    description = models.TextField(null=True, blank=True)
    
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.code} - {self.name}"

class Faculty(BaseTenantModel):
    name = models.CharField(max_length=150)
    specialization = models.CharField(max_length=150, null=True, blank=True)
    dob = models.DateField(null=True, blank=True)
    email = models.EmailField(null=True, blank=True)
    
    contact_1 = models.CharField(max_length=20)
    contact_2 = models.CharField(max_length=20, null=True, blank=True)
    skills = models.CharField(max_length=255, null=True, blank=True, help_text="Comma separated skills")
    photo = models.ImageField(upload_to='faculty/photos/', null=True, blank=True)
    
    def __str__(self):
        return self.name

class Batch(BaseTenantModel):
    batch_name = models.CharField(max_length=100)
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='batches')
    faculty = models.ForeignKey(Faculty, on_delete=models.SET_NULL, null=True, blank=True, related_name='batches')
    max_students = models.IntegerField(default=30)
    
    start_date = models.DateField()
    expected_end_date = models.DateField(null=True, blank=True)
    
    # Store selected days as comma separated string e.g. "Mon,Wed,Fri"
    days_pattern = models.CharField(max_length=100)
    
    telegram_group_id = models.CharField(max_length=100, null=True, blank=True, help_text="Telegram Group ID for batch-wise notifications")
    
    start_time = models.TimeField()
    end_time = models.TimeField()
    
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.batch_name} ({self.course.code})"
