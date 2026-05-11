from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from promotions.models import PromoRedemption


class Command(BaseCommand):
    help = "Expires stale APPLIED promo redemptions (abandoned checkouts)."

    @transaction.atomic
    def handle(self, *args, **options):
        now = timezone.now()
        qs = PromoRedemption.all_objects.select_for_update().filter(
            status=PromoRedemption.Status.APPLIED,
        ).filter(
            expires_at__isnull=False,
            expires_at__lt=now,
        )
        count = qs.count()
        qs.update(status=PromoRedemption.Status.REJECTED, reason="expired_precheckout")
        self.stdout.write(self.style.SUCCESS(f"Expired {count} stale APPLIED redemption(s)."))

