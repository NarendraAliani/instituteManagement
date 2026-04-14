from django.db import models
from core.models import BaseTenantModel
from students.models import Enrollment

class FeeReceipt(BaseTenantModel):
    class PaymentMode(models.TextChoices):
        CASH = 'CASH', 'Cash'
        ONLINE = 'ONLINE', 'Online (UPI/Card)'
        CHEQUE = 'CHEQUE', 'Cheque/DD'

    enrollment = models.ForeignKey(Enrollment, on_delete=models.PROTECT, related_name='fee_receipts')
    receipt_no = models.CharField(max_length=50, unique=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_mode = models.CharField(max_length=20, choices=PaymentMode.choices)
    
    date = models.DateTimeField(auto_now_add=True)
    
    # Reference for transaction ID, cheque number, etc.
    transaction_reference = models.CharField(max_length=100, null=True, blank=True)
    
    # recorded_by usually references the User who took the payment
    recorded_by = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True, related_name='recorded_receipts')
    
    def __str__(self):
        return f"{self.receipt_no} - {self.amount}"
