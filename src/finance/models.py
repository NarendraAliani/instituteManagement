from django.db import models
from django.utils import timezone
from core.models import BaseTenantModel
from students.models import Enrollment

class FeeReceipt(BaseTenantModel):
    class PaymentMode(models.TextChoices):
        CASH = 'CASH', 'Cash'
        ONLINE = 'ONLINE', 'Online (UPI/Card)'
        CHEQUE = 'CHEQUE', 'Cheque/DD'

    enrollment = models.ForeignKey(Enrollment, on_delete=models.PROTECT, related_name='fee_receipts')
    receipt_no = models.CharField(max_length=50)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_mode = models.CharField(max_length=20, choices=PaymentMode.choices)
    
    date = models.DateField(default=timezone.now)
    
    # Reference for transaction ID, cheque number, etc.
    transaction_reference = models.CharField(max_length=100, null=True, blank=True)
    
    # recorded_by usually references the User who took the payment
    recorded_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True, related_name='recorded_receipts')

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['receipt_no', 'institute'], name='unique_receipt_per_institute'),
        ]
    
    def __str__(self):
        return f"{self.receipt_no} - {self.amount}"

class ExpenseCategory(BaseTenantModel):
    name = models.CharField(max_length=100)
    description = models.TextField(null=True, blank=True)

    class Meta:
        verbose_name_plural = "Expense Categories"

    def __str__(self):
        return self.name

class Expense(BaseTenantModel):
    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'

    title = models.CharField(max_length=255)
    category = models.ForeignKey(ExpenseCategory, on_delete=models.SET_NULL, null=True, related_name='expenses')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    date = models.DateField(default=timezone.now)
    vendor_name = models.CharField(max_length=255, null=True, blank=True)
    payment_mode = models.CharField(max_length=50, choices=FeeReceipt.PaymentMode.choices, default=FeeReceipt.PaymentMode.CASH)
    bill_image = models.ImageField(upload_to='expenses/bills/', null=True, blank=True)
    description = models.TextField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    recorded_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True, related_name='recorded_expenses')

    def __str__(self):
        return f"{self.title} - {self.amount}"

class OnlinePayment(BaseTenantModel):
    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        AUTHORIZED = 'AUTHORIZED', 'Authorized'
        SUCCESS = 'SUCCESS', 'Success'
        FAILED = 'FAILED', 'Failed'
        REFUNDED = 'REFUNDED', 'Refunded'
        EXPIRED = 'EXPIRED', 'Expired'

    enrollment = models.ForeignKey(Enrollment, on_delete=models.CASCADE, related_name='online_payments')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    
    razorpay_order_id = models.CharField(max_length=100, unique=True)
    razorpay_payment_id = models.CharField(max_length=100, null=True, blank=True)
    razorpay_signature = models.CharField(max_length=255, null=True, blank=True)
    
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    failure_reason = models.TextField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.razorpay_order_id} - {self.status}"

class PaymentAuditLog(BaseTenantModel):
    """
    Immutable audit log for all payment-related events.
    """
    class EventType(models.TextChoices):
        INITIATED = 'INITIATED', 'Payment Initiated'
        WEBHOOK_RECEIVED = 'WEBHOOK_RECEIVED', 'Webhook Received'
        STATUS_CHANGE = 'STATUS_CHANGE', 'Status Changed'
        VERIFICATION_FAILED = 'VERIFICATION_FAILED', 'Verification Failed'
        RECONCILIATION = 'RECONCILIATION', 'Reconciliation'
        REFUND = 'REFUND', 'Refund Processed'
        MANUAL_ACTION = 'MANUAL_ACTION', 'Manual Admin Action'

    online_payment = models.ForeignKey(OnlinePayment, on_delete=models.CASCADE, related_name='audit_logs')
    event_type = models.CharField(max_length=50, choices=EventType.choices)
    
    status_before = models.CharField(max_length=20, null=True, blank=True)
    status_after = models.CharField(max_length=20, null=True, blank=True)
    
    payload = models.JSONField(null=True, blank=True, help_text="Original request/webhook payload")
    message = models.TextField(null=True, blank=True)
    
    actor = models.CharField(max_length=100, null=True, blank=True, help_text="User or system process")
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Payment Audit Log"

    def __str__(self):
        return f"{self.online_payment.razorpay_order_id} - {self.event_type}"

class FailedWebhookLog(BaseTenantModel):
    """
    Dead-letter storage for webhooks that failed processing or signature verification.
    """
    webhook_id = models.CharField(max_length=100, null=True, blank=True)
    event_name = models.CharField(max_length=100, null=True, blank=True)
    payload = models.JSONField()
    error_message = models.TextField()
    
    is_resolved = models.BooleanField(default=False)
    resolution_notes = models.TextField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Failed Webhook Log"

    def __str__(self):
        return f"Failed Webhook {self.webhook_id} - {self.event_name}"


class ProcessedWebhookEvent(BaseTenantModel):
    """
    Idempotency/replay protection for webhook processing.

    Stores a stable event key derived from the webhook payload (prefer vendor event id,
    otherwise a hash of the raw request body) so duplicate deliveries are ignored.
    """
    event_key = models.CharField(max_length=128)
    provider = models.CharField(max_length=50, default="razorpay")
    signature = models.CharField(max_length=255, null=True, blank=True)
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["institute", "provider", "event_key"],
                name="unique_webhook_event_per_tenant",
            ),
        ]

    def __str__(self):
        return f"{self.provider}:{self.event_key}"
