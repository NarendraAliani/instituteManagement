from django.db.models import Count, Sum
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from core.throttling import BurstThrottle
from promotions.models import PromoAuditLog, PromoRedemption


def _require_superadmin(user):
    return bool(user and user.is_authenticated and getattr(user, "is_superadmin", False))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
@throttle_classes([BurstThrottle])
def coupon_analytics(request):
    if not _require_superadmin(request.user):
        return Response({"status": "error", "message": "Forbidden"}, status=status.HTTP_403_FORBIDDEN)

    redeemed = PromoRedemption.all_objects.filter(status=PromoRedemption.Status.REDEEMED)
    totals = redeemed.aggregate(
        redeemed_count=Count("id"),
        discount_total=Sum("discount_amount"),
        revenue_after_total=Sum("amount_after"),
    )
    top_codes = list(
        redeemed.values("promo_code__code")
        .annotate(redeemed_count=Count("id"), discount_total=Sum("discount_amount"))
        .order_by("-redeemed_count")[:10]
    )
    top_offers = list(
        redeemed.values("offer__name")
        .annotate(redeemed_count=Count("id"), discount_total=Sum("discount_amount"))
        .order_by("-redeemed_count")[:10]
    )
    abandoned = PromoAuditLog.objects.filter(event="CHECKOUT_ABANDONED").count()
    recent_failures = list(
        PromoAuditLog.objects.filter(event="VALIDATE_FAIL").order_by("-created_at")[:50].values("created_at", "promo_code", "event", "detail")
    )
    return Response(
        {
            "status": "ok",
            "totals": totals,
            "top_codes": top_codes,
            "top_offers": top_offers,
            "abandoned_checkouts": abandoned,
            "recent_validate_failures": recent_failures,
        }
    )
