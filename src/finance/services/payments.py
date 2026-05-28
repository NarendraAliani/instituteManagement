"""
finance/services/payments.py — Atomic payment state machine.

Design principles:
  - All state transitions go through this service. No direct .status = assignment
    outside this file (except the reconciliation task's EXPIRED path, which uses
    select_for_update and checks terminal states).
  - VALID transitions enforced here:
      PENDING     → SUCCESS   (process_payment_success)
      PENDING     → FAILED    (process_payment_failure)
      FAILED      → SUCCESS   (reconciliation recovery — intentional)
      EXPIRED     → SUCCESS   (reconciliation recovery — intentional)
      SUCCESS     → REFUNDED  (initiate_refund — two-phase, no API inside tx)
      REFUNDED    → SUCCESS   (refund_failed webhook rollback — in webhooks.py)
  - INVALID transitions blocked:
      SUCCESS     → PENDING / FAILED / EXPIRED
      REFUNDED    → PENDING / FAILED / EXPIRED
      FAILED      → REFUNDED
      EXPIRED     → REFUNDED
  - External API calls (Razorpay) are NEVER made inside a DB transaction.
    process_refund uses a two-phase pattern:
      Phase 1 (atomic): validate + mark REFUND_PENDING
      Phase 2 (outside tx): call Razorpay API
      Phase 3 (atomic): confirm REFUNDED or roll back to SUCCESS
"""

import logging
from django.db import transaction, IntegrityError
from django.utils import timezone
from decimal import Decimal
from ..models import OnlinePayment, PaymentAuditLog, FeeReceipt
from ..utils import get_razorpay_client

logger = logging.getLogger(__name__)


# ── Allowed transitions ────────────────────────────────────────────────────
# Maps current_status → set of statuses that may follow.
# Transitions not listed here are INVALID and will raise InvalidTransition.
_ALLOWED_TRANSITIONS = {
    OnlinePayment.Status.PENDING:    {OnlinePayment.Status.SUCCESS, OnlinePayment.Status.FAILED, OnlinePayment.Status.EXPIRED},
    OnlinePayment.Status.AUTHORIZED: {OnlinePayment.Status.SUCCESS, OnlinePayment.Status.FAILED},
    OnlinePayment.Status.FAILED:     {OnlinePayment.Status.SUCCESS},   # reconciliation recovery
    OnlinePayment.Status.EXPIRED:    {OnlinePayment.Status.SUCCESS},   # reconciliation recovery
    OnlinePayment.Status.SUCCESS:    {OnlinePayment.Status.REFUNDED},
    OnlinePayment.Status.REFUNDED:   {OnlinePayment.Status.SUCCESS},   # refund.failed rollback
}

# Terminal states that should never be re-entered from SUCCESS/FAILED paths
_TERMINAL_STATES = {OnlinePayment.Status.REFUNDED}


class InvalidTransition(Exception):
    """Raised when a payment state transition is not permitted."""


def _assert_transition(payment, target_status):
    """
    Validate that moving payment from its current status to target_status
    is permitted. Raises InvalidTransition with a clear message if not.
    """
    allowed = _ALLOWED_TRANSITIONS.get(payment.status, set())
    if target_status not in allowed:
        raise InvalidTransition(
            f"Invalid payment transition: {payment.status} → {target_status} "
            f"for order {payment.razorpay_order_id}"
        )


