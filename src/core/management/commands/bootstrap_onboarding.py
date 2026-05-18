from __future__ import annotations

import os

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction

from institutes.models import Institute


class Command(BaseCommand):
    help = "Optional, idempotent onboarding automation: create superadmin, seed demo data, and create a sample institute."

    def add_arguments(self, parser):
        parser.add_argument("--noinput", action="store_true", help="Run non-interactively (requires flags for credentials).")

        parser.add_argument("--create-superadmin", action="store_true", help="Create a SUPER_ADMIN user if missing.")
        parser.add_argument("--username", default="admin", help="Superadmin username (default: admin).")
        parser.add_argument("--email", default="admin@example.com", help="Superadmin email (default: admin@example.com).")
        parser.add_argument("--password", default="", help="Superadmin password (required with --noinput).")

        parser.add_argument("--seed-demo", action="store_true", help="Seed/reset demo institute data (username: demo, password: password).")

        parser.add_argument("--create-sample-institute", action="store_true", help="Create a minimal sample institute if missing.")
        parser.add_argument("--sample-subdomain", default="sample", help="Sample institute subdomain (default: sample).")
        parser.add_argument("--sample-name", default="Sample Institute", help="Sample institute name.")

    def handle(self, *args, **options):
        non_interactive = bool(options["noinput"])

        did_anything = False

        if options["create_superadmin"]:
            did_anything = True
            self._create_superadmin(
                non_interactive=non_interactive,
                username=options["username"],
                email=options["email"],
                password=options["password"],
            )

        if options["create_sample_institute"]:
            did_anything = True
            self._create_sample_institute(
                subdomain=options["sample_subdomain"],
                name=options["sample_name"],
            )

        if options["seed_demo"]:
            did_anything = True
            call_command("seed_demo_data")

        if not did_anything:
            self.stdout.write("Nothing to do. Try: --create-superadmin --seed-demo --create-sample-institute")

    def _create_superadmin(self, *, non_interactive: bool, username: str, email: str, password: str) -> None:
        User = get_user_model()

        existing = User.objects.filter(username=username).first()
        if existing:
            # Make sure role is correct; keep password unchanged.
            if getattr(existing, "role", None) != getattr(User, "Role", None).SUPER_ADMIN:
                try:
                    existing.role = User.Role.SUPER_ADMIN
                    existing.is_staff = True
                    existing.is_superuser = True
                    existing.save(update_fields=["role", "is_staff", "is_superuser"])
                except Exception:
                    pass
            self.stdout.write(self.style.SUCCESS(f"Superadmin exists: {username}"))
            return

        if non_interactive and not password:
            raise SystemExit("Missing --password (required with --noinput).")

        if non_interactive:
            user = User.objects.create_user(username=username, email=email, password=password)
            # Force superadmin semantics used across the app.
            if hasattr(User, "Role"):
                user.role = User.Role.SUPER_ADMIN
            user.is_staff = True
            user.is_superuser = True
            user.save()
            self.stdout.write(self.style.SUCCESS(f"Created superadmin: {username}"))
            return

        # Interactive fallback: delegate to Django's built-in flow.
        self.stdout.write("Launching interactive createsuperuser...")
        call_command("createsuperuser")

    @transaction.atomic
    def _create_sample_institute(self, *, subdomain: str, name: str) -> None:
        inst, created = Institute.objects.get_or_create(
            subdomain=subdomain,
            defaults={
                "name": name,
                "contact_email": f"{subdomain}@example.com",
                "is_trial": True,
            },
        )
        if created:
            self.stdout.write(self.style.SUCCESS(f"Created sample institute: {inst.name} ({inst.subdomain})"))
        else:
            self.stdout.write(self.style.SUCCESS(f"Sample institute exists: {inst.name} ({inst.subdomain})"))

