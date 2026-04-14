from django.db import models
from core.models import BaseTenantModel
from academics.models import Course, Batch

class Student(BaseTenantModel):
    class Status(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Active'
        DROPPED = 'DROPPED', 'Dropped'
        ALUMNI = 'ALUMNI', 'Alumni'

    class Gender(models.TextChoices):
        MALE = 'M', 'Male'
        FEMALE = 'F', 'Female'
        OTHER = 'O', 'Other'

    enrollment_no = models.CharField(max_length=50, unique=True)
    
    # Precise Name Storage
    first_name = models.CharField(max_length=100)
    middle_name = models.CharField(max_length=100, null=True, blank=True)
    last_name = models.CharField(max_length=100)
    
    father_first_name = models.CharField(max_length=100)
    father_middle_name = models.CharField(max_length=100, null=True, blank=True)
    father_last_name = models.CharField(max_length=100)
    
    dob = models.DateField()
    gender = models.CharField(max_length=2, choices=Gender.choices)
    
    email = models.EmailField(null=True, blank=True)
    whatsapp_number = models.CharField(max_length=20)
    telegram_number = models.CharField(max_length=20, null=True, blank=True)
    
    address = models.TextField()
    
    qualification = models.CharField(max_length=150, null=True, blank=True)
    occupation = models.CharField(max_length=50, choices=[('Student', 'Student'), ('Professional', 'Professional')])
    college_name = models.CharField(max_length=200, null=True, blank=True)
    
    source_medium = models.CharField(max_length=255, null=True, blank=True)
    
    # Media
    photo = models.ImageField(upload_to='students/photos/', null=True, blank=True)
    id_proof = models.FileField(upload_to='students/documents/', null=True, blank=True)
    
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)

    def get_full_name(self):
        parts = [self.first_name, self.middle_name, self.last_name]
        return " ".join([p for p in parts if p])

    def __str__(self):
        return f"{self.enrollment_no} - {self.get_full_name()}"

class Enrollment(BaseTenantModel):
    class Status(models.TextChoices):
        ENROLLED = 'ENROLLED', 'Enrolled'
        COMPLETED = 'COMPLETED', 'Completed'
        DROPPED = 'DROPPED', 'Dropped'

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='enrollments')
    course = models.ForeignKey(Course, on_delete=models.PROTECT, related_name='enrollments')
    batch = models.ForeignKey(Batch, on_delete=models.SET_NULL, null=True, blank=True, related_name='enrollments')
    
    base_fee = models.DecimalField(max_digits=10, decimal_places=2)
    discount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    net_fee = models.DecimalField(max_digits=10, decimal_places=2)
    
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ENROLLED)
    
    def __str__(self):
        return f"{self.student.enrollment_no} -> {self.course.code}"

class Attendance(BaseTenantModel):
    batch = models.ForeignKey(Batch, on_delete=models.CASCADE, related_name='attendance_records')
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='attendance_records')
    date = models.DateField()
    status = models.CharField(max_length=20, choices=[('Present', 'Present'), ('Absent', 'Absent'), ('Late', 'Late')])
