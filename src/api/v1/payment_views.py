import hmac
import hashlib
import json
import time
from decimal import Decimal, InvalidOperation
from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes, authentication_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from core.tenant import set_db_tenant_context
from institutes.models import Institute, Subscription, BillingTransaction
from institutes.utils import get_active_gateway_config


def _is_valid_signature(raw_body, incoming_signature):
    cfg = get_active_gateway_config("razorpay")
    secret = (cfg.webhook_secret if cfg else "") or ""
    if not secret:
        return False
    digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(digest, incoming_signature or "")


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def create_order(request):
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
    amount_paise = int(Decimal(amount_rupees) * 100)
    receipt = f"sub_{str(institute.id)[:8]}_{int(time.time())}"
    payload = {
        "amount": amount_paise,
        "currency": "INR",
        "receipt": receipt[:40],
        "notes": {
            "institute_id": str(institute.id),
            "subscription_id": str(subscription.id) if subscription else "",
            "plan_name": requested_plan,
            "order_created_ts": str(int(time.time())),
        },
    }

    client = razorpay.Client(auth=(config.key_id, config.key_secret))
    try:
        order = client.order.create(data=payload)
    except Exception as exc:
        return Response({"status": "error", "message": f"Failed to create order: {str(exc)}"}, status=status.HTTP_502_BAD_GATEWAY)

    return Response(
        {
            "status": "ok",
            "order_id": order.get("id"),
            "amount": amount_paise,
            "currency": "INR",
            "razorpay_key_id": config.key_id,
            "subscription_id": subscription.id if subscription else None,
            "plan_name": requested_plan,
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
    order_created_ts = payload.get("order_created_ts") or notes.get("order_created_ts")
    amount_raw = payload.get("amount") if payload.get("amount") is not None else payment_entity.get("amount")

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

    # Replay protection: reject events older than 10 minutes based on order timestamp in notes.
    if order_created_ts:
        try:
            order_time = timezone.datetime.fromtimestamp(int(order_created_ts), tz=timezone.utc)
            if timezone.now() - order_time > timedelta(minutes=10):
                return Response({"status": "error", "message": "Replay detected: transaction timestamp too old."}, status=status.HTTP_400_BAD_REQUEST)
        except (TypeError, ValueError, OSError):
            return Response({"status": "error", "message": "Invalid order timestamp."}, status=status.HTTP_400_BAD_REQUEST)

    with transaction.atomic():
        # Webhook is a privileged system entry-point; set explicit DB context for RLS.
        set_db_tenant_context(is_superadmin=True)

        existing = BillingTransaction.all_objects.filter(reference_id=reference_id).first()
        if existing:
            return Response({"status": "ok", "message": "Already processed."}, status=status.HTTP_200_OK)

        institute = Institute.objects.filter(id=institute_id).first()
        if not institute:
            return Response({"status": "error", "message": "Institute not found."}, status=status.HTTP_404_NOT_FOUND)

        subscription = None
        if subscription_id:
            subscription = Subscription.all_objects.filter(id=subscription_id, institute=institute).first()
        if not subscription:
            subscription = Subscription.all_objects.filter(institute=institute, is_active=True).order_by('-created_at').first()

        # Strong order validation against notes/payload.
        if subscription_id and (not subscription or str(subscription.id) != str(subscription_id)):
            return Response({"status": "error", "message": "Mismatch detected: subscription mismatch."}, status=status.HTTP_400_BAD_REQUEST)
        if plan_name and plan_name not in dict(Subscription.PlanName.choices):
            return Response({"status": "error", "message": "Mismatch detected: invalid plan in payload."}, status=status.HTTP_400_BAD_REQUEST)
        expected_plan = plan_name or (subscription.plan_name if subscription else None)
        if not expected_plan:
            return Response({"status": "error", "message": "Mismatch detected: unable to resolve expected plan."}, status=status.HTTP_400_BAD_REQUEST)
        expected_amount_rupees = Decimal(str(Subscription.PLAN_FEATURES.get(expected_plan, {}).get('monthly_price', 0))).quantize(Decimal("0.01"))
        if expected_amount_rupees <= 0:
            return Response({"status": "error", "message": "Mismatch detected: expected plan price missing."}, status=status.HTTP_400_BAD_REQUEST)
        if amount_rupees != expected_amount_rupees:
            return Response({"status": "error", "message": "Mismatch detected: amount does not match plan price."}, status=status.HTTP_400_BAD_REQUEST)

        billing_tx = BillingTransaction.all_objects.create(
            institute=institute,
            subscription=subscription,
            amount=amount_rupees,
            status=tx_status,
            payment_gateway=payment_gateway,
            reference_id=reference_id,
        )

        if subscription and tx_status == BillingTransaction.Status.SUCCESS:
            subscription.status = Subscription.Status.ACTIVE
            subscription.is_active = True
            subscription.payment_reference = reference_id
            subscription.payment_gateway = payment_gateway
            subscription.save(update_fields=['status', 'is_active', 'payment_reference', 'payment_gateway', 'updated_at'])
            if institute.is_trial:
                institute.is_trial = False
                institute.save(update_fields=['is_trial', 'updated_at'])
        elif subscription and tx_status == BillingTransaction.Status.FAILED:
            subscription.status = Subscription.Status.SUSPENDED
            subscription.save(update_fields=['status', 'updated_at'])

    return Response(
        {"status": "ok", "message": "Webhook processed.", "transaction_id": billing_tx.id},
        status=status.HTTP_200_OK,
    )
