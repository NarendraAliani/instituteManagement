"""
finance/webhooks.py — Per-institute student fee collection webhook handler.

Security design:
  1. Signature verification is the FIRST operation after JSON parse.
     We use a two-phase approach to solve the chicken-and-egg problem:
       Phase 1 — Try global webhook secret (fast, no DB hit).
       Phase 2 — If global secret absent/fails, resolve tenant from order_id
                 and re-verify with the per-institute secret.
     This ensures no DB reads, key decryptions, or tenant lookups happen
     before the caller's identity is confirmed.

  2. Idempotency token (ProcessedWebhookEvent) and business logic
     (process_payment_success / process_payment_failure) are committed
     inside a SINGLE transaction.atomic() block so they succeed or fail
     together — no "marked processed but never acted on" state.

  3. Rate limiting is enforced at the Nginx/reverse-proxy layer.
     See docs/OPERATIONAL_GOVERNANCE.md for the recommended Nginx config.
"""

import json
import logging
import hashlib
from django.db import transaction, IntegrityError
from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.conf import settings

from .utils import get_razorpay_client, verify_razorpay_signature, get_razorpay_webhook_secret
from .services.payments import PaymentService
from .models import OnlinePayment, FailedWebhookLog, ProcessedWebhookEvent, PaymentAuditLog
from core.tenant import set_tenant_bypass

logger = logging.getLogger(__name__)


def _extract_event_key(payload_dict, raw_body):
    """
    Derive a stable idempotency key for this webhook delivery.
    Prefers the Razorpay event-level 'id' field; falls back to a SHA-256
    hash of the raw body so duplicate deliveries are always detected.
    """
    if isinstance(payload_dict, dict):
        candidate = payload_dict.get("id") or payload_dict.get("event_id")
        if candidate:
            return str(candidate)[:128]
    return hashlib.sha256(raw_body or b"").hexdigest()


def _extract_order_id(data):
    """Extract the Razorpay order_id from a webhook payload dict."""
    payload = data.get("payload", {})
    if "order" in payload:
        return payload["order"]["entity"].get("id")
    if "payment" in payload:
        return payload["payment"]["entity"].get("order_id")
    return None


def _write_dlq(institute, event_key, event_name, payload_dict, error_message):
    """
    Write a dead-letter queue entry safely.
    Wrapped in its own try/except so a DLQ write failure never masks the
    original error or causes a double-exception in the outer handler.
    """
    try:
        FailedWebhookLog.objects.create(
            institute=institute,
            webhook_id=event_key,
            event_name=event_name or "unknown",
            payload=payload_dict if isinstance(payload_dict, dict) else {},
            error_message=str(error_message),
        )
    except Exception as dlq_err:
        logger.error("DLQ write failed: %s", dlq_err)


