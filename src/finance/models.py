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
