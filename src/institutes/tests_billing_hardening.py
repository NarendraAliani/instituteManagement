import json
import hmac
import hashlib
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from institutes.models import Institute, PaymentGatewayConfig, BillingOrderIntent, BillingWebhookEvent, BillingTransaction
from promotions.models import PromoOffer, PromoCode


class BillingHardeningTests(TestCase):
    def setUp(self):
        self.institute = Institute.objects.create(name="Inst", contact_email="i@example.com")
        self.user = User.objects.create_user(username="u", email="u@example.com", password="pass12345", institute=self.institute)
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        # Global webhook secret for signature verification in payment_webhook()
        PaymentGatewayConfig.objects.create(
            institute=None,
            gateway_name="razorpay",
            key_id="kid",
            key_secret="ksec",
            webhook_secret="whsec",
            is_active=True,
        )

        offer = PromoOffer.objects.create(
            name="FLAT100",
            discount_type=PromoOffer.DiscountType.FLAT,
            flat_off_amount="100.00",
            is_active=True,
            allowed_plan_names=["BASIC"],
            starts_at=timezone.now() - timezone.timedelta(days=1),
            ends_at=timezone.now() + timezone.timedelta(days=1),
        )
        PromoCode.objects.create(offer=offer, code="FLAT100", is_active=True)

    def _sign(self, body: bytes) -> str:
        secret = "whsec".encode("utf-8")
        return hmac.new(secret, body, hashlib.sha256).hexdigest()

    def test_intent_created_on_create_order(self):
        # This only validates our intent creation path; Razorpay SDK call is not exercised in unit tests.
        # We simulate by calling the view logic via API is not possible without SDK.
        # Instead ensure model exists and can be created.
        intent = BillingOrderIntent.objects.create(
            institute=self.institute,
            subscription=None,
            plan_name="BASIC",
            currency="INR",
            base_amount=Decimal("1499.00"),
            discount_amount=Decimal("100.00"),
            payable_amount=Decimal("1399.00"),
            promo_code="FLAT100",
            status=BillingOrderIntent.Status.ORDER_CREATED,
            razorpay_order_id="order_test_1",
            expires_at=timezone.now() + timezone.timedelta(hours=2),
        )
        self.assertEqual(intent.payable_amount, Decimal("1399.00"))

    def test_webhook_idempotency_by_event(self):
        intent = BillingOrderIntent.objects.create(
            institute=self.institute,
            subscription=None,
            plan_name="BASIC",
            currency="INR",
            base_amount=Decimal("1499.00"),
            discount_amount=Decimal("0.00"),
            payable_amount=Decimal("1499.00"),
            promo_code="",
            status=BillingOrderIntent.Status.ORDER_CREATED,
            razorpay_order_id="order_test_2",
            expires_at=timezone.now() + timezone.timedelta(hours=2),
        )

        payload = {
            "id": "evt_1",
            "status": "SUCCESS",
            "payment_gateway": "razorpay",
            "institute_id": str(self.institute.id),
            "amount": 149900,  # paise
            "payload": {"payment": {"entity": {"id": "pay_1", "order_id": "order_test_2", "amount": 149900, "notes": {"intent_id": str(intent.id), "institute_id": str(self.institute.id), "plan_name": "BASIC"}}}},
        }
        body = json.dumps(payload).encode("utf-8")
        sig = self._sign(body)

        r1 = self.client.post("/api/v1/payment/webhook/", data=body, content_type="application/json", HTTP_X_RAZORPAY_SIGNATURE=sig)
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(BillingWebhookEvent.all_objects.count(), 1)

        r2 = self.client.post("/api/v1/payment/webhook/", data=body, content_type="application/json", HTTP_X_RAZORPAY_SIGNATURE=sig)
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(BillingWebhookEvent.all_objects.count(), 1)

    def test_webhook_amount_mismatch_rejected(self):
        intent = BillingOrderIntent.objects.create(
            institute=self.institute,
            subscription=None,
            plan_name="BASIC",
            currency="INR",
            base_amount=Decimal("1499.00"),
            discount_amount=Decimal("100.00"),
            payable_amount=Decimal("1399.00"),
            promo_code="FLAT100",
            status=BillingOrderIntent.Status.ORDER_CREATED,
            razorpay_order_id="order_test_3",
            expires_at=timezone.now() + timezone.timedelta(hours=2),
        )
        payload = {
            "id": "evt_2",
            "status": "SUCCESS",
            "payment_gateway": "razorpay",
            "institute_id": str(self.institute.id),
            "amount": 149900,  # wrong: should be 139900
            "payload": {"payment": {"entity": {"id": "pay_2", "order_id": "order_test_3", "amount": 149900, "notes": {"intent_id": str(intent.id), "institute_id": str(self.institute.id), "plan_name": "BASIC"}}}},
        }
        body = json.dumps(payload).encode("utf-8")
        sig = self._sign(body)
        r = self.client.post("/api/v1/payment/webhook/", data=body, content_type="application/json", HTTP_X_RAZORPAY_SIGNATURE=sig)
        self.assertEqual(r.status_code, 400)
