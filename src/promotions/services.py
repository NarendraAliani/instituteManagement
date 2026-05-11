from decimal import Decimal

from django.db import transaction
from django.db.models import F
from django.db.models import Count
from django.utils import timezone

from institutes.models import BillingTransaction, Subscription

from .models import PromoAuditLog, PromoCode, PromoOfferUsage, PromoRedemption


class PromoError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


class PromoService:
    """
    Enterprise-grade validation/redeem engine.
    """

    @staticmethod
    def _log(event, *, user=None, institute=None, promo_code="", detail=None):
        PromoAuditLog.objects.create(
            actor_user=user,
            institute=institute,
            promo_code=promo_code or "",
            event=event,
            detail=detail or {},
        )

    @staticmethod
    def validate(*, code, institute, plan_name, amount_rupees, user=None, ip_address=None, now=None):
        now = now or timezone.now()
        code_norm = (code or "").strip().upper()
        if not code_norm or len(code_norm) < 4:
            raise PromoError("invalid_code", "Invalid promo code.")

        promo = PromoCode.objects.select_related("offer", "offer__campaign").filter(code=code_norm).first()
        if not promo or not promo.is_active or not promo.offer.is_active:
            PromoService._log("VALIDATE_FAIL", user=user, institute=institute, promo_code=code_norm, detail={"reason": "not_found_or_inactive"})
            raise PromoError("not_found", "Promo code is not active.")

        offer = promo.offer
        if not offer.is_within_window(now=now):
            PromoService._log("VALIDATE_FAIL", user=user, institute=institute, promo_code=code_norm, detail={"reason": "expired_or_not_started"})
            raise PromoError("expired", "Promo code has expired or is not yet active.")

        if offer.allowed_institutes.exists() and not offer.allowed_institutes.filter(id=institute.id).exists():
            PromoService._log("VALIDATE_FAIL", user=user, institute=institute, promo_code=code_norm, detail={"reason": "tenant_not_eligible"})
            raise PromoError("not_eligible", "This promo code is not available for this institute.")

        allowed_plans = offer.allowed_plan_names or []
        if allowed_plans and (plan_name or "").upper() not in [p.upper() for p in allowed_plans]:
            PromoService._log("VALIDATE_FAIL", user=user, institute=institute, promo_code=code_norm, detail={"reason": "plan_not_eligible"})
            raise PromoError("plan_not_eligible", "Promo code is not valid for this plan.")

        amount_rupees = Decimal(str(amount_rupees)).quantize(Decimal("0.01"))
        if offer.min_purchase_amount is not None and amount_rupees < Decimal(str(offer.min_purchase_amount)).quantize(Decimal("0.01")):
            PromoService._log("VALIDATE_FAIL", user=user, institute=institute, promo_code=code_norm, detail={"reason": "min_amount"})
            raise PromoError("min_amount", "Purchase amount does not meet the minimum for this promo.")

        # First purchase only: must have no SUCCESS billing tx for this institute
        if offer.first_purchase_only:
            has_success = BillingTransaction.all_objects.filter(institute=institute, status=BillingTransaction.Status.SUCCESS).exists()
            if has_success:
                PromoService._log("VALIDATE_FAIL", user=user, institute=institute, promo_code=code_norm, detail={"reason": "not_first_purchase"})
                raise PromoError("not_first_purchase", "Promo code is only valid for the first purchase.")

        # Upgrade only: require existing subscription not trial/new
        if offer.upgrade_only:
            sub = institute.current_subscription
            if not sub or sub.status in [Subscription.Status.TRIAL]:
                PromoService._log("VALIDATE_FAIL", user=user, institute=institute, promo_code=code_norm, detail={"reason": "upgrade_only"})
                raise PromoError("upgrade_only", "Promo code is only valid for upgrades.")

        # Per-code max redemptions
        if promo.max_redemptions is not None:
            used = PromoRedemption.all_objects.filter(promo_code=promo, status=PromoRedemption.Status.REDEEMED).count()
            if used >= promo.max_redemptions:
                PromoService._log("VALIDATE_FAIL", user=user, institute=institute, promo_code=code_norm, detail={"reason": "code_limit"})
                raise PromoError("usage_limit", "Promo code usage limit reached.")

        # Per-offer total max redemptions
        if offer.max_redemptions_total is not None:
            used = PromoRedemption.all_objects.filter(offer=offer, status=PromoRedemption.Status.REDEEMED).count()
            if used >= offer.max_redemptions_total:
                PromoService._log("VALIDATE_FAIL", user=user, institute=institute, promo_code=code_norm, detail={"reason": "offer_total_limit"})
                raise PromoError("usage_limit", "Offer usage limit reached.")

        # Per-institute max redemptions
        if offer.max_redemptions_per_institute is not None:
            used = PromoRedemption.all_objects.filter(institute=institute, offer=offer, status=PromoRedemption.Status.REDEEMED).count()
            if used >= offer.max_redemptions_per_institute:
                PromoService._log("VALIDATE_FAIL", user=user, institute=institute, promo_code=code_norm, detail={"reason": "tenant_limit"})
                raise PromoError("usage_limit", "This institute has reached the usage limit for this offer.")

        # Duplicate redemption (redeemed)
        if PromoRedemption.all_objects.filter(institute=institute, promo_code=promo, status=PromoRedemption.Status.REDEEMED).exists():
            PromoService._log("VALIDATE_FAIL", user=user, institute=institute, promo_code=code_norm, detail={"reason": "duplicate_redeem"})
            raise PromoError("duplicate", "Promo code already redeemed by this institute.")

        discount = Decimal("0.00")
        if offer.discount_type == offer.DiscountType.PERCENT:
            pct = Decimal(str(offer.percent_off or 0)) / Decimal("100")
            discount = (amount_rupees * pct).quantize(Decimal("0.01"))
        elif offer.discount_type == offer.DiscountType.FLAT:
            discount = Decimal(str(offer.flat_off_amount or 0)).quantize(Decimal("0.01"))
        elif offer.discount_type == offer.DiscountType.TRIAL_EXTEND_DAYS:
            discount = Decimal("0.00")

        if discount < 0:
            discount = Decimal("0.00")
        if discount > amount_rupees:
            discount = amount_rupees

        amount_after = (amount_rupees - discount).quantize(Decimal("0.01"))

        PromoService._log(
            "VALIDATE_OK",
            user=user,
            institute=institute,
            promo_code=code_norm,
            detail={"plan_name": plan_name, "amount_before": str(amount_rupees), "discount": str(discount), "amount_after": str(amount_after)},
        )

        return {
            "code": code_norm,
            "offer_id": str(offer.id),
            "discount_type": offer.discount_type,
            "discount_amount": discount,
            "amount_before": amount_rupees,
            "amount_after": amount_after,
            "trial_extend_days": int(offer.trial_extend_days or 0),
        }

    @staticmethod
    @transaction.atomic
    def apply_precheckout(*, code, institute, plan_name, amount_rupees, user=None, ip_address=None):
        validated = PromoService.validate(
            code=code,
            institute=institute,
            plan_name=plan_name,
            amount_rupees=amount_rupees,
            user=user,
            ip_address=ip_address,
        )

        promo = PromoCode.objects.select_for_update().select_related("offer").get(code=validated["code"])
        offer = promo.offer

        # Concurrency hardening: enforce offer-level max redemptions using an atomic counter.
        if offer.max_redemptions_total is not None:
            usage, _ = PromoOfferUsage.objects.select_for_update().get_or_create(offer=offer)
            if usage.redeemed_total >= offer.max_redemptions_total:
                PromoService._log("VALIDATE_FAIL", user=user, institute=institute, promo_code=validated["code"], detail={"reason": "offer_total_limit_atomic"})
                raise PromoError("usage_limit", "Offer usage limit reached.")

        redemption = PromoRedemption.objects.create(
            institute=institute,
            promo_code=promo,
            offer=offer,
            status=PromoRedemption.Status.APPLIED,
            reason="",
            plan_name=(plan_name or "").upper(),
            currency=offer.currency,
            amount_before=validated["amount_before"],
            discount_amount=validated["discount_amount"],
            amount_after=validated["amount_after"],
            billing_reference_id="",
            expires_at=timezone.now() + timezone.timedelta(hours=2),
            actor_user=user,
            ip_address=ip_address,
        )
        return redemption, validated

    @staticmethod
    @transaction.atomic
    def mark_redeemed(*, institute, billing_reference_id, code, user=None):
        code_norm = (code or "").strip().upper()
        redemption = (
            PromoRedemption.objects.select_for_update()
            .filter(institute=institute, promo_code__code=code_norm, status=PromoRedemption.Status.APPLIED)
            .order_by("-created_at")
            .first()
        )
        if not redemption:
            PromoService._log("REDEEM_FAIL", user=user, institute=institute, promo_code=code_norm, detail={"reason": "no_applied_redemption"})
            raise PromoError("not_applied", "Promo code was not applied for this purchase.")

        redemption.status = PromoRedemption.Status.REDEEMED
        redemption.billing_reference_id = billing_reference_id or ""
        redemption.save(update_fields=["status", "billing_reference_id"])
        PromoService._log("REDEEM_OK", user=user, institute=institute, promo_code=code_norm, detail={"billing_reference_id": billing_reference_id})
        return redemption

    @staticmethod
    @transaction.atomic
    def mark_redeemed_by_id(*, institute, billing_reference_id, redemption_id):
        redemption = (
            PromoRedemption.objects.select_for_update()
            .filter(institute=institute, id=redemption_id)
            .first()
        )
        if not redemption:
            PromoService._log("REDEEM_FAIL", user=None, institute=institute, promo_code="", detail={"reason": "redemption_not_found", "redemption_id": str(redemption_id)})
            raise PromoError("not_found", "Redemption not found.")

        if redemption.status == PromoRedemption.Status.REDEEMED:
            return redemption

        if redemption.status != PromoRedemption.Status.APPLIED:
            PromoService._log("REDEEM_FAIL", user=None, institute=institute, promo_code=redemption.promo_code.code, detail={"reason": "invalid_state", "status": redemption.status})
            raise PromoError("invalid_state", "Redemption not in APPLIED state.")

        redemption.status = PromoRedemption.Status.REDEEMED
        redemption.billing_reference_id = billing_reference_id or ""
        redemption.save(update_fields=["status", "billing_reference_id"])

        # Atomic increment once per redemption finalization.
        offer = redemption.offer
        if offer.max_redemptions_total is not None:
            usage, _ = PromoOfferUsage.objects.get_or_create(offer=offer)
            PromoOfferUsage.objects.filter(id=usage.id).update(redeemed_total=F("redeemed_total") + 1)

        PromoService._log("REDEEM_OK", user=None, institute=institute, promo_code=redemption.promo_code.code, detail={"billing_reference_id": billing_reference_id, "redemption_id": str(redemption_id)})
        return redemption