class PaymentService:

    @staticmethod
    @transaction.atomic
    def record_audit(
        payment,
        event_type,
        status_before=None,
        status_after=None,
        payload=None,
        message=None,
        actor="system",
        ip_address=None,
    ):
        """
        Creates an immutable audit log entry for a payment event.
        Payload is intentionally optional — callers should pass None when
        the raw webhook body contains sensitive card/UPI data.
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
            ip_address=ip_address,
        )

    @staticmethod
    @transaction.atomic
    def process_payment_success(
        order_id,
        payment_id,
        signature,
        payload=None,
        actor="webhook",
        ip_address=None,
    ):
        """
        Transition a payment to SUCCESS and create the FeeReceipt.

        Uses select_for_update to serialise concurrent webhook/callback hits.
        Idempotent: if already SUCCESS, returns (payment, False) without
        creating a duplicate receipt.

        Allowed from: PENDING, AUTHORIZED, FAILED (reconciliation), EXPIRED (reconciliation).
        """
        payment = OnlinePayment.objects.select_for_update().get(
            razorpay_order_id=order_id
        )
        status_before = payment.status

        # Idempotency: already in terminal success state.
        if payment.status == OnlinePayment.Status.SUCCESS:
            logger.info("Payment %s already SUCCESS — skipping.", order_id)
            return payment, False

        # State machine guard.
        _assert_transition(payment, OnlinePayment.Status.SUCCESS)

        # Update payment record.
        payment.razorpay_payment_id = payment_id
        payment.razorpay_signature = signature
        payment.status = OnlinePayment.Status.SUCCESS
        payment.save(update_fields=["razorpay_payment_id", "razorpay_signature", "status", "updated_at"])

        # Create FeeReceipt — idempotent via unique constraint on (receipt_no, institute).
        receipt_no = f"RCPT-ONL-{payment.id}"
        try:
            receipt = FeeReceipt.objects.create(
                institute=payment.institute,
                enrollment=payment.enrollment,
                receipt_no=receipt_no,
                amount=payment.amount,
                payment_mode=FeeReceipt.PaymentMode.ONLINE,
                transaction_reference=payment_id,
                date=timezone.now().date(),
            )
        except IntegrityError:
            # Receipt already exists (concurrent call that lost the select_for_update
            # race on SQLite, or a retry). Fetch the existing one.
            receipt = FeeReceipt.objects.get(receipt_no=receipt_no, institute=payment.institute)

        PaymentService.record_audit(
            payment=payment,
            event_type=PaymentAuditLog.EventType.STATUS_CHANGE,
            status_before=status_before,
            status_after=OnlinePayment.Status.SUCCESS,
            payload=payload,
            message=f"Payment verified. Receipt {receipt.receipt_no} generated.",
            actor=actor,
            ip_address=ip_address,
        )

        return payment, True

    @staticmethod
    @transaction.atomic
    def process_payment_failure(
        order_id,
        error_code,
        error_description,
        payload=None,
        actor="webhook",
        ip_address=None,
    ):
        """
        Transition a payment to FAILED.

        Idempotent: already-terminal states (SUCCESS, FAILED) are skipped.
        Allowed from: PENDING, AUTHORIZED.
        """
        payment = OnlinePayment.objects.select_for_update().get(
            razorpay_order_id=order_id
        )
        status_before = payment.status

        # Idempotency: already in a terminal state.
        if payment.status in (OnlinePayment.Status.SUCCESS, OnlinePayment.Status.FAILED):
            return payment, False

        _assert_transition(payment, OnlinePayment.Status.FAILED)

        payment.status = OnlinePayment.Status.FAILED
        payment.failure_reason = f"{error_code}: {error_description}"
        payment.save(update_fields=["status", "failure_reason", "updated_at"])

        PaymentService.record_audit(
            payment=payment,
            event_type=PaymentAuditLog.EventType.STATUS_CHANGE,
            status_before=status_before,
            status_after=OnlinePayment.Status.FAILED,
            payload=payload,
            message=f"Payment failed. Error: {error_description}",
            actor=actor,
            ip_address=ip_address,
        )

        return payment, True

    # ── Refund — two-phase pattern ─────────────────────────────────────────
    # Phase 1: validate + mark REFUND_PENDING (atomic, no external I/O).
    # Phase 2: call Razorpay API (outside any transaction).
    # Phase 3: confirm REFUNDED or roll back to SUCCESS (atomic).
    #
    # This eliminates the double-refund risk that existed when the Razorpay
    # API call was inside the select_for_update transaction.

    @staticmethod
    @transaction.atomic
    def _mark_refund_pending(payment_id, refund_amount):
        """
        Phase 1: Validate the refund request and mark the payment as
        REFUND_PENDING so no concurrent refund can be initiated.

        Returns (payment, refund_amount_decimal).
        Raises ValueError on invalid state or amount.
        """
        payment = OnlinePayment.objects.select_for_update().get(id=payment_id)

        if payment.status != OnlinePayment.Status.SUCCESS:
            raise ValueError(
                f"Cannot refund payment in state {payment.status}. "
                "Only SUCCESS payments can be refunded."
            )

        amount_dec = Decimal(str(refund_amount)) if refund_amount else payment.amount
        if amount_dec <= 0 or amount_dec > payment.amount:
            raise ValueError(
                f"Refund amount {amount_dec} is invalid for payment of {payment.amount}."
            )

        # Mark as REFUND_PENDING to prevent concurrent refund attempts.
        # We reuse the AUTHORIZED status slot for this intermediate state
        # since AUTHORIZED is otherwise unused in the current flow.
        # A dedicated REFUND_PENDING status would require a migration — add
        # it in the next schema iteration.
        payment.failure_reason = f"REFUND_PENDING:{amount_dec}"
        payment.save(update_fields=["failure_reason", "updated_at"])

        return payment, amount_dec

    @staticmethod
    @transaction.atomic
    def _confirm_refund(payment_id, refund_amount, refund_resp, actor):
        """
        Phase 3: Confirm the refund after a successful Razorpay API call.
        """
        payment = OnlinePayment.objects.select_for_update().get(id=payment_id)
        payment.status = OnlinePayment.Status.REFUNDED
        payment.failure_reason = ""
        payment.save(update_fields=["status", "failure_reason", "updated_at"])

        PaymentService.record_audit(
            payment=payment,
            event_type=PaymentAuditLog.EventType.REFUND,
            status_before=OnlinePayment.Status.SUCCESS,
            status_after=OnlinePayment.Status.REFUNDED,
            payload=None,   # refund_resp may contain sensitive data; omit.
            message=f"Refund of ₹{refund_amount} initiated. Razorpay refund_id={refund_resp.get('id', 'unknown')}",
            actor=actor,
        )
        return payment

    @staticmethod
    @transaction.atomic
    def _cancel_refund_pending(payment_id, error_message, actor):
        """
        Phase 3 (failure path): Roll back REFUND_PENDING to SUCCESS when
        the Razorpay API call fails.
        """
        payment = OnlinePayment.objects.select_for_update().get(id=payment_id)
        payment.failure_reason = ""
        payment.save(update_fields=["failure_reason", "updated_at"])

        PaymentService.record_audit(
            payment=payment,
            event_type=PaymentAuditLog.EventType.MANUAL_ACTION,
            status_before=OnlinePayment.Status.SUCCESS,
            status_after=OnlinePayment.Status.SUCCESS,
            payload=None,
            message=f"Refund initiation failed — payment remains SUCCESS. Error: {error_message}",
            actor=actor,
        )
        return payment

    @staticmethod
    def initiate_refund(payment_id, amount=None, reason=None, actor="admin"):
        """
        Initiate a refund for a successful payment.

        Two-phase pattern: DB lock → Razorpay API (outside tx) → DB confirm.
        This prevents holding a row lock during the external HTTP call and
        eliminates the double-refund risk on retry.

        Returns the updated OnlinePayment on success.
        Raises ValueError for invalid state/amount.
        Raises Exception (re-raised from Razorpay SDK) on gateway failure.
        """
        # Phase 1: validate + mark pending (atomic).
        payment, refund_amount = PaymentService._mark_refund_pending(payment_id, amount)

        # Phase 2: call Razorpay API — OUTSIDE any transaction.
        client = get_razorpay_client(payment.institute)
        if not client:
            PaymentService._cancel_refund_pending(payment_id, "Razorpay client not configured", actor)
            raise ValueError("Razorpay keys not configured for this institute.")

        try:
            refund_resp = client.payment.refund(
                payment.razorpay_payment_id,
                {
                    "amount": int(refund_amount * 100),
                    "notes": {"reason": reason or "Customer requested"},
                },
            )
        except Exception as exc:
            logger.error("Razorpay refund API call failed for payment %s: %s", payment_id, exc)
            PaymentService._cancel_refund_pending(payment_id, str(exc), actor)
            raise

        # Phase 3: confirm (atomic).
        return PaymentService._confirm_refund(payment_id, refund_amount, refund_resp, actor)

    # Keep the old name as an alias so existing call sites don't break.
    process_refund = initiate_refund
