import secrets
import string
import uuid

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

from core.models import BaseTenantModel


class PromoCampaign(models.Model):
    """
    SuperAdmin-scoped campaign container (global).
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.name


class PromoOffer(models.Model):
    """
    Defines the business rules and discount behavior for a promo code family.

    This is global by default; can be restricted to one or more institutes and/or plans.
    """

    class DiscountType(models.TextChoices):
        PERCENT = "PERCENT", "Percentage"
        FLAT = "FLAT", "Flat Amount"
        TRIAL_EXTEND_DAYS = "TRIAL_EXTEND_DAYS", "Free Trial Extension (Days)"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    campaign = models.ForeignKey(PromoCampaign, on_delete=models.SET_NULL, null=True, blank=True, related_name="offers")

    name = models.CharField(max_length=200)
    discount_type = models.CharField(max_length=30, choices=DiscountType.choices)
    percent_off = models.PositiveIntegerField(null=True, blank=True, validators=[MinValueValidator(1)])
    flat_off_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    trial_extend_days = models.PositiveIntegerField(null=True, blank=True)

    currency = models.CharField(max_length=10, default="INR")
    min_purchase_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)

    # Eligibility / constraints
    is_active = models.BooleanField(default=True)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    first_purchase_only = models.BooleanField(default=False)
    upgrade_only = models.BooleanField(default=False)
    allow_stack = models.BooleanField(default=False)

    # Usage limits
    max_redemptions_total = models.PositiveIntegerField(null=True, blank=True)
    max_redemptions_per_institute = models.PositiveIntegerField(null=True, blank=True)

    # Plan scoping (plan_name comes from institutes.Subscription.PlanName)
    allowed_plan_names = models.JSONField(default=list, blank=True)

    # Tenant scoping (empty = global)
    allowed_institutes = models.ManyToManyField("institutes.Institute", blank=True, related_name="allowed_offers")

    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.name

    def is_within_window(self, now=None):
        now = now or timezone.now()
        if not self.is_active:
            return False
        if self.starts_at and now < self.starts_at:
            return False
        if self.ends_at and now > self.ends_at:
            return False
        if self.campaign and self.campaign.is_active:
            if self.campaign.starts_at and now < self.campaign.starts_at:
                return False
            if self.campaign.ends_at and now > self.campaign.ends_at:
                return False
        return True


class PromoOfferUsage(models.Model):
    """
    Atomic counter for offer-level redemptions to prevent race conditions under concurrency.
    """
    offer = models.OneToOneField(PromoOffer, on_delete=models.CASCADE, related_name="usage")
    redeemed_total = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.offer_id}:{self.redeemed_total}"


def _gen_code(length=10):
    alphabet = string.ascii_uppercase + string.digits
    # Avoid ambiguous chars
    alphabet = alphabet.replace("O", "").replace("0", "").replace("I", "").replace("1", "")
    return "".join(secrets.choice(alphabet) for _ in range(length))


class PromoCode(models.Model):
    """
    Redeemable promo code string mapped to an offer.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    offer = models.ForeignKey(PromoOffer, on_delete=models.CASCADE, related_name="codes")
    code = models.CharField(max_length=32, unique=True, db_index=True)
    is_active = models.BooleanField(default=True)
    max_redemptions = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.code

    @classmethod
    def create_bulk(cls, offer, count, *, length=10):
        codes = []
        for _ in range(count):
            codes.append(cls(offer=offer, code=_gen_code(length=length)))
        return cls.objects.bulk_create(codes, ignore_conflicts=True)


class PromoRedemption(BaseTenantModel):
    """
    Tracks redemption attempts and successful redemptions (tenant-scoped).
    """

    class Status(models.TextChoices):
        APPLIED = "APPLIED", "Applied (Pre-checkout)"
        REDEEMED = "REDEEMED", "Redeemed (Paid)"
        REJECTED = "REJECTED", "Rejected"

    promo_code = models.ForeignKey(PromoCode, on_delete=models.PROTECT, related_name="redemptions")
    offer = models.ForeignKey(PromoOffer, on_delete=models.PROTECT, related_name="redemptions")

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.APPLIED)
    reason = models.CharField(max_length=255, blank=True, default="")

    plan_name = models.CharField(max_length=50, blank=True, default="")
    currency = models.CharField(max_length=10, default="INR")
    amount_before = models.DecimalField(max_digits=12, decimal_places=2)
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    amount_after = models.DecimalField(max_digits=12, decimal_places=2)

    # SaaS billing linkage (Razorpay IDs or internal transaction ids)
    billing_reference_id = models.CharField(max_length=255, blank=True, default="")
    expires_at = models.DateTimeField(null=True, blank=True)

    actor_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["institute", "promo_code"],
                condition=Q(status="REDEEMED"),
                name="unique_redeemed_code_per_institute",
            ),
        ]

    def __str__(self):
        return f"{self.institute_id}:{self.promo_code.code}:{self.status}"


class PromoAuditLog(models.Model):
    """
    Global, immutable audit trail for promo validation/redeem events.
    """
    id = models.BigAutoField(primary_key=True)
    created_at = models.DateTimeField(auto_now_add=True)
    actor_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    institute = models.ForeignKey("institutes.Institute", on_delete=models.SET_NULL, null=True, blank=True)
    promo_code = models.CharField(max_length=32, blank=True, default="")
    event = models.CharField(max_length=50)  # VALIDATE_OK, VALIDATE_FAIL, REDEEM_OK, REDEEM_FAIL, ABUSE
    detail = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.event}:{self.promo_code}"
