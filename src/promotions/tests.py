from decimal import Decimal

from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from institutes.models import Institute, Subscription
from promotions.models import PromoCode, PromoOffer
from promotions.services import PromoError, PromoService
from rest_framework.test import APIClient


class PromoServiceTests(TestCase):
    def setUp(self):
        self.institute = Institute.objects.create(
            name="Test Inst",
            contact_email="t@example.com",
        )
        self.user = User.objects.create_user(
            username="u1",
            email="u1@example.com",
            password="pass12345",
            institute=self.institute,
        )

        self.offer = PromoOffer.objects.create(
            name="LAUNCH25",
            discount_type=PromoOffer.DiscountType.PERCENT,
            percent_off=25,
            is_active=True,
            allowed_plan_names=["BASIC"],
            starts_at=timezone.now() - timezone.timedelta(days=1),
            ends_at=timezone.now() + timezone.timedelta(days=1),
        )
        self.code = PromoCode.objects.create(offer=self.offer, code="SAVE25", is_active=True)

    def test_validate_ok_percent(self):
        out = PromoService.validate(
            code="save25",
            institute=self.institute,
            plan_name="BASIC",
            amount_rupees=Decimal("1000.00"),
            user=self.user,
        )
        self.assertEqual(out["code"], "SAVE25")
        self.assertEqual(out["discount_amount"], Decimal("250.00"))
        self.assertEqual(out["amount_after"], Decimal("750.00"))

    def test_validate_plan_not_eligible(self):
        with self.assertRaises(PromoError) as ctx:
            PromoService.validate(
                code="SAVE25",
                institute=self.institute,
                plan_name="PRO",
                amount_rupees=Decimal("1000.00"),
                user=self.user,
            )
        self.assertEqual(ctx.exception.code, "plan_not_eligible")

    def test_validate_expired(self):
        self.offer.ends_at = timezone.now() - timezone.timedelta(days=1)
        self.offer.save(update_fields=["ends_at"])
        with self.assertRaises(PromoError) as ctx:
            PromoService.validate(
                code="SAVE25",
                institute=self.institute,
                plan_name="BASIC",
                amount_rupees=Decimal("1000.00"),
                user=self.user,
            )
        self.assertEqual(ctx.exception.code, "expired")


class PromoApiTests(TestCase):
    def setUp(self):
        self.institute = Institute.objects.create(name="Inst", contact_email="i@example.com")
        self.user = User.objects.create_user(
            username="u2",
            email="u2@example.com",
            password="pass12345",
            institute=self.institute,
            role=User.Role.INSTITUTE_ADMIN,
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        self.offer = PromoOffer.objects.create(
            name="SAVE10",
            discount_type=PromoOffer.DiscountType.FLAT,
            flat_off_amount="100",
            is_active=True,
            allowed_plan_names=["BASIC"],
            starts_at=timezone.now() - timezone.timedelta(days=1),
            ends_at=timezone.now() + timezone.timedelta(days=1),
        )
        self.code = PromoCode.objects.create(offer=self.offer, code="FLAT100", is_active=True)

    def test_validate_endpoint_does_not_accept_amount(self):
        resp = self.client.post("/api/v1/billing/coupons/validate/", {"code": "FLAT100", "plan_name": "BASIC"}, format="json")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["status"], "ok")

    def test_apply_endpoint(self):
        resp = self.client.post("/api/v1/billing/coupons/apply/", {"code": "FLAT100", "plan_name": "BASIC"}, format="json")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["status"], "ok")


class PromoCleanupTests(TestCase):
    def test_cleanup_stale_applied(self):
        inst = Institute.objects.create(name="I", contact_email="i@example.com")
        user = User.objects.create_user(username="u3", email="u3@example.com", password="pass12345", institute=inst)
        offer = PromoOffer.objects.create(
            name="T",
            discount_type=PromoOffer.DiscountType.FLAT,
            flat_off_amount="10",
            is_active=True,
            allowed_plan_names=["BASIC"],
            starts_at=timezone.now() - timezone.timedelta(days=1),
            ends_at=timezone.now() + timezone.timedelta(days=1),
        )
        PromoCode.objects.create(offer=offer, code="T100", is_active=True)
        redemption, _ = PromoService.apply_precheckout(code="T100", institute=inst, plan_name="BASIC", amount_rupees=Decimal("100.00"), user=user)
        redemption.expires_at = timezone.now() - timezone.timedelta(minutes=1)
        redemption.save(update_fields=["expires_at"])

        from django.core.management import call_command
        call_command("cleanup_stale_redemptions")
        redemption.refresh_from_db()
        self.assertEqual(redemption.status, "REJECTED")
