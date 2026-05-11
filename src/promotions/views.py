from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.shortcuts import redirect, render, get_object_or_404
from django.views import View
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from .models import PromoCampaign, PromoCode, PromoOffer


class SuperAdminOnlyMixin(UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_authenticated and getattr(self.request.user, "is_superadmin", False)


class PromoDashboardView(LoginRequiredMixin, SuperAdminOnlyMixin, View):
    template_name = "promotions/dashboard.html"

    def get(self, request):
        ctx = {
            "campaigns": PromoCampaign.objects.all()[:50],
            "offers": PromoOffer.objects.select_related("campaign").all()[:50],
            "codes": PromoCode.objects.select_related("offer").all()[:50],
        }
        return render(request, self.template_name, ctx)


class PromoOfferCreateView(LoginRequiredMixin, SuperAdminOnlyMixin, View):
    template_name = "promotions/offer_create.html"

    def get(self, request):
        return render(request, self.template_name, {"campaigns": PromoCampaign.objects.all()})

    def post(self, request):
        name = (request.POST.get("name") or "").strip()
        discount_type = (request.POST.get("discount_type") or "").strip()
        percent_off = (request.POST.get("percent_off") or "").strip()
        flat_off_amount = (request.POST.get("flat_off_amount") or "").strip()
        trial_extend_days = (request.POST.get("trial_extend_days") or "").strip()
        allowed_plan_names = (request.POST.get("allowed_plan_names") or "").strip()
        starts_at_raw = (request.POST.get("starts_at") or "").strip()
        ends_at_raw = (request.POST.get("ends_at") or "").strip()

        if not name or not discount_type:
            messages.error(request, "Name and discount type are required.")
            return redirect("promo_offer_create")

        def _parse_local(dt_raw):
            if not dt_raw:
                return None
            # datetime-local input gives "YYYY-MM-DDTHH:MM" (no tz). Treat as current TZ.
            parsed = parse_datetime(dt_raw)
            if parsed is None:
                # parse_datetime expects seconds sometimes; try appending ":00"
                parsed = parse_datetime(f"{dt_raw}:00")
            if parsed is None:
                return None
            if timezone.is_naive(parsed):
                return timezone.make_aware(parsed, timezone.get_current_timezone())
            return parsed

        starts_at = _parse_local(starts_at_raw)
        ends_at = _parse_local(ends_at_raw)
        if starts_at and ends_at and ends_at <= starts_at:
            messages.error(request, "Offer end must be after offer start.")
            return redirect("promo_offer_create")

        offer = PromoOffer.objects.create(
            name=name,
            discount_type=discount_type,
            percent_off=int(percent_off) if percent_off else None,
            flat_off_amount=flat_off_amount or None,
            trial_extend_days=int(trial_extend_days) if trial_extend_days else None,
            allowed_plan_names=[p.strip().upper() for p in allowed_plan_names.split(",") if p.strip()],
            starts_at=starts_at,
            ends_at=ends_at,
            created_by=request.user,
        )
        messages.success(request, f"Offer created: {offer.name}")
        return redirect("promo_dashboard")


class PromoCodeBulkGenerateView(LoginRequiredMixin, SuperAdminOnlyMixin, View):
    def post(self, request, offer_id):
        offer = get_object_or_404(PromoOffer, id=offer_id)
        try:
            count = int(request.POST.get("count") or "0")
        except ValueError:
            count = 0
        if count <= 0 or count > 5000:
            messages.error(request, "Count must be between 1 and 5000.")
            return redirect("promo_dashboard")

        PromoCode.create_bulk(offer=offer, count=count, length=10)
        messages.success(request, f"Generated {count} codes for offer {offer.name}.")
        return redirect("promo_dashboard")
