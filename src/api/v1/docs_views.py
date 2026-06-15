from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def api_documentation(request):
    """
    Lightweight API documentation endpoint for authenticated users.
    """
    endpoints = [
        {
            "method": "POST",
            "path": "/api/v1/token/",
            "auth": "Public",
            "purpose": "Obtain JWT access and refresh tokens.",
        },
        {
            "method": "POST",
            "path": "/api/v1/token/refresh/",
            "auth": "JWT",
            "purpose": "Refresh a valid JWT refresh token.",
        },
        {
            "method": "GET, POST, PUT, PATCH, DELETE",
            "path": "/api/v1/students/",
            "auth": "JWT",
            "purpose": "CRUD access for tenant-scoped students.",
        },
        {
            "method": "GET",
            "path": "/api/v1/fees/",
            "auth": "JWT",
            "purpose": "Read-only fee receipt listing.",
        },
        {
            "method": "POST",
            "path": "/api/v1/payment/create-order/",
            "auth": "JWT",
            "purpose": "Create a billing order for SaaS subscriptions.",
        },
        {
            "method": "POST",
            "path": "/api/v1/payment/webhook/",
            "auth": "Razorpay signature",
            "purpose": "Receive and process billing webhook events.",
        },
        {
            "method": "POST",
            "path": "/api/v1/billing/coupons/validate/",
            "auth": "JWT",
            "purpose": "Validate coupon eligibility and discount amount.",
        },
        {
            "method": "POST",
            "path": "/api/v1/billing/coupons/apply/",
            "auth": "JWT",
            "purpose": "Apply a coupon before checkout and create redemption tracking.",
        },
        {
            "method": "GET",
            "path": "/api/v1/finance/audit-log/<payment_id>/",
            "auth": "JWT",
            "purpose": "Fetch the audit trail for a payment.",
        },
        {
            "method": "GET",
            "path": "/api/v1/health/",
            "auth": "JWT + SuperAdmin",
            "purpose": "Inspect platform health and payment status.",
        },
    ]

    return Response(
        {
            "name": "EduSuite IMS API",
            "version": "v1",
            "authentication": {
                "primary": "JWT Bearer tokens",
                "browser": "Session authentication",
                "webhook": "HMAC/signature verification",
            },
            "throttling": {
                "authenticated": "1000/day",
                "anonymous": "100/day",
                "burst": "50/min",
            },
            "endpoints": endpoints,
        }
    )
