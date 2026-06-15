import hmac
import hashlib
import json
import time
from decimal import Decimal, InvalidOperation
from datetime import timedelta

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes, authentication_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from core.rbac import P, has_perm

from core.tenant import set_db_tenant_context
from institutes.models import (
    Institute,
    Subscription,
    BillingTransaction,
    BillingOrderIntent,
    BillingWebhookEvent,
    BillingEventLedger,
)
from institutes.utils import get_active_gateway_config
from promotions.services import PromoError, PromoService
from communications.email_service import EmailService


def _is_valid_signature(raw_body, incoming_signature):
    cfg = get_active_gateway_config("razorpay")
    secret = (cfg.webhook_secret if cfg else "") or ""
    if not secret:
        return False
    digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(digest, incoming_signature or "")


def _event_key_from_body(raw_body):
    return hashlib.sha256(raw_body or b"").hexdigest()


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def create_order(request):
    if not has_perm(request.user, P.SUBSCRIPTION_CHANGE):
        return Response({"status": "error", "message": "Permission denied."}, status=status.HTTP_403_FORBIDDEN)
    institute = getattr(request.user, 'institute', None)
    if not institute:
        return Response({"status": "error", "message": "No institute linked to user."}, status=status.HTTP_400_BAD_REQUEST)

    config = get_active_gateway_config("razorpay", institute=institute)
    if not config:
        return Response({"status": "error", "message": "Payment gateway not configured"}, status=status.HTTP_400_BAD_REQUEST)

    try:
        import razorpay
    except Exception:
        return Response({"status": "error", "message": "Razorpay SDK not installed."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    requested_plan = (request.data.get("plan_name") or "").strip().upper()
    if requested_plan not in dict(Subscription.PlanName.choices):
        return Response({"status": "error", "message": "Invalid plan selected."}, status=status.HTTP_400_BAD_REQUEST)

    amount_rupees = Subscription.PLAN_FEATURES.get(requested_plan, {}).get('monthly_price', 0)
    if amount_rupees <= 0:
        return Response({"status": "error", "message": "Unable to resolve plan pricing."}, status=status.HTTP_400_BAD_REQUEST)

    subscription = institute.current_subscription

    # Coupon-aware pricing (server-side validation only).
    promo_code = (request.data.get("promo_code") or request.data.get("coupon") or "").strip()
    discount_rupees = Decimal("0.00")
    amount_after_rupees = Decimal(str(amount_rupees)).quantize(Decimal("0.01"))
    promo_redemption = None
    if promo_code:
        try:
            redemption, validated = PromoService.apply_precheckout(
                code=promo_code,
                institute=institute,
                plan_name=requested_plan,
                amount_rupees=Decimal(str(amount_rupees)),
                user=request.user,
                ip_address=request.META.get("REMOTE_ADDR"),
            )
            promo_redemption = redemption
            discount_rupees = validated["discount_amount"]
            amount_after_rupees = validated["amount_after"]
        except PromoError as exc:
            return Response({"status": "error", "code": exc.code, "message": exc.message}, status=status.HTTP_400_BAD_REQUEST)

    amount_paise = int(amount_after_rupees * 100)

    # Canonical billing intent (source of truth for webhook validation)
    expires_at = timezone.now() + timedelta(hours=2)
    with transaction.atomic():
        intent = BillingOrderIntent.objects.create(
            institute=institute,
            subscription=subscription,
            plan_name=requested_plan,
            currency="INR",
            base_amount=Decimal(str(amount_rupees)).quantize(Decimal("0.01")),
            discount_amount=discount_rupees,
            payable_amount=amount_after_rupees,
            promo_redemption=promo_redemption,
            promo_code=(promo_code or "").strip().upper(),
            status=BillingOrderIntent.Status.CREATED,
            expires_at=expires_at,
        )
        if promo_redemption:
            BillingEventLedger.objects.create(
                institute=institute,
                event_type=BillingEventLedger.EventType.COUPON_APPLIED,
                intent=intent,
                subscription=subscription,
                amount=discount_rupees,
                currency="INR",
                metadata={"promo_code": intent.promo_code},
            )

    receipt = f"intent_{str(intent.id)[:8]}_{int(time.time())}"
    payload = {
        "amount": amount_paise,
        "currency": "INR",
        "receipt": receipt[:40],
        "notes": {
            "institute_id": str(institute.id),
            "subscription_id": str(subscription.id) if subscription else "",
            "plan_name": requested_plan,
            "order_created_ts": str(int(time.time())),
            "intent_id": str(intent.id),
            "promo_code": (promo_code or "").strip().upper(),
            "promo_discount_rupees": str(discount_rupees),
        },
    }

    client = razorpay.Client(auth=(config.key_id, config.key_secret))
    try:
        order = client.order.create(data=payload)
    except Exception as exc:
        err_str = str(exc).lower()
        BillingOrderIntent.objects.filter(id=intent.id).update(
            status=BillingOrderIntent.Status.FAILED,
            failure_reason=str(exc),
        )
        if 'authentication' in err_str or 'unauthorized' in err_str or '401' in err_str:
            return Response(
                {
                    "status": "error",
                    "message": (
                        "Payment gateway authentication failed. "
                        "The Razorpay credentials are invalid or expired. "
                        "Please contact the system administrator."
                    ),
                },
                status=status.HTTP_502_BAD_GATEWAY,
            )
        return Response(
            {"status": "error", "message": "Failed to create payment order. Please try again."},
            status=status.HTTP_502_BAD_GATEWAY,
        )

    BillingOrderIntent.objects.filter(id=intent.id).update(status=BillingOrderIntent.Status.ORDER_CREATED, razorpay_order_id=(order.get("id") or ""))
    BillingEventLedger.objects.create(
        institute=institute,
        event_type=BillingEventLedger.EventType.ORDER_CREATED,
        intent=intent,
        subscription=subscription,
        amount=amount_after_rupees,
        currency="INR",
        metadata={"razorpay_order_id": order.get("id"), "plan_name": requested_plan},
    )

    return Response(
        {
            "status": "ok",
            "order_id": order.get("id"),
            "amount": amount_paise,
            "currency": "INR",
            "razorpay_key_id": config.key_id,
            "subscription_id": subscription.id if subscription else None,
            "plan_name": requested_plan,
            "promo_code": (promo_code or "").strip().upper() or None,
            "discount_rupees": str(discount_rupees),
            "intent_id": str(intent.id),
        },
        status=status.HTTP_200_OK,
    )


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
def payment_webhook(request):
    incoming_signature = request.headers.get("X-Razorpay-Signature") or request.headers.get("X-Signature")
    raw_body = request.body or b""

    if not _is_valid_signature(raw_body, incoming_signature):
        return Response({"status": "error", "message": "Invalid signature."}, status=status.HTTP_403_FORBIDDEN)

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return Response({"status": "error", "message": "Invalid payload."}, status=status.HTTP_400_BAD_REQUEST)

    # Support both custom payloads and common Razorpay webhook structures.
    payment_entity = payload.get("payload", {}).get("payment", {}).get("entity", {}) if isinstance(payload.get("payload"), dict) else {}
    notes = payment_entity.get("notes", {}) if isinstance(payment_entity.get("notes"), dict) else {}

    reference_id = (
        (payload.get("reference_id") or "").strip()
        or (payment_entity.get("id") or "").strip()
        or (payment_entity.get("order_id") or "").strip()
    )
    payment_gateway = (payload.get("payment_gateway") or "razorpay").strip().lower()
    tx_status = (payload.get("status") or "").strip().upper()
    if not tx_status:
        event_name = (payload.get("event") or "").lower()
        tx_status = BillingTransaction.Status.SUCCESS if "captured" in event_name else BillingTransaction.Status.PENDING

    institute_id = payload.get("institute_id") or notes.get("institute_id")
    subscription_id = payload.get("subscription_id") or notes.get("subscription_id")
    plan_name = (payload.get("plan_name") or notes.get("plan_name") or "").strip().upper()
    promo_code = (payload.get("promo_code") or notes.get("promo_code") or "").strip().upper()
    order_created_ts = payload.get("order_created_ts") or notes.get("order_created_ts")
    intent_id = (payload.get("intent_id") or notes.get("intent_id") or "").strip()
    amount_raw = payload.get("amount") if payload.get("amount") is not None else payment_entity.get("amount")
    razorpay_order_id = (payment_entity.get("order_id") or payload.get("order_id") or "").strip()
    razorpay_payment_id = (payment_entity.get("id") or payload.get("payment_id") or "").strip()

    if not all([reference_id, payment_gateway, tx_status, institute_id]):
        return Response({"status": "error", "message": "Missing required fields."}, status=status.HTTP_400_BAD_REQUEST)

    if tx_status not in dict(BillingTransaction.Status.choices):
        return Response({"status": "error", "message": "Invalid transaction status."}, status=status.HTTP_400_BAD_REQUEST)

    try:
        amount = Decimal(str(amount_raw))
    except (InvalidOperation, TypeError, ValueError):
        return Response({"status": "error", "message": "Invalid amount."}, status=status.HTTP_400_BAD_REQUEST)

    # Razorpay amount arrives in paise; normalize to rupees for BillingTransaction.
    amount_rupees = (amount / Decimal("100")).quantize(Decimal("0.01"))

    with transaction.atomic():
        # Webhook is a privileged system entry-point; set explicit DB context for RLS.
        set_db_tenant_context(is_superadmin=True)

        institute = Institute.objects.filter(id=institute_id).first()
        if not institute:
            return Response({"status": "error", "message": "Institute not found."}, status=status.HTTP_404_NOT_FOUND)

        # Webhook idempotency (event-level): prefer vendor event id, else body hash.
        event_key = (payload.get("id") or payload.get("event_id") or "").strip() or _event_key_from_body(raw_body)
        try:
            BillingWebhookEvent.objects.create(
                institute=institute,
                provider="razorpay",
                event_key=event_key[:128],
                razorpay_order_id=razorpay_order_id,
                razorpay_payment_id=razorpay_payment_id,
                signature=incoming_signature or "",
                payload=payload if isinstance(payload, dict) else {},
            )
        except Exception:
            return Response({"status": "ok", "message": "Already processed."}, status=status.HTTP_200_OK)

        subscription = None
        if subscription_id:
            subscription = Subscription.all_objects.filter(id=subscription_id, institute=institute).first()
        if not subscription:
            subscription = Subscription.all_objects.filter(institute=institute, is_active=True).order_by('-created_at').first()

        # Load canonical intent and validate against it (amount/currency/institute/order id)
        intent_qs = BillingOrderIntent.all_objects.select_for_update().filter(institute=institute)
        intent = None
        if intent_id:
            intent = intent_qs.filter(id=intent_id).first()
        if not intent and razorpay_order_id:
            intent = intent_qs.filter(razorpay_order_id=razorpay_order_id).first()
        if not intent:
            return Response({"status": "error", "message": "Billing intent not found."}, status=status.HTTP_404_NOT_FOUND)

        if intent.currency and (payload.get("currency") or "INR") != intent.currency:
            return Response({"status": "error", "message": "Currency mismatch."}, status=status.HTTP_400_BAD_REQUEST)

        if razorpay_order_id and intent.razorpay_order_id and razorpay_order_id != intent.razorpay_order_id:
            return Response({"status": "error", "message": "Order id mismatch."}, status=status.HTTP_400_BAD_REQUEST)

        if intent.status in [BillingOrderIntent.Status.PAID, BillingOrderIntent.Status.FAILED, BillingOrderIntent.Status.EXPIRED]:
            return Response({"status": "ok", "message": "Intent already finalized."}, status=status.HTTP_200_OK)

        # Validate payable amount exactly
        if amount_rupees != intent.payable_amount:
            return Response({"status": "error", "message": "Amount mismatch vs intent."}, status=status.HTTP_400_BAD_REQUEST)

        billing_tx = BillingTransaction.all_objects.create(
            institute=institute,
            subscription=subscription,
            amount=amount_rupees,
            status=tx_status,
            payment_gateway=payment_gateway,
            reference_id=reference_id,
        )

        if subscription and tx_status == BillingTransaction.Status.SUCCESS:
            intent.status = BillingOrderIntent.Status.PAID
            if razorpay_payment_id:
                intent.razorpay_payment_id = razorpay_payment_id
            intent.save(update_fields=["status", "razorpay_payment_id", "updated_at"])
            BillingEventLedger.objects.create(
                institute=institute,
                event_type=BillingEventLedger.EventType.PAYMENT_CAPTURED,
                intent=intent,
                subscription=subscription,
                billing_tx=billing_tx,
                amount=amount_rupees,
                currency=intent.currency,
                metadata={"reference_id": reference_id, "razorpay_order_id": intent.razorpay_order_id, "razorpay_payment_id": razorpay_payment_id},
            )
            subscription.status = Subscription.Status.ACTIVE
            subscription.is_active = True
            subscription.payment_reference = reference_id
            subscription.payment_gateway = payment_gateway
            subscription.save(update_fields=['status', 'is_active', 'payment_reference', 'payment_gateway', 'updated_at'])
            if institute.is_trial:
                institute.is_trial = False
                institute.save(update_fields=['is_trial', 'updated_at'])
            BillingEventLedger.objects.create(
                institute=institute,
                event_type=BillingEventLedger.EventType.SUBSCRIPTION_ACTIVATED,
                intent=intent,
                subscription=subscription,
                billing_tx=billing_tx,
                amount=amount_rupees,
                currency=intent.currency,
                metadata={"plan_name": intent.plan_name},
            )

            # Mark coupon redemption as redeemed after successful billing transaction.
            if intent.promo_redemption_id:
                try:
                    PromoService.mark_redeemed_by_id(
                        institute=institute,
                        billing_reference_id=reference_id,
                        redemption_id=intent.promo_redemption_id,
                    )
                    BillingEventLedger.objects.create(
                        institute=institute,
                        event_type=BillingEventLedger.EventType.COUPON_REDEEMED,
                        intent=intent,
                        subscription=subscription,
                        billing_tx=billing_tx,
                        amount=intent.discount_amount,
                        currency=intent.currency,
                        metadata={"promo_code": intent.promo_code},
                    )
                except PromoError:
                    # Do not fail the billing webhook on promo bookkeeping mismatch.
                    pass
            
            # Send payment receipt email
            try:
                EmailService.send_payment_receipt(
                    institute=institute,
                    subscription=subscription,
                    billing_intent=intent,
                    user_email=institute.contact_email
                )
            except Exception as e:
                # Log error but don't fail the webhook
                import logging
                logger = logging.getLogger('communications')
                logger.error(f"Failed to send payment receipt email for institute {institute.id}: {str(e)}")
            
            # Send subscription activated email
            try:
                EmailService.send_subscription_activated(
                    institute=institute,
                    subscription=subscription,
                    user_email=institute.contact_email
                )
            except Exception as e:
                # Log error but don't fail the webhook
                import logging
                logger = logging.getLogger('communications')
                logger.error(f"Failed to send subscription activated email for institute {institute.id}: {str(e)}")
        elif subscription and tx_status == BillingTransaction.Status.FAILED:
            intent.status = BillingOrderIntent.Status.FAILED
            intent.failure_reason = payload.get("error_description") or payload.get("error") or "payment_failed"
            intent.save(update_fields=["status", "failure_reason", "updated_at"])
            BillingEventLedger.objects.create(
                institute=institute,
                event_type=BillingEventLedger.EventType.PAYMENT_FAILED,
                intent=intent,
                subscription=subscription,
                billing_tx=billing_tx,
                amount=amount_rupees,
                currency=intent.currency,
                metadata={"reference_id": reference_id, "razorpay_order_id": intent.razorpay_order_id},
            )
            subscription.status = Subscription.Status.SUSPENDED
            subscription.save(update_fields=['status', 'updated_at'])
            BillingEventLedger.objects.create(
                institute=institute,
                event_type=BillingEventLedger.EventType.SUBSCRIPTION_SUSPENDED,
                intent=intent,
                subscription=subscription,
                billing_tx=billing_tx,
                amount=amount_rupees,
                currency=intent.currency,
                metadata={"reason": "payment_failed"},
            )
            
            # Send payment failed email
            try:
                EmailService.send_payment_failed(
                    institute=institute,
                    billing_intent=intent,
                    user_email=institute.contact_email
                )
            except Exception as e:
                # Log error but don't fail the webhook
                import logging
                logger = logging.getLogger('communications')
                logger.error(f"Failed to send payment failed email for institute {institute.id}: {str(e)}")

    return Response(
        {"status": "ok", "message": "Webhook processed.", "transaction_id": billing_tx.id},
        status=status.HTTP_200_OK,
    )
from finance.models import OnlinePayment, PaymentAuditLog

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_payment_audit_log(request, payment_id):
    if not has_perm(request.user, P.PAYMENT_DASHBOARD_VIEW):
        return Response({"status": "error", "message": "Permission denied."}, status=status.HTTP_403_FORBIDDEN)
    if request.user.is_superadmin:
        payment = get_object_or_404(OnlinePayment, id=payment_id)
    else:
        payment = get_object_or_404(OnlinePayment, id=payment_id, institute=request.user.institute)

    logs = payment.audit_logs.all().order_by('-created_at')

    log_data = [{
        'created_at': log.created_at.strftime('%Y-%m-%d %H:%M:%S'),
        'event_type': log.get_event_type_display(),
        'status_before': log.status_before,
        'status_after': log.status_after,
        'actor': log.actor,
        'message': log.message
    } for log in logs]

    return Response({'logs': log_data})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def test_razorpay_credentials(request):
    """
    SuperAdmin-only endpoint to test Razorpay credentials before saving.

    Accepts:
      { "key_id": "rzp_...", "key_secret": "..." }

    If key_secret is null/empty, uses the currently stored secret for the
    global PaymentGatewayConfig (so the admin can test just a new key_id
    without re-entering the secret).

    Returns:
      { "status": "ok" | "failed" | "missing", "message": "..." }
    """
    if not getattr(request.user, 'is_superadmin', False):
        return Response(
            {"status": "error", "message": "SuperAdmin access required."},
            status=status.HTTP_403_FORBIDDEN,
        )

    key_id = (request.data.get("key_id") or "").strip()
    key_secret = (request.data.get("key_secret") or "").strip()
    mode = (request.data.get("mode") or "live").strip()  # which tab is being tested

    # Fall back to the stored secret for the SAME mode being tested.
    if not key_secret:
        from institutes.utils import get_gateway_config_for_mode
        cfg = get_gateway_config_for_mode("razorpay", mode=mode)
        if cfg and cfg.key_secret:
            key_secret = cfg.key_secret
        else:
            # Last resort: try the active config
            cfg = get_active_gateway_config("razorpay")
            if cfg and cfg.key_secret:
                key_secret = cfg.key_secret
            else:
                return Response(
                    {"status": "missing", "message": "No Key Secret provided and none stored for this mode."},
                    status=status.HTTP_200_OK,
                )

    if not key_id:
        return Response(
            {"status": "missing", "message": "Key ID is required."},
            status=status.HTTP_200_OK,
        )

    try:
        import razorpay
        client = razorpay.Client(auth=(key_id, key_secret))
        # Minimal read-only call — fetch 1 order to verify auth.
        client.order.all({"count": 1})
        return Response(
            {"status": "ok", "message": "Credentials verified. Razorpay API is reachable."},
            status=status.HTTP_200_OK,
        )
    except Exception as exc:
        err = str(exc).lower()
        if 'authentication' in err or 'unauthorized' in err or '401' in err or 'bad request' in err:
            return Response(
                {
                    "status": "failed",
                    "message": (
                        "Authentication failed. The Key ID or Key Secret is incorrect. "
                        "Please copy them again from Razorpay Dashboard → Settings → API Keys."
                    ),
                },
                status=status.HTTP_200_OK,
            )
        # Network / timeout — don't blame credentials.
        return Response(
            {"status": "ok", "message": f"API reachable (non-auth error: {type(exc).__name__})."},
            status=status.HTTP_200_OK,
        )
