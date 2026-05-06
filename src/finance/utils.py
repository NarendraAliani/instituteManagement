import hmac
import hashlib
import logging
from django.conf import settings
from finance.models import PaymentTransaction

logger = logging.getLogger(__name__)

def verify_razorpay_signature(payload, signature, secret=None):
    """
    Standard Razorpay webhook signature validation.
    """
    if not secret:
        secret = settings.RAZORPAY_WEBHOOK_SECRET

    expected_signature = hmac.new(
        secret.encode(),
        payload.encode(),
        hashlib.sha256
    ).hexdigest()

    return hmac.compare_digest(expected_signature, signature)

def is_payment_processed(payment_id):
    """
    Idempotency check: verify if this payment ID has already been handled.
    """
    return PaymentTransaction.objects.filter(gateway_payment_id=payment_id, status='SUCCESS').exists()
