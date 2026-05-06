from django.db import models
from django.core.validators import RegexValidator
from core.models import BaseTenantModel
from academics.models import Course, Batch


class Enquiry(BaseTenantModel):
    """Pre-admission enquiry from a prospective student."""
    class Status(models.TextChoices):
        NEW = 'NEW', 'New'
        CONTACTED = 'CONTACTED', 'Contacted'
        FOLLOWUP = 'FOLLOWUP', 'Follow-up'
        INTERESTED = 'INTERESTED', 'Interested'
        CONVERTED = 'CONVERTED', 'Converted'
        LOST = 'LOST', 'Lost'

    class Source(models.TextChoices):
        WALKIN = 'WALKIN', 'Walk-in'
        PHONE = 'PHONE', 'Phone Call'
        WHATSAPP = 'WHATSAPP', 'WhatsApp'
        GOOGLE_FORM = 'GOOGLE_FORM', 'Google Form'
        WEBSITE = 'WEBSITE', 'Website'
        SOCIAL_MEDIA = 'SOCIAL_MEDIA', 'Social Media'
        REFERRAL = 'REFERRAL', 'Referral'
        OTHER = 'OTHER', 'Other'

    # Contact Info
    name = models.CharField(max_length=200)
    phone = models.CharField(max_length=20)
    email = models.EmailField(null=True, blank=True)
    
    # Enquiry Details
    course_interest = models.ForeignKey(
        Course, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='enquiries',
        help_text="Course the prospect is interested in"
    )
    course_interest_text = models.CharField(
        max_length=200, null=True, blank=True,
        help_text="Free text course interest (used by Google Form submissions)"
    )
    
    source = models.CharField(max_length=20, choices=Source.choices, default=Source.WALKIN)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.NEW)
    
    # Follow-up
    next_followup_date = models.DateField(null=True, blank=True)
    notes = models.TextField(null=True, blank=True)
    
    # If converted, link to the Student record
    converted_student = models.ForeignKey(
        'Student', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='source_enquiry'
    )
    
    # Assigned counselor/staff
    assigned_to = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='assigned_enquiries'
    )

    class Meta:
        verbose_name_plural = "Enquiries"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name} - {self.phone} ({self.get_status_display()})"


class EnquiryFollowUp(BaseTenantModel):
    """Follow-up record for an enquiry."""
    enquiry = models.ForeignKey(Enquiry, on_delete=models.CASCADE, related_name='followups')
    note = models.TextField()
    status_changed_to = models.CharField(
        max_length=20, choices=Enquiry.Status.choices,
        null=True, blank=True
    )
    next_followup_date = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL, null=True, blank=True
    )

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Follow-up for {self.enquiry.name} on {self.created_at}"



class Student(BaseTenantModel):
    class Status(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Active'
        DROPPED = 'DROPPED', 'Dropped'
        ALUMNI = 'ALUMNI', 'Alumni'

    class Gender(models.TextChoices):
        MALE = 'M', 'Male'
        FEMALE = 'F', 'Female'
        OTHER = 'O', 'Other'

    enrollment_no = models.CharField(max_length=50)
    
    # Precise Name Storage
    first_name = models.CharField(max_length=100)
    middle_name = models.CharField(max_length=100, null=True, blank=True)
    last_name = models.CharField(max_length=100)
    
    father_first_name = models.CharField(max_length=100, null=True, blank=True)
    father_middle_name = models.CharField(max_length=100, null=True, blank=True)
    father_last_name = models.CharField(max_length=100, null=True, blank=True)
    
    dob = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=2, choices=Gender.choices, null=True, blank=True)
    
    # Validators
    phone_validator = RegexValidator(
        regex=r'^\d{10,15}$',
        message="Phone number must be entered in the format: '9999999999'. Up to 15 digits allowed."
    )

    email = models.EmailField(null=True, blank=True)
    whatsapp_number = models.CharField(max_length=20, validators=[phone_validator])
    telegram_number = models.CharField(max_length=20, validators=[phone_validator], null=True, blank=True)
    
    address = models.TextField(null=True, blank=True)
    
    qualification = models.CharField(max_length=150, null=True, blank=True)
    occupation = models.CharField(max_length=50, choices=[('Student', 'Student'), ('Professional', 'Professional')])
    college_name = models.CharField(max_length=200, null=True, blank=True)
    
    source_medium = models.CharField(max_length=255, null=True, blank=True)
    
    # Media
    photo = models.ImageField(upload_to='students/photos/', null=True, blank=True)
    id_proof = models.FileField(upload_to='students/documents/', null=True, blank=True)
    
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)

    def clean(self):
        super().clean()
        
        # Clean Sentinel/Invalid Values
        sentinels = ['0', '-', 'na', 'n/a', 'none', 'null', '.']
        
        # Clean phone numbers
        if self.whatsapp_number and self.whatsapp_number.lower().strip() in sentinels:
            self.whatsapp_number = ''
        if self.telegram_number and self.telegram_number.lower().strip() in sentinels:
            self.telegram_number = ''
            
        # Clean names
        if self.first_name and self.first_name.lower().strip() in sentinels:
            self.first_name = ''
        if self.last_name and self.last_name.lower().strip() in sentinels:
            self.last_name = ''

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def get_full_name(self):
        parts = [self.first_name, self.middle_name, self.last_name]
        return " ".join([p for p in parts if p])

    class Meta:
        indexes = [
            models.Index(fields=['email']),
            models.Index(fields=['whatsapp_number']),
            models.Index(fields=['enrollment_no']),
        ]
        constraints = [
            models.UniqueConstraint(fields=['email', 'institute'], name='unique_email_per_institute', condition=~models.Q(email="")),
            models.UniqueConstraint(fields=['enrollment_no', 'institute'], name='unique_enrollment_per_institute'),
        ]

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
    next_installment_date = models.DateField(null=True, blank=True)
    
    @property
    def payment_status(self):
        if self.pending_fee <= 0:
            return "Fully Paid"
        return "Pending"
    
    @property
    def total_paid(self):
        return sum(receipt.amount for receipt in self.fee_receipts.all())
        
    @property
    def pending_fee(self):
        return self.net_fee - self.total_paid
    
    def __str__(self):
        return f"{self.student.enrollment_no} -> {self.course.code}"

