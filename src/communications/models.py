from django.db import models
from core.models import BaseTenantModel

class ProviderType(models.TextChoices):
    TWILIO = 'TWILIO', 'Twilio API'
    META = 'META', 'Meta WhatsApp API'

class WhatsAppProvider(BaseTenantModel):
    """
    Tenant-specific configuration for WhatsApp Providers.
    Allows each institute to bring their own WhatsApp API credentials.
    """
    provider_type = models.CharField(max_length=20, choices=ProviderType.choices, default=ProviderType.TWILIO)
    api_key = models.CharField(max_length=255, help_text="Twilio Account SID or Meta Bearer Token")
    api_secret = models.CharField(max_length=255, help_text="Twilio Auth Token (leave blank for Meta)")
    phone_number_id = models.CharField(max_length=100, help_text="Sender Phone Number ID or Twilio WhatsApp Number")
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.get_provider_type_display()} - {self.phone_number_id}"

class TemplateType(models.TextChoices):
    FEE_REMINDER = 'FEE_REMINDER', 'Fee Reminder'
    ATTENDANCE = 'ATTENDANCE', 'Attendance Alert'
    ADMISSION = 'ADMISSION', 'Admission Confirmation'
    GENERAL = 'GENERAL', 'General/Manual Broadcast'

class CommunicationTemplate(BaseTenantModel):
    """
    Message templates. Stores the template body and any external IDs required by Meta/Twilio for pre-approved templates.
    """
    name = models.CharField(max_length=100)
    template_type = models.CharField(max_length=20, choices=TemplateType.choices, default=TemplateType.GENERAL)
    body = models.TextField(help_text="Use {name}, {amount}, etc. for dynamic variables.")
    external_template_id = models.CharField(max_length=100, blank=True, null=True, help_text="External Template ID if pre-approved by WhatsApp")
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name} ({self.get_template_type_display()})"

class MessageStatus(models.TextChoices):
    PENDING = 'PENDING', 'Pending'
    SENT = 'SENT', 'Sent'
    DELIVERED = 'DELIVERED', 'Delivered'
    FAILED = 'FAILED', 'Failed'
    READ = 'READ', 'Read'

class CommunicationLog(BaseTenantModel):
    """
    Tracks every outbound communication for billing, auditing, and retry mechanisms.
    """
    recipient_name = models.CharField(max_length=150)
    phone_number = models.CharField(max_length=20)
    template_used = models.ForeignKey(CommunicationTemplate, on_delete=models.SET_NULL, null=True, blank=True)
    message_body = models.TextField()
    status = models.CharField(max_length=20, choices=MessageStatus.choices, default=MessageStatus.PENDING)
    provider_message_id = models.CharField(max_length=150, blank=True, null=True)
    error_message = models.TextField(blank=True, null=True)
    retry_count = models.IntegerField(default=0)
    sent_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"To: {self.phone_number} - {self.status}"
