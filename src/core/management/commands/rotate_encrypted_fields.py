from django.core.management.base import BaseCommand
from django.db import transaction

from institutes.models import Institute


class Command(BaseCommand):
    help = (
        "Re-encrypt django-cryptography encrypted fields using the primary FERNET_KEYS[0]. "
        "Run this after setting FIELD_ENCRYPTION_LEGACY_KEYS so old data can be decrypted."
    )

    @transaction.atomic
    def handle(self, *args, **options):
        updated = 0
        for inst in Institute.objects.all():
            # Re-assign encrypted fields to themselves to force re-save with the active key.
            inst.telegram_bot_token = inst.telegram_bot_token
            inst.smtp_password = inst.smtp_password
            inst.google_form_webhook_secret = inst.google_form_webhook_secret
            inst.razorpay_key_secret = inst.razorpay_key_secret
            inst.razorpay_webhook_secret = getattr(inst, "razorpay_webhook_secret", None)
            inst.save(
                update_fields=[
                    "telegram_bot_token",
                    "smtp_password",
                    "google_form_webhook_secret",
                    "razorpay_key_secret",
                    "razorpay_webhook_secret",
                    "updated_at",
                ]
            )
            updated += 1

        self.stdout.write(self.style.SUCCESS(f"Re-encrypted fields for {updated} institute(s)."))

