from institutes.models import PaymentGatewayConfig


def get_active_gateway_config(gateway_name="razorpay", institute=None):
    qs = PaymentGatewayConfig.objects.filter(
        gateway_name=gateway_name,
        is_active=True,
    )
    if institute:
        # Prefer institute-level config if present.
        scoped = qs.filter(institute=institute).order_by('-updated_at').first()
        if scoped:
            return scoped
    return qs.filter(institute__isnull=True).order_by('-updated_at').first()