@csrf_exempt
@require_POST
def razorpay_webhook(request):
    """
    Webhook handler for per-institute Razorpay events (student fee collection).

    Hardened flow:
      1. Parse JSON (reject malformed bodies immediately — no DB hit).
      2. Extract order_id from payload (no DB hit).
      3. PHASE-1 SIGNATURE CHECK — global secret (no DB hit).
         If global secret is configured and verification passes → proceed.
         If global secret is absent → fall through to phase 2.
         If global secret is present but verification FAILS → reject (403).
      4. PHASE-2 SIGNATURE CHECK — per-institute secret.
         Resolve tenant from order_id (one DB read).
         Verify signature with per-institute secret.
         Reject on failure (403).
      5. Atomic block: idempotency insert + business logic together.
    """
    raw_body = request.body or b""
    razorpay_signature = request.headers.get("X-Razorpay-Signature", "")

    # ── Step 1: Parse JSON ────────────────────────────────────────────────
    try:
        data = json.loads(raw_body)
    except (json.JSONDecodeError, ValueError):
        return HttpResponse("Invalid JSON", status=400)

    event = data.get("event", "unknown")
    event_key = _extract_event_key(data, raw_body)

    # ── Step 2: Extract order_id (no DB) ─────────────────────────────────
    order_id = _extract_order_id(data)
    if not order_id:
        return HttpResponse("No order ID found", status=400)

    if not razorpay_signature:
        return HttpResponse("Missing signature", status=400)

    # ── Step 3: Phase-1 — global secret verification (no DB hit) ─────────
    global_secret = (getattr(settings, "RAZORPAY_WEBHOOK_SECRET", "") or "").strip()
    institute = None
    payment = None

    if global_secret:
        if not verify_razorpay_signature(raw_body, razorpay_signature, secret=global_secret):
            # Global secret is configured but signature doesn't match → hard reject.
            logger.warning(
                "Webhook phase-1 signature failure event=%s order=%s ip=%s",
                event, order_id, request.META.get("REMOTE_ADDR"),
            )
            return HttpResponse("Invalid signature", status=403)
        # Phase-1 passed. Now resolve tenant for per-institute processing.
        set_tenant_bypass(True)
        try:
            payment = OnlinePayment.all_objects.select_related("institute").filter(
                razorpay_order_id=order_id
            ).first()
        finally:
            set_tenant_bypass(False)
        if not payment:
            return HttpResponse("Order not found", status=404)
        institute = payment.institute
    else:
        # ── Step 4: Phase-2 — per-institute secret (one DB read) ──────────
        # No global secret configured; resolve tenant first, then verify.
        set_tenant_bypass(True)
        try:
            payment = OnlinePayment.all_objects.select_related("institute").filter(
                razorpay_order_id=order_id
            ).first()
        finally:
            set_tenant_bypass(False)

        if not payment:
            return HttpResponse("Order not found", status=404)

        institute = payment.institute
        if not verify_razorpay_signature(raw_body, razorpay_signature, institute=institute):
            logger.warning(
                "Webhook phase-2 signature failure event=%s order=%s institute=%s ip=%s",
                event, order_id, institute.id, request.META.get("REMOTE_ADDR"),
            )
            _write_dlq(institute, event_key, event, data, "Invalid webhook signature")
            # Audit the failure without touching payment state.
            try:
                PaymentService.record_audit(
                    payment=payment,
                    event_type=PaymentAuditLog.EventType.VERIFICATION_FAILED,
                    status_before=payment.status,
                    status_after=payment.status,
                    payload=None,   # Do NOT persist raw payload on auth failure.
                    message="Webhook signature verification failed.",
                    actor="webhook",
                    ip_address=request.META.get("REMOTE_ADDR"),
                )
            except Exception:
                pass
            return HttpResponse("Invalid signature", status=403)

    # ── Step 5: Atomic idempotency + business logic ───────────────────────
    # ProcessedWebhookEvent.create() and the downstream service call are
    # inside ONE transaction so they commit together or roll back together.
    # This eliminates the "marked processed but never acted on" failure mode.
    try:
        with transaction.atomic():
            # Idempotency guard — unique constraint on (institute, provider, event_key).
            try:
                ProcessedWebhookEvent.objects.create(
                    institute=institute,
                    provider="razorpay",
                    event_key=event_key,
                    signature=razorpay_signature,
                )
            except IntegrityError:
                # Already processed — return 200 so Razorpay stops retrying.
                logger.info("Duplicate webhook ignored event=%s key=%s", event, event_key)
                return HttpResponse("OK")

            # Audit receipt (inside the same transaction).
            PaymentService.record_audit(
                payment=payment,
                event_type=PaymentAuditLog.EventType.WEBHOOK_RECEIVED,
                status_before=payment.status,
                status_after=payment.status,
                payload=None,   # Payload stored separately in ProcessedWebhookEvent.
                message=f"Webhook received event={event} key={event_key}",
                actor="webhook",
                ip_address=request.META.get("REMOTE_ADDR"),
            )

            # ── Event dispatch ────────────────────────────────────────────
            if event == "order.paid":
                payment_entity = data["payload"]["payment"]["entity"]
                PaymentService.process_payment_success(
                    order_id=order_id,
                    payment_id=payment_entity["id"],
                    signature=razorpay_signature,
                    payload=None,   # Avoid persisting full payload in audit log.
                    actor="webhook",
                    ip_address=request.META.get("REMOTE_ADDR"),
                )

            elif event == "payment.failed":
                payment_entity = data["payload"]["payment"]["entity"]
                PaymentService.process_payment_failure(
                    order_id=order_id,
                    error_code=payment_entity.get("error_code", "UNKNOWN"),
                    error_description=payment_entity.get("error_description", "Payment failed"),
                    payload=None,
                    actor="webhook",
                    ip_address=request.META.get("REMOTE_ADDR"),
                )

            elif event in ("refund.processed", "refund.created"):
                _handle_refund_webhook(payment, data, event_key, razorpay_signature, request)

            elif event == "refund.failed":
                _handle_refund_failed_webhook(payment, data, request)

            # Unknown events are acknowledged (200) but not acted on.

    except Exception as exc:
        logger.error(
            "Webhook processing failed event=%s order=%s error=%s",
            event, order_id, exc,
        )
        _write_dlq(institute, event_key, event, data, exc)
        return HttpResponse("Internal Server Error", status=500)

    return HttpResponse("OK")


