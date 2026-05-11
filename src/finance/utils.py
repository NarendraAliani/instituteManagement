import hmac
import hashlib
import logging
import sys
from types import ModuleType

# Shim for pkg_resources which is missing in Python 3.12+ standard library
# and required by the current version of the razorpay library.
try:
    import pkg_resources
except ImportError:
    mock_pkg = ModuleType('pkg_resources')
    mock_pkg.DistributionNotFound = type('DistributionNotFound', (Exception,), {})
    def mock_require(name):
        return [type('VersionObj', (object,), {'version': '1.4.2'})]
    mock_pkg.require = mock_require
    sys.modules['pkg_resources'] = mock_pkg

import razorpay
from django.conf import settings
from finance.models import OnlinePayment

logger = logging.getLogger(__name__)

def get_razorpay_webhook_secret(institute):
    """
    Returns the webhook secret for the institute (preferred) or the global fallback.
    """
    # Preferred: per-institute secret stored on Institute.
    secret = getattr(institute, "razorpay_webhook_secret", None) if institute else None
    secret = (secret or "").strip()
    if secret:
        return secret
    # Optional global fallback via settings.
    return (getattr(settings, "RAZORPAY_WEBHOOK_SECRET", "") or "").strip()

def get_razorpay_client(institute):
    """
    Returns a Razorpay client configured for the specific institute.
    Falls back to settings.RAZORPAY_KEY_ID if institute doesn't have keys.
    """
    key_id = institute.razorpay_key_id or getattr(settings, 'RAZORPAY_KEY_ID', None)
    key_secret = institute.razorpay_key_secret or getattr(settings, 'RAZORPAY_KEY_SECRET', None)
    
    if not key_id or not key_secret:
        logger.error(f"Razorpay keys not configured for institute: {institute.name}")
        return None
        
    return razorpay.Client(auth=(key_id, key_secret))

def verify_razorpay_signature(raw_body, signature, *, institute=None, secret=None):
    """
    Standard Razorpay webhook signature validation.
    `raw_body` must be bytes (request.body).
    """
    if not secret:
        secret = get_razorpay_webhook_secret(institute)

    if not secret:
        logger.warning("RAZORPAY_WEBHOOK_SECRET not configured.")
        return False

    try:
        expected_signature = hmac.new(
            secret.encode("utf-8"),
            raw_body or b"",
            hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(expected_signature, signature or "")
    except Exception as e:
        logger.error(f"Signature verification failed: {str(e)}")
        return False

def is_payment_processed(payment_id):
    """
    Idempotency check: verify if this payment ID has already been handled.
    """
    return OnlinePayment.objects.filter(razorpay_payment_id=payment_id, status='SUCCESS').exists()
