import logging
from celery import shared_task
from django.utils import timezone
from datetime import timedelta
from .models import OnlinePayment
from .services.payments import PaymentService
from .utils import get_razorpay_client

logger = logging.getLogger(__name__)

@shared_task(bind=True, max_retries=3)
def reconcile_stale_payments(self):
    """
    Background job to reconcile 'PENDING' payments that haven't been updated for 1 hour.
    Queries Razorpay API for order status and recovers the state if paid.
    """
    stale_threshold = timezone.now() - timedelta(hours=1)
    pending_payments = OnlinePayment.objects.filter(
        status=OnlinePayment.Status.PENDING,
        created_at__lt=stale_threshold,
        created_at__gt=timezone.now() - timedelta(days=2) # Only check last 2 days
    )

    count = 0
    recovered = 0
    
    for payment in pending_payments:
        try:
            count += 1
            client = get_razorpay_client(payment.institute)
            if not client:
                continue

            # Query Razorpay for the order details
            order = client.order.fetch(payment.razorpay_order_id)
            
            if order['status'] == 'paid':
                # Find the payment ID associated with this order
                payments = client.order.payments(payment.razorpay_order_id)
                if payments['items']:
                    latest_payment = payments['items'][0]
                    if latest_payment['status'] == 'captured':
                        # Recover the payment record
                        PaymentService.process_payment_success(
                            order_id=payment.razorpay_order_id,
                            payment_id=latest_payment['id'],
                            signature='RECONCILED_BY_SYSTEM',
                            payload=latest_payment,
                            actor='reconciliation_engine'
                        )
                        recovered += 1
                        logger.info(f"Recovered stale payment: {payment.razorpay_order_id}")
            
            elif order['status'] == 'attempted' and payment.created_at < timezone.now() - timedelta(hours=24):
                # If order was attempted but never paid after 24 hours, mark as expired/failed
                payment.status = OnlinePayment.Status.EXPIRED
                payment.save()
                
        except Exception as e:
            logger.error(f"Error reconciling payment {payment.razorpay_order_id}: {str(e)}")

    return f"Processed {count} stale payments, recovered {recovered}."

@shared_task
def cleanup_expired_orders():
    """
    Cleans up very old pending orders.
    """
    old_threshold = timezone.now() - timedelta(days=7)
    deleted, _ = OnlinePayment.objects.filter(
        status=OnlinePayment.Status.PENDING,
        created_at__lt=old_threshold
    ).delete()
    return f"Cleaned up {deleted} expired orders."