class Attendance(BaseTenantModel):
    batch = models.ForeignKey(Batch, on_delete=models.CASCADE, related_name='attendance_records')
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='attendance_records')
    date = models.DateField()
    status = models.CharField(max_length=20, choices=[('Present', 'Present'), ('Absent', 'Absent'), ('Late', 'Late')])

    class Meta:
        unique_together = ['institute', 'batch', 'student', 'date']

    def __str__(self):
        return f"{self.student.enrollment_no} - {self.date} - {self.status}"

class CertificateTemplate(BaseTenantModel):
    class BackgroundMode(models.TextChoices):
        CSS = 'CSS', 'CSS Background Image Layer'
        INLINE = 'INLINE', 'Inline Image Tag Behind Content'

    name = models.CharField(max_length=150)
    bg_image = models.ImageField(upload_to='certificates/backgrounds/', null=True, blank=True)
    background_mode = models.CharField(max_length=10, choices=BackgroundMode.choices, default=BackgroundMode.CSS)
    signature_image = models.ImageField(upload_to='certificates/signatures/', null=True, blank=True)
    html_content = models.TextField(
        default='<div class="title">Certificate</div>\n<div class="subtitle">This is to certify that</div>\n<div class="student-name">{{student_name}}</div>\n<div class="content">has completed {{course_name}}</div>',
        help_text="Placeholders available: {{student_name}}, {{course_name}}, {{issue_date}}, {{cert_no}}, {{father_name}}, {{batch_name}}, {{score}}"
    )
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name

class Certificate(BaseTenantModel):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='certificates')
    enrollment = models.ForeignKey(Enrollment, on_delete=models.CASCADE, related_name='certificates')
    template = models.ForeignKey(CertificateTemplate, on_delete=models.SET_NULL, null=True, blank=True)
    certificate_no = models.CharField(max_length=50)
    issue_date = models.DateField(auto_now_add=True)
    certificate_type = models.CharField(max_length=50, default='Course Completion')

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['certificate_no', 'institute'], name='unique_cert_per_institute'),
        ]
    
    def __str__(self):
        return f"{self.certificate_no} - {self.student.first_name}"

    @property
    def rendered_html(self):
        """Return the template HTML with all placeholders replaced by real data."""
        if not self.template:
            return ''
        html = self.template.html_content
        student = self.student
        father_parts = [student.father_first_name, student.father_middle_name, student.father_last_name]
        father_name = ' '.join([p for p in father_parts if p])
        institute_name = student.institute.name if student.institute else ''
        replacements = {
            'student_name': student.get_full_name(),
            'course_name': self.enrollment.course.name,
            'issue_date': self.issue_date.strftime('%d %B %Y'),
            'cert_no': self.certificate_no,
            'father_name': father_name,
            'batch_name': self.enrollment.batch.batch_name if self.enrollment.batch else 'N/A',
            'institute_name': institute_name,
            'certificate_type': self.certificate_type,
        }
        for key, value in replacements.items():
            html = html.replace('{{' + key + '}}', str(value))
            html = html.replace('{{ ' + key + ' }}', str(value))
        return html
