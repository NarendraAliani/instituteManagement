import json
import logging
import hashlib
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from .utils import get_razorpay_client, verify_razorpay_signature
from .services.payments import PaymentService
from .models import OnlinePayment, FailedWebhookLog, ProcessedWebhookEvent, PaymentAuditLog
from institutes.models import Institute

logger = logging.getLogger(__name__)

def _extract_event_key(payload_dict, raw_body):
    """
    Razorpay webhooks include an event id in some payloads; if missing, fall back to a body hash.
    """
    if isinstance(payload_dict, dict):
        candidate = payload_dict.get("id") or payload_dict.get("event_id")
        if candidate:
            return str(candidate)[:128]
    # Fallback: stable hash of the raw body (prevents duplicates even without an event id).
    return hashlib.sha256(raw_body or b"").hexdigest()

@csrf_exempt
@require_POST
def razorpay_webhook(request):
    """
    Primary webhook handler for Razorpay events.
    Supports multi-tenant signature verification.
    """
    raw_body = request.body or b""
    # Razorpay sends institute info in the payload (we can use order_id to find the institute)
    # or use a global webhook secret if configured at the platform level.
    
    try:
        data = json.loads(raw_body)
        event = data.get('event')
        
        # 1. Identify the payment record from the order_id
        order_id = None
        if 'order' in data.get('payload', {}):
            order_id = data['payload']['order']['entity']['id']
        elif 'payment' in data.get('payload', {}):
            order_id = data['payload']['payment']['entity']['order_id']
            
        if not order_id:
            return HttpResponse("No order ID found", status=400)

        # 2. Find the institute associated with this order
        payment = OnlinePayment.objects.filter(razorpay_order_id=order_id).first()
        if not payment:
            # Check if this is a platform subscription payment
            # (Future: handle subscription webhooks)
            return HttpResponse("Order not found", status=404)

        institute = payment.institute
        client = get_razorpay_client(institute)
        if not client:
            return HttpResponse("Payment gateway not configured", status=400)
        
        # 3. Verify Signature (fail-closed)
        razorpay_signature = request.headers.get('X-Razorpay-Signature')
        if not razorpay_signature:
            return HttpResponse("Missing signature", status=400)

        if not verify_razorpay_signature(raw_body, razorpay_signature, institute=institute):
            PaymentService.record_audit(
                payment=payment,
                event_type=PaymentAuditLog.EventType.VERIFICATION_FAILED,
                status_before=payment.status,
                status_after=payment.status,
                payload=data,
                message="Webhook signature verification failed.",
                actor="webhook",
                ip_address=request.META.get('REMOTE_ADDR'),
            )
            FailedWebhookLog.objects.create(
                institute=institute,
                webhook_id=_extract_event_key(data, raw_body),
                event_name=event or "unknown",
                payload=data if isinstance(data, dict) else {},
                error_message="Invalid webhook signature",
            )
            return HttpResponse("Invalid signature", status=403)

        # 4. Idempotency / replay protection
        event_key = _extract_event_key(data, raw_body)
        created = False
        try:
            ProcessedWebhookEvent.objects.create(
                institute=institute,
                provider="razorpay",
                event_key=event_key,
                signature=razorpay_signature,
            )
            created = True
        except Exception:
            # Unique constraint hit (or other) -> treat as already processed.
            created = False

        PaymentService.record_audit(
            payment=payment,
            event_type=PaymentAuditLog.EventType.WEBHOOK_RECEIVED,
            status_before=payment.status,
            status_after=payment.status,
            payload=data,
            message=f"Webhook received event={event or 'unknown'} key={event_key} new={created}",
            actor="webhook",
            ip_address=request.META.get('REMOTE_ADDR'),
        )

        if not created:
            return HttpResponse("OK")
        
        # 5. Handle Events
        if event == 'order.paid':
            payment_entity = data['payload']['payment']['entity']
            PaymentService.process_payment_success(
                order_id=order_id,
                payment_id=payment_entity['id'],
                signature=razorpay_signature,
                payload=data,
                actor='webhook',
                ip_address=request.META.get('REMOTE_ADDR')
            )
        elif event == 'payment.failed':
            payment_entity = data['payload']['payment']['entity']
            PaymentService.process_payment_failure(
                order_id=order_id,
                error_code=payment_entity.get('error_code', 'UNKNOWN'),
                error_description=payment_entity.get('error_description', 'Payment failed'),
                payload=data,
                actor='webhook',
                ip_address=request.META.get('REMOTE_ADDR')
            )
        
        return HttpResponse("OK")

    except Exception as e:
        logger.error(f"Webhook processing failed: {str(e)}")
        # Log to Dead-Letter Queue when we can resolve a tenant context.
        if 'payment' in locals() and payment:
            FailedWebhookLog.objects.create(
                institute=payment.institute,
                payload=json.loads(raw_body) if raw_body else {},
                error_message=str(e),
                event_name=data.get('event') if 'data' in locals() else 'unknown'
            )
        return HttpResponse("Internal Server Error", status=500)
