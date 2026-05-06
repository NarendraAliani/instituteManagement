from django.db import models

class Lead(models.Model):
    """
    Captures potential customer enquiries from the landing page.
    """
    class Status(models.TextChoices):
        NEW = 'NEW', 'New'
        CONTACTED = 'CONTACTED', 'Contacted'
        QUALIFIED = 'QUALIFIED', 'Qualified'
        CONVERTED = 'CONVERTED', 'Converted'
        LOST = 'LOST', 'Lost'

    full_name = models.CharField(max_length=255)
    email = models.EmailField()
    institute_name = models.CharField(max_length=255, blank=True, null=True)
    phone_number = models.CharField(max_length=20, blank=True, null=True)
    message = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    # Updated status field
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.NEW)
    is_processed = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.full_name} ({self.institute_name or 'No Institute'})"

    class Meta:
        ordering = ['-created_at']

class DemoRequest(models.Model):
    """
    Captures detailed leads from the Demo Booking Modal.
    """
    class Status(models.TextChoices):
        NEW = 'NEW', 'New'
        CONTACTED = 'CONTACTED', 'Contacted'
        QUALIFIED = 'QUALIFIED', 'Qualified'
        CONVERTED = 'CONVERTED', 'Converted'
        LOST = 'LOST', 'Lost'

    name = models.CharField(max_length=100)
    institute_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=15)
    email = models.EmailField(blank=True, null=True)
    students = models.CharField(max_length=50)
    message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    # Updated status field
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.NEW)
    is_processed = models.BooleanField(default=False)

    def __str__(self):
        return f"Demo: {self.name} ({self.institute_name})"

    class Meta:
        ordering = ['-created_at']
