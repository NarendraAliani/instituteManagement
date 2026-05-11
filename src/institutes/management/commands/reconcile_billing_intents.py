from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from institutes.models import BillingEventLedger, BillingOrderIntent


class Command(BaseCommand):
    help = "Reconciles stale billing intents (marks expired) and writes ledger entries."

    @transaction.atomic
    def handle(self, *args, **options):
        now = timezone.now()
        stale = BillingOrderIntent.all_objects.select_for_update().filter(
            status__in=[BillingOrderIntent.Status.CREATED, BillingOrderIntent.Status.ORDER_CREATED],
            expires_at__isnull=False,
            expires_at__lt=now,
        )
        count = stale.count()
        for intent in stale:
            intent.status = BillingOrderIntent.Status.EXPIRED
            intent.failure_reason = intent.failure_reason or "expired_checkout"
            intent.save(update_fields=["status", "failure_reason", "updated_at"])
            BillingEventLedger.objects.create(
                institute=intent.institute,
                event_type=BillingEventLedger.EventType.PAYMENT_FAILED,
                intent=intent,
                subscription=intent.subscription,
                amount=intent.payable_amount,
                currency=intent.currency,
                metadata={"reason": "intent_expired"},
            )

        self.stdout.write(self.style.SUCCESS(f"Expired {count} stale billing intent(s)."))

