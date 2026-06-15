"""
finance/tasks.py — Background payment reconciliation tasks.

Both tasks run without a tenant context (they are system-level jobs that
span all institutes). They use OnlinePayment.all_objects + set_tenant_bypass
to bypass the TenantManager filter. The bypass is always cleaned up in a
finally block.

Scheduling: both tasks must be registered in config/celery.py beat_schedule.
See the beat_schedule definition there for the configured intervals.
"""

import logging
from celery import shared_task
from django.db import transaction
from django.utils import timezone
from datetime import timedelta

from .models import OnlinePayment, PaymentAuditLog
from .services.payments import PaymentService, InvalidTransition
from .utils import get_razorpay_client
from core.tenant import set_tenant_bypass

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3)
def reconcile_stale_payments(self):
    """
    Reconcile PENDING payments that haven't been updated for 1 hour.

    For each stale payment:
      - Queries Razorpay for the order status.
      - If paid+captured → calls PaymentService.process_payment_success
        (which uses select_for_update and the state machine guard).
      - If attempted but >24h old → marks EXPIRED via the service layer
        (select_for_update + state machine guard, with audit log).
      - Skips payments whose institute has no Razorpay client configured.

    Uses all_objects + tenant bypass so the TenantManager doesn't filter
    out records (no thread-local institute in a Celery worker).
    """
    stale_threshold = timezone.now() - timedelta(hours=1)
    set_tenant_bypass(True)
    count = 0
    recovered = 0

    try:
        pending_payments = (
            OnlinePayment.all_objects
            .filter(
                status=OnlinePayment.Status.PENDING,
                created_at__lt=stale_threshold,
                created_at__gt=timezone.now() - timedelta(days=2),
            )
            .select_related("institute")
        )

        for payment in pending_payments:
            try:
                count += 1
                client = get_razorpay_client(payment.institute)
                if not client:
                    logger.warning(
                        "Reconciler: no Razorpay client for institute %s — skipping payment %s",
                        payment.institute_id, payment.razorpay_order_id,
                    )
                    continue

                order = client.order.fetch(payment.razorpay_order_id)

                if order["status"] == "paid":
                    payments_resp = client.order.payments(payment.razorpay_order_id)
                    items = payments_resp.get("items", [])
                    if items:
                        latest = items[0]
                        if latest["status"] == "captured":
                            PaymentService.process_payment_success(
                                order_id=payment.razorpay_order_id,
                                payment_id=latest["id"],
                                signature="RECONCILED_BY_SYSTEM",
                                payload=None,
                                actor="reconciliation_engine",
                            )
                            recovered += 1
                            logger.info(
                                "Reconciler: recovered payment %s",
                                payment.razorpay_order_id,
                            )

                elif (
                    order["status"] == "attempted"
                    and payment.created_at < timezone.now() - timedelta(hours=24)
                ):
                    # Mark EXPIRED via the service layer so we get:
                    #   - select_for_update (no race with concurrent webhook)
                    #   - state machine guard (won't overwrite SUCCESS)
                    #   - audit log entry
                    _expire_payment(payment)

            except InvalidTransition as it:
                # State machine blocked the transition — log and continue.
                logger.warning("Reconciler: blocked transition for %s: %s", payment.razorpay_order_id, it)
            except Exception as exc:
                logger.error(
                    "Reconciler: error processing payment %s: %s",
                    payment.razorpay_order_id, exc,
                )

    finally:
        set_tenant_bypass(False)

    logger.info("Reconciler: processed=%d recovered=%d", count, recovered)
    return f"Processed {count} stale payments, recovered {recovered}."


@transaction.atomic
def _expire_payment(payment):
    """
    Atomically expire a single stale payment with select_for_update and
    an audit log entry. Skips if the payment is already in a terminal state.
    """
    locked = OnlinePayment.objects.select_for_update().get(pk=payment.pk)
    status_before = locked.status

    # Guard: don't overwrite a SUCCESS that arrived between the query and now.
    if locked.status not in (OnlinePayment.Status.PENDING, OnlinePayment.Status.AUTHORIZED):
        logger.info(
            "Reconciler: payment %s already in state %s — skipping EXPIRED transition.",
            locked.razorpay_order_id, locked.status,
        )
        return

    locked.status = OnlinePayment.Status.EXPIRED
    locked.save(update_fields=["status", "updated_at"])

    PaymentService.record_audit(
        payment=locked,
        event_type=PaymentAuditLog.EventType.RECONCILIATION,
        status_before=status_before,
        status_after=OnlinePayment.Status.EXPIRED,
        payload=None,
        message="Marked EXPIRED by reconciliation engine (attempted >24h, no capture).",
        actor="reconciliation_engine",
    )


@shared_task
def cleanup_expired_orders():
    """
    Soft-archive very old PENDING/EXPIRED orders (>7 days).

    IMPORTANT: We do NOT hard-delete OnlinePayment records because:
      1. PaymentAuditLog.on_delete=PROTECT would raise ProtectedError.
      2. Financial records must be retained for regulatory compliance.

    Instead we mark them EXPIRED (if still PENDING) so they are excluded
    from active reconciliation without destroying the audit trail.
    Hard deletion should only happen via a separate, explicitly-approved
    data-retention management command with a much longer retention window.
    """
    old_threshold = timezone.now() - timedelta(days=7)
    set_tenant_bypass(True)
    archived = 0

    try:
        stale = (
            OnlinePayment.all_objects
            .filter(
                status=OnlinePayment.Status.PENDING,
                created_at__lt=old_threshold,
            )
            .select_related("institute")
        )
        for payment in stale:
            try:
                _expire_payment(payment)
                archived += 1
            except Exception as exc:
                logger.error(
                    "cleanup_expired_orders: failed to archive payment %s: %s",
                    payment.razorpay_order_id, exc,
                )
    finally:
        set_tenant_bypass(False)

    logger.info("cleanup_expired_orders: archived %d old PENDING payments.", archived)
    return f"Archived {archived} old pending orders."
