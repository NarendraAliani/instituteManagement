from django.core.management.base import BaseCommand
from django.db import connection, transaction


class Command(BaseCommand):
    help = (
        "Sanitizes encrypted Institute fields that may contain legacy plaintext values. "
        "This sets the affected columns to NULL so the app can boot; re-enter secrets in UI afterwards."
    )

    @transaction.atomic
    def handle(self, *args, **options):
        if connection.vendor != "sqlite":
            self.stdout.write(self.style.WARNING("Skipped: sanitizer is intended for SQLite dev databases only."))
            return

        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE institutes_institute
                SET
                    telegram_bot_token = NULL,
                    smtp_password = NULL,
                    google_form_webhook_secret = NULL
                WHERE
                    telegram_bot_token IS NOT NULL
                    OR smtp_password IS NOT NULL
                    OR google_form_webhook_secret IS NOT NULL
                """
            )
            self.stdout.write(self.style.SUCCESS("Sanitized encrypted Institute credential fields (set to NULL)."))

