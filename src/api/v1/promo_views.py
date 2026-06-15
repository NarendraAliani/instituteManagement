from decimal import Decimal

from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from core.rbac import P, has_perm
from core.throttling import BurstThrottle
from institutes.models import Subscription
from promotions.services import PromoError, PromoService


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@throttle_classes([BurstThrottle])
def validate_coupon(request):
    if not has_perm(request.user, P.SUBSCRIPTION_VIEW):
        return Response({"status": "error", "message": "Permission denied."}, status=status.HTTP_403_FORBIDDEN)
    institute = getattr(request.user, "institute", None)
    if not institute:
        return Response({"status": "error", "message": "No institute linked to user."}, status=status.HTTP_400_BAD_REQUEST)

    code = (request.data.get("code") or "").strip()
    plan_name = (request.data.get("plan_name") or "").strip().upper()
    if plan_name not in dict(Subscription.PlanName.choices):
        return Response({"status": "error", "message": "Invalid plan."}, status=status.HTTP_400_BAD_REQUEST)

    amount_rupees = Subscription.PLAN_FEATURES.get(plan_name, {}).get("monthly_price", 0)
    if not amount_rupees or amount_rupees <= 0:
        return Response({"status": "error", "message": "Unable to resolve plan pricing."}, status=status.HTTP_400_BAD_REQUEST)

    try:
        validated = PromoService.validate(
            code=code,
            institute=institute,
            plan_name=plan_name,
            amount_rupees=Decimal(str(amount_rupees)),
            user=request.user,
            ip_address=request.META.get("REMOTE_ADDR"),
        )
    except PromoError as exc:
        return Response({"status": "error", "code": exc.code, "message": exc.message}, status=status.HTTP_400_BAD_REQUEST)

    return Response(
        {
            "status": "ok",
            "code": validated["code"],
            "discount_type": validated["discount_type"],
            "discount_amount": str(validated["discount_amount"]),
            "amount_before": str(validated["amount_before"]),
            "amount_after": str(validated["amount_after"]),
            "trial_extend_days": validated["trial_extend_days"],
        },
        status=status.HTTP_200_OK,
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@throttle_classes([BurstThrottle])
def apply_coupon(request):
    if not has_perm(request.user, P.SUBSCRIPTION_CHANGE):
        return Response({"status": "error", "message": "Permission denied."}, status=status.HTTP_403_FORBIDDEN)
    institute = getattr(request.user, "institute", None)
    if not institute:
        return Response({"status": "error", "message": "No institute linked to user."}, status=status.HTTP_400_BAD_REQUEST)

    code = (request.data.get("code") or "").strip()
    plan_name = (request.data.get("plan_name") or "").strip().upper()
    if plan_name not in dict(Subscription.PlanName.choices):
        return Response({"status": "error", "message": "Invalid plan."}, status=status.HTTP_400_BAD_REQUEST)

    amount_rupees = Subscription.PLAN_FEATURES.get(plan_name, {}).get("monthly_price", 0)
    if not amount_rupees or amount_rupees <= 0:
        return Response({"status": "error", "message": "Unable to resolve plan pricing."}, status=status.HTTP_400_BAD_REQUEST)

    try:
        redemption, validated = PromoService.apply_precheckout(
            code=code,
            institute=institute,
            plan_name=plan_name,
            amount_rupees=Decimal(str(amount_rupees)),
            user=request.user,
            ip_address=request.META.get("REMOTE_ADDR"),
        )
    except PromoError as exc:
        return Response({"status": "error", "code": exc.code, "message": exc.message}, status=status.HTTP_400_BAD_REQUEST)

    return Response(
        {
            "status": "ok",
            "redemption_id": redemption.id,
            "code": validated["code"],
            "discount_type": validated["discount_type"],
            "discount_amount": str(validated["discount_amount"]),
            "amount_before": str(validated["amount_before"]),
            "amount_after": str(validated["amount_after"]),
            "trial_extend_days": validated["trial_extend_days"],
        },
        status=status.HTTP_200_OK,
    )
