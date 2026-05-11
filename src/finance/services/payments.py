import logging
from django.db import transaction
from django.utils import timezone
from decimal import Decimal
from ..models import OnlinePayment, PaymentAuditLog, FeeReceipt
from ..utils import get_razorpay_client

logger = logging.getLogger(__name__)

class PaymentService:
    @staticmethod
    @transaction.atomic
    def record_audit(payment, event_type, status_before=None, status_after=None, payload=None, message=None, actor='system', ip_address=None):
        """
        Creates an immutable audit log entry for a payment event.
        """
        return PaymentAuditLog.objects.create(
            institute=payment.institute,
            online_payment=payment,
            event_type=event_type,
            status_before=status_before,
            status_after=status_after,
            payload=payload,
            message=message,
            actor=actor,
            ip_address=ip_address
        )

    @staticmethod
    @transaction.atomic
    def process_payment_success(order_id, payment_id, signature, payload=None, actor='webhook', ip_address=None):
        """
        Processes a successful payment verification. 
        Uses select_for_update to prevent race conditions during concurrent webhook/callback hits.
        """
        # 1. Lock the payment record
        payment = OnlinePayment.objects.select_for_update().get(razorpay_order_id=order_id)
        
        status_before = payment.status
        
        # 2. Idempotency check: If already success, skip processing
        if payment.status == OnlinePayment.Status.SUCCESS:
            logger.info(f"Payment {order_id} already marked as success. Skipping.")
            return payment, False

        # 3. Update payment record
        payment.razorpay_payment_id = payment_id
        payment.razorpay_signature = signature
        payment.status = OnlinePayment.Status.SUCCESS
        payment.save()

        # 4. Create Fee Receipt
        # Note: We use the enrollment's institute for the receipt
        receipt = FeeReceipt.objects.create(
            institute=payment.institute,
            enrollment=payment.enrollment,
            receipt_no=f"RCPT-ONL-{payment.id}", # Can be customized
            amount=payment.amount,
            payment_mode=FeeReceipt.PaymentMode.ONLINE,
            transaction_reference=payment_id,
            date=timezone.now().date()
        )

        # 5. Record Audit Log
        PaymentService.record_audit(
            payment=payment,
            event_type=PaymentAuditLog.EventType.STATUS_CHANGE,
            status_before=status_before,
            status_after=OnlinePayment.Status.SUCCESS,
            payload=payload,
            message=f"Payment verified successfully. Receipt {receipt.receipt_no} generated.",
            actor=actor,
            ip_address=ip_address
        )

        return payment, True

    @staticmethod
    @transaction.atomic
    def process_payment_failure(order_id, error_code, error_description, payload=None, actor='webhook', ip_address=None):
        """
        Records a payment failure.
        """
        payment = OnlinePayment.objects.select_for_update().get(razorpay_order_id=order_id)
        
        status_before = payment.status
        
        # Skip if already in terminal state
        if payment.status in [OnlinePayment.Status.SUCCESS, OnlinePayment.Status.FAILED]:
            return payment, False

        payment.status = OnlinePayment.Status.FAILED
        payment.failure_reason = f"{error_code}: {error_description}"
        payment.save()

        PaymentService.record_audit(
            payment=payment,
            event_type=PaymentAuditLog.EventType.STATUS_CHANGE,
            status_before=status_before,
            status_after=OnlinePayment.Status.FAILED,
            payload=payload,
            message=f"Payment failed. Error: {error_description}",
            actor=actor,
            ip_address=ip_address
        )

        return payment, True

    @staticmethod
    @transaction.atomic
    def process_refund(payment_id, amount=None, reason=None, actor='admin'):
        """
        Initiates a refund for a successful payment.
        Validates the amount against the original payment.
        """
        payment = OnlinePayment.objects.select_for_update().get(id=payment_id)
        
        if payment.status != OnlinePayment.Status.SUCCESS:
            raise ValueError("Only successful payments can be refunded.")

        refund_amount = Decimal(str(amount)) if amount else payment.amount
        if refund_amount > payment.amount:
            raise ValueError("Refund amount cannot exceed the original payment.")

        # 1. Call Razorpay API to process refund
        client = get_razorpay_client(payment.institute)
        try:
            refund_resp = client.payment.refund(payment.razorpay_payment_id, {
                "amount": int(refund_amount * 100),
                "notes": {"reason": reason or "Customer requested"}
            })
            
            # 2. Update status and log audit
            payment.status = OnlinePayment.Status.REFUNDED
            payment.save()

            PaymentService.record_audit(
                payment=payment,
                event_type=PaymentAuditLog.EventType.REFUND,
                status_before=OnlinePayment.Status.SUCCESS,
                status_after=OnlinePayment.Status.REFUNDED,
                payload=refund_resp,
                message=f"Refund of ₹{refund_amount} processed. Reason: {reason}",
                actor=actor
            )
            
            return payment
        except Exception as e:
            logger.error(f"Razorpay Refund Failed: {str(e)}")
            raise
