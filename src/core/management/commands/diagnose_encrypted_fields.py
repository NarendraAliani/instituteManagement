from django.core.management.base import BaseCommand

from django.core.exceptions import SuspiciousOperation

from institutes.models import Institute


class Command(BaseCommand):
    help = "Diagnose django-cryptography decrypt failures for encrypted Institute fields."

    def handle(self, *args, **options):
        fields = [
            "telegram_bot_token",
            "smtp_password",
            "google_form_webhook_secret",
            "razorpay_key_secret",
            "razorpay_webhook_secret",
        ]

        bad = 0
        total = 0
        for inst in Institute.objects.all().only("id", "name"):
            total += 1
            for f in fields:
                try:
                    getattr(inst, f)
                except Exception as exc:
                    # django-cryptography raises BadSignature (a subclass of SuspiciousOperation)
                    if isinstance(exc, SuspiciousOperation) or exc.__class__.__name__ in ("BadSignature",):
                        bad += 1
                        self.stdout.write(
                            self.style.ERROR(
                                f"Decrypt failed institute_id={inst.id} name={inst.name!r} field={f} exc={exc.__class__.__name__}:{exc}"
                            )
                        )
                    else:
                        raise

        if bad:
            self.stdout.write(self.style.WARNING(f"Found {bad} decrypt failure(s) across {total} institute(s)."))
        else:
            self.stdout.write(self.style.SUCCESS(f"No decrypt failures across {total} institute(s)."))

