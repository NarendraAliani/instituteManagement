from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from core.throttling import BurstThrottle
from promotions.models import PromoAuditLog


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@throttle_classes([BurstThrottle])
def track_coupon_event(request):
    """
    Lightweight client-side telemetry for promo checkout UX.
    Does NOT influence pricing/authorization. Used for analytics only.
    """
    institute = getattr(request.user, "institute", None)
    event = (request.data.get("event") or "").strip().upper()
    promo_code = (request.data.get("promo_code") or "").strip().upper()
    detail = request.data.get("detail") or {}
    if not event:
        return Response({"status": "error", "message": "Missing event."}, status=status.HTTP_400_BAD_REQUEST)

    PromoAuditLog.objects.create(
        actor_user=request.user,
        institute=institute,
        promo_code=promo_code,
        event=event[:50],
        detail=detail if isinstance(detail, dict) else {"detail": str(detail)},
    )
    return Response({"status": "ok"})

