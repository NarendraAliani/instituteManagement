from institutes.models import PaymentGatewayConfig


def get_active_gateway_config(gateway_name="razorpay", institute=None):
    """
    Returns the PaymentGatewayConfig that should serve live traffic.

    Resolution order:
      1. Institute-scoped config (if institute provided) — uses active_mode.
      2. Global config (institute=None) — uses active_mode to pick live vs test row.

    The active_mode field on the global config controls which credential set
    is currently serving payments. Switching modes only requires updating
    active_mode on the global config — no credential swap needed.
    """
    qs = PaymentGatewayConfig.objects.filter(
        gateway_name=gateway_name,
        is_active=True,
    )

    if institute:
        # Prefer institute-level config if present.
        # For institute configs we also respect active_mode.
        scoped_qs = qs.filter(institute=institute)
        # Find the active_mode from any scoped record (they share the same mode preference).
        scoped_any = scoped_qs.order_by('-updated_at').first()
        if scoped_any:
            active_mode = scoped_any.active_mode
            scoped = scoped_qs.filter(mode=active_mode).order_by('-updated_at').first()
            return scoped or scoped_any

    # Global config: find the active_mode sentinel row first.
    global_qs = qs.filter(institute__isnull=True)
    # The active_mode is stored on every row but is authoritative on the most-recently-updated one.
    sentinel = global_qs.order_by('-updated_at').first()
    if not sentinel:
        return None
    active_mode = sentinel.active_mode
    # Return the row matching the active mode.
    preferred = global_qs.filter(mode=active_mode).order_by('-updated_at').first()
    return preferred or sentinel


def get_gateway_config_for_mode(gateway_name="razorpay", mode="live", institute=None):
    """
    Returns the PaymentGatewayConfig for a specific mode regardless of active_mode.
    Used by the settings page to load both live and test configs simultaneously.
    """
    qs = PaymentGatewayConfig.objects.filter(
        gateway_name=gateway_name,
        is_active=True,
        mode=mode,
    )
    if institute:
        scoped = qs.filter(institute=institute).order_by('-updated_at').first()
        if scoped:
            return scoped
    return qs.filter(institute__isnull=True).order_by('-updated_at').first()


def get_active_mode(gateway_name="razorpay", institute=None):
    """Returns the currently active mode string ('live' or 'test')."""
    cfg = get_active_gateway_config(gateway_name, institute)
    return cfg.active_mode if cfg else PaymentGatewayConfig.MODE_LIVE


def set_active_mode(gateway_name="razorpay", mode="live", institute=None):
    """
    Switches the active mode for a gateway. Updates active_mode on ALL rows
    for this gateway+institute so the sentinel is consistent.
    """
    qs = PaymentGatewayConfig.objects.filter(
        gateway_name=gateway_name,
        is_active=True,
    )
    if institute:
        qs = qs.filter(institute=institute)
    else:
        qs = qs.filter(institute__isnull=True)
    qs.update(active_mode=mode)