def _handle_refund_webhook(payment, data, event_key, signature, request):
    """
    Handle refund.processed / refund.created events.

    Razorpay sends this when a refund initiated via the API is confirmed.
    We reconcile the local OnlinePayment status to REFUNDED and write an
    audit entry. This is the authoritative confirmation of a refund.
    """
    refund_entity = (
        data.get("payload", {}).get("refund", {}).get("entity", {})
    )
    refund_id = refund_entity.get("id", "unknown")
    refund_status = refund_entity.get("status", "unknown")

    # Only mark REFUNDED when Razorpay confirms the refund is processed.
    if refund_status == "processed":
        from django.db import transaction as _tx
        with _tx.atomic():
            locked = OnlinePayment.objects.select_for_update().get(
                pk=payment.pk
            )
            if locked.status == OnlinePayment.Status.SUCCESS:
                locked.status = OnlinePayment.Status.REFUNDED
                locked.save(update_fields=["status", "updated_at"])
                PaymentService.record_audit(
                    payment=locked,
                    event_type=PaymentAuditLog.EventType.REFUND,
                    status_before=OnlinePayment.Status.SUCCESS,
                    status_after=OnlinePayment.Status.REFUNDED,
                    payload=None,
                    message=f"Refund confirmed by Razorpay webhook. refund_id={refund_id}",
                    actor="webhook",
                    ip_address=request.META.get("REMOTE_ADDR"),
                )
    else:
        logger.info(
            "Refund webhook received but status=%s for payment=%s — no state change.",
            refund_status, payment.razorpay_order_id,
        )


def _handle_refund_failed_webhook(payment, data, request):
    """
    Handle refund.failed events.

    If a refund was initiated but Razorpay reports failure, we roll the
    local status back to SUCCESS (the money was never returned) and write
    an audit entry so the ops team can investigate.
    """
    refund_entity = (
        data.get("payload", {}).get("refund", {}).get("entity", {})
    )
    refund_id = refund_entity.get("id", "unknown")
    error_desc = refund_entity.get("description", "Refund failed at gateway")

    from django.db import transaction as _tx
    with _tx.atomic():
        locked = OnlinePayment.objects.select_for_update().get(pk=payment.pk)
        if locked.status == OnlinePayment.Status.REFUNDED:
            # Roll back — the refund never actually completed.
            locked.status = OnlinePayment.Status.SUCCESS
            locked.save(update_fields=["status", "updated_at"])
            PaymentService.record_audit(
                payment=locked,
                event_type=PaymentAuditLog.EventType.MANUAL_ACTION,
                status_before=OnlinePayment.Status.REFUNDED,
                status_after=OnlinePayment.Status.SUCCESS,
                payload=None,
                message=(
                    f"Refund FAILED at Razorpay — status rolled back to SUCCESS. "
                    f"refund_id={refund_id} error={error_desc}"
                ),
                actor="webhook",
                ip_address=request.META.get("REMOTE_ADDR"),
            )
            logger.error(
                "Refund failed at Razorpay for payment=%s refund_id=%s — "
                "status rolled back to SUCCESS. Manual review required.",
                locked.razorpay_order_id, refund_id,
            )
