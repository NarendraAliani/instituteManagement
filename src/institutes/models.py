import uuid
from django.db import models
from django.db.models import Q
from django_cryptography.fields import encrypt
from core.models import BaseTenantModel

class Institute(models.Model):
    """
    Global Model - The Root of the Tenant System
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    subdomain = models.CharField(max_length=100, unique=True, null=True, blank=True)
    contact_email = models.EmailField()
    contact_phone = models.CharField(max_length=20, null=True, blank=True)
    address = models.TextField(null=True, blank=True)
    
    # Branding
    logo = models.ImageField(upload_to='institutes/logos/', null=True, blank=True)
    signature = models.ImageField(upload_to='institutes/signatures/', null=True, blank=True)
    
    # Notification Config
    telegram_bot_token = encrypt(models.CharField(max_length=255, null=True, blank=True))
    telegram_chat_id = models.CharField(max_length=100, null=True, blank=True)
    
    smtp_host = models.CharField(max_length=255, null=True, blank=True)
    smtp_port = models.IntegerField(null=True, blank=True)
    smtp_user = models.CharField(max_length=255, null=True, blank=True)
    smtp_password = encrypt(models.CharField(max_length=255, null=True, blank=True))
    
    # Google Form Enquiry Integration
    google_form_webhook_secret = encrypt(models.CharField(
        max_length=100, null=True, blank=True,
        help_text="Secret key used to authenticate incoming Google Form webhooks"
    ))

    # Razorpay Config
    razorpay_key_id = models.CharField(max_length=255, null=True, blank=True)
    razorpay_key_secret = encrypt(models.CharField(max_length=255, null=True, blank=True))
    razorpay_webhook_secret = encrypt(models.CharField(max_length=255, null=True, blank=True))
    is_online_payment_enabled = models.BooleanField(default=False)

    is_active = models.BooleanField(default=True)
    is_trial = models.BooleanField(default=True)
    trial_end_date = models.DateTimeField(null=True, blank=True)
    last_demo_reset = models.DateTimeField(null=True, blank=True)
    valid_upto = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def is_currently_valid(self):
        """Checks if the institute is active and within its valid date range."""
        from django.utils import timezone
        if not self.is_active:
            return False
        if self.valid_upto and self.valid_upto < timezone.now().date():
            return False
        return True

    @property
    def days_remaining(self):
        """Calculates days remaining until valid_upto or trial_end_date."""
        from django.utils import timezone
        target_date = self.valid_upto
        if self.is_trial and self.trial_end_date:
            target_date = self.trial_end_date.date()
        
        if not target_date:
            return None
        delta = target_date - timezone.now().date()
        return delta.days

    @property
    def student_count(self):
        return self.student_records.count()

    @property
    def enrollment_count(self):
        return self.enrollment_records.count()

    def get_webhook_url(self):
        """Returns the full webhook URL path for Google Form integration."""
        if self.google_form_webhook_secret:
            return f"/api/enquiry/webhook/{self.google_form_webhook_secret}/"
        return None

    def __str__(self):
        return self.name

    @property
    def current_subscription(self):
        return self.subscription_records.order_by('-created_at').first()

    def has_feature(self, feature_name):
        subscription = self.current_subscription
        if not subscription:
            return False
        return subscription.has_feature(feature_name)


class Subscription(BaseTenantModel):
    class PlanName(models.TextChoices):
        BASIC = 'BASIC', 'Basic'
        PRO = 'PRO', 'Pro'
        ENTERPRISE = 'ENTERPRISE', 'Enterprise'

    class Status(models.TextChoices):
        TRIAL = 'TRIAL', 'Trial'
        ACTIVE = 'ACTIVE', 'Active'
        PENDING_VERIFICATION = 'PENDING_VERIFICATION', 'Pending Verification'
        EXPIRED = 'EXPIRED', 'Expired'
        SUSPENDED = 'SUSPENDED', 'Suspended'

    PLAN_FEATURES = {
        PlanName.BASIC: {
            'features': ['Student Management', 'Attendance', 'Fee Receipts'],
            'limits': {'students': 300, 'users': 5},
            'monthly_price': 1499,
        },
        PlanName.PRO: {
            'features': ['All Basic Features', 'Certificates', 'Advanced Reports', 'API Access'],
            'limits': {'students': 2000, 'users': 25},
            'monthly_price': 3999,
        },
        PlanName.ENTERPRISE: {
            'features': ['All Pro Features', 'Priority Support', 'Custom Integrations'],
            'limits': {'students': 100000, 'users': 500},
            'monthly_price': 9999,
        },
    }

    plan_name = models.CharField(max_length=20, choices=PlanName.choices, default=PlanName.BASIC)
    status = models.CharField(max_length=25, choices=Status.choices, default=Status.TRIAL)
    start_date = models.DateTimeField()
    end_date = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    grace_days = models.PositiveIntegerField(default=3)
    payment_reference = models.CharField(max_length=255, null=True, blank=True)
    payment_gateway = models.CharField(max_length=20, null=True, blank=True, help_text="e.g. razorpay, stripe")

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['institute'],
                condition=Q(is_active=True),
                name='unique_active_subscription_per_institute',
            ),
        ]

    def __str__(self):
        return f"{self.institute.name} - {self.get_plan_name_display()} ({self.get_status_display()})"

    @property
    def plan_features(self):
        return self.PLAN_FEATURES.get(self.plan_name, {}).get('features', [])

    @property
    def plan_limits(self):
        return self.PLAN_FEATURES.get(self.plan_name, {}).get('limits', {})

    @property
    def monthly_price(self):
        return self.PLAN_FEATURES.get(self.plan_name, {}).get('monthly_price', 0)

    def has_feature(self, feature_name):
        if not feature_name:
            return False
        feature_name = feature_name.strip().lower()
        return any(f.lower() == feature_name for f in self.plan_features)

    @property
    def grace_end_date(self):
        if not self.end_date:
            return None
        from django.utils import timezone
        return self.end_date + timezone.timedelta(days=self.grace_days)

    @property
    def in_grace_period(self):
        if self.status not in [self.Status.EXPIRED, self.Status.SUSPENDED]:
            return False
        grace_end = self.grace_end_date
        if not grace_end:
            return False
        from django.utils import timezone
        return timezone.now() <= grace_end


class BillingTransaction(BaseTenantModel):
    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        SUCCESS = 'SUCCESS', 'Success'
        FAILED = 'FAILED', 'Failed'

    subscription = models.ForeignKey(
        Subscription,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='billing_transactions',
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    payment_gateway = models.CharField(max_length=20)
    reference_id = models.CharField(max_length=255)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(fields=['reference_id', 'institute'], name='unique_billing_ref_per_institute'),
        ]

    def __str__(self):
        return f"{self.institute.name} - {self.reference_id} - {self.get_status_display()}"


class BillingOrderIntent(BaseTenantModel):
    """
    Canonical source of truth for a SaaS billing checkout attempt.

    Stores the payable amount (after coupon), plan/subscription linkage, and Razorpay order id.
    Webhook processing MUST validate against this record.
    """

    class Status(models.TextChoices):
        CREATED = "CREATED", "Created"
        ORDER_CREATED = "ORDER_CREATED", "Razorpay Order Created"
        PAID = "PAID", "Paid"
        FAILED = "FAILED", "Failed"
        EXPIRED = "EXPIRED", "Expired"

    subscription = models.ForeignKey(
        Subscription,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="billing_intents",
    )
    plan_name = models.CharField(max_length=20, choices=Subscription.PlanName.choices)
    currency = models.CharField(max_length=10, default="INR")

    base_amount = models.DecimalField(max_digits=12, decimal_places=2)
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    payable_amount = models.DecimalField(max_digits=12, decimal_places=2)

    promo_redemption = models.ForeignKey(
        "promotions.PromoRedemption",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="billing_intents",
    )
    promo_code = models.CharField(max_length=32, blank=True, default="")

    razorpay_order_id = models.CharField(max_length=100, blank=True, default="", db_index=True)
    razorpay_payment_id = models.CharField(max_length=100, blank=True, default="", db_index=True)

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.CREATED)
    failure_reason = models.TextField(blank=True, default="")

    expires_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["razorpay_order_id", "institute"],
                condition=~Q(razorpay_order_id=""),
                name="unique_intent_order_id_per_institute",
            ),
        ]

    def __str__(self):
        return f"{self.institute_id}:{self.plan_name}:{self.status}"


class BillingWebhookEvent(BaseTenantModel):
    """
    Idempotency + replay protection for SaaS billing webhooks.
    """
    provider = models.CharField(max_length=50, default="razorpay")
    event_key = models.CharField(max_length=128)
    razorpay_order_id = models.CharField(max_length=100, blank=True, default="")
    razorpay_payment_id = models.CharField(max_length=100, blank=True, default="")
    signature = models.CharField(max_length=255, blank=True, default="")
    payload = models.JSONField(default=dict, blank=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["institute", "provider", "event_key"],
                name="unique_billing_webhook_event_per_institute",
            ),
        ]

    def __str__(self):
        return f"{self.provider}:{self.event_key}"


class BillingEventLedger(BaseTenantModel):
    """
    Immutable append-only billing event log (enterprise ledger).
    """

    class EventType(models.TextChoices):
        ORDER_CREATED = "ORDER_CREATED", "Order Created"
        PAYMENT_CAPTURED = "PAYMENT_CAPTURED", "Payment Captured"
        PAYMENT_FAILED = "PAYMENT_FAILED", "Payment Failed"
        COUPON_APPLIED = "COUPON_APPLIED", "Coupon Applied"
        COUPON_REDEEMED = "COUPON_REDEEMED", "Coupon Redeemed"
        SUBSCRIPTION_ACTIVATED = "SUBSCRIPTION_ACTIVATED", "Subscription Activated"
        SUBSCRIPTION_SUSPENDED = "SUBSCRIPTION_SUSPENDED", "Subscription Suspended"
        INVOICE_GENERATED = "INVOICE_GENERATED", "Invoice Generated"
        REFUND_CREATED = "REFUND_CREATED", "Refund Created"

    event_type = models.CharField(max_length=50, choices=EventType.choices)
    intent = models.ForeignKey(BillingOrderIntent, on_delete=models.SET_NULL, null=True, blank=True, related_name="ledger_events")
    subscription = models.ForeignKey(Subscription, on_delete=models.SET_NULL, null=True, blank=True, related_name="ledger_events")
    billing_tx = models.ForeignKey(BillingTransaction, on_delete=models.SET_NULL, null=True, blank=True, related_name="ledger_events")

    amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=10, default="INR")
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.event_type


class PaymentGatewayConfig(models.Model):
    GATEWAY_CHOICES = [
        ("razorpay", "Razorpay"),
    ]

    MODE_LIVE = "live"
    MODE_TEST = "test"
    MODE_CHOICES = [
        (MODE_LIVE, "Live"),
        (MODE_TEST, "Test"),
    ]

    # Optional institute scope for future tenant-level gateway configs.
    # Null means global (current behavior).
    institute = models.ForeignKey(
        Institute,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='payment_gateway_configs',
    )
    gateway_name = models.CharField(max_length=50, choices=GATEWAY_CHOICES)
    # mode distinguishes live vs test credentials for the same gateway+institute.
    mode = models.CharField(max_length=10, choices=MODE_CHOICES, default=MODE_LIVE)
    key_id = models.CharField(max_length=255)
    key_secret = encrypt(models.CharField(max_length=255))
    webhook_secret = encrypt(models.CharField(max_length=255))
    is_active = models.BooleanField(default=True)
    # active_mode tracks which mode is currently serving live traffic.
    # Only meaningful on the global (institute=None) config.
    active_mode = models.CharField(max_length=10, choices=MODE_CHOICES, default=MODE_LIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']
        constraints = [
            models.UniqueConstraint(
                fields=['gateway_name', 'mode'],
                condition=Q(is_active=True, institute__isnull=True),
                name='unique_active_global_gateway_per_name_mode',
            ),
        ]

    def __str__(self):
        scope = self.institute.name if self.institute else "Global"
        return f"{self.get_gateway_name_display()} ({scope} / {self.get_mode_display()})"
