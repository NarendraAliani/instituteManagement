from django.contrib import admin
from django.db.models import Sum
from django.utils import timezone
from .models import Institute, Subscription, BillingTransaction, PaymentGatewayConfig

admin.site.register(Institute)


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ('institute', 'plan_name', 'status', 'is_active', 'grace_days', 'start_date', 'end_date', 'payment_reference')
    list_filter = ('status', 'plan_name', 'is_active', 'payment_gateway')
    search_fields = ('institute__name', 'payment_reference')


@admin.register(BillingTransaction)
class BillingTransactionAdmin(admin.ModelAdmin):
    list_display = ('institute', 'subscription', 'amount', 'status', 'payment_gateway', 'reference_id', 'created_at')
    list_filter = ('status', 'payment_gateway', 'created_at')
    search_fields = ('institute__name', 'reference_id', 'subscription__payment_reference')
    date_hierarchy = 'created_at'
    ordering = ('-created_at',)

    def changelist_view(self, request, extra_context=None):
        extra_context = extra_context or {}
        qs = BillingTransaction.all_objects
        today = timezone.now().date()
        month_start = today.replace(day=1)
        extra_context['revenue_total'] = qs.filter(status=BillingTransaction.Status.SUCCESS).aggregate(
            total=Sum('amount')
        )['total'] or 0
        extra_context['revenue_this_month'] = qs.filter(
            status=BillingTransaction.Status.SUCCESS,
            created_at__date__gte=month_start,
        ).aggregate(total=Sum('amount'))['total'] or 0
        return super().changelist_view(request, extra_context=extra_context)


@admin.register(PaymentGatewayConfig)
class PaymentGatewayConfigAdmin(admin.ModelAdmin):
    list_display = ('gateway_name', 'institute', 'key_id', 'masked_secret', 'is_active', 'updated_at')
    list_filter = ('gateway_name', 'is_active')
    search_fields = ('key_id', 'institute__name')

    def masked_secret(self, obj):
        if not obj.key_secret:
            return "-"
        if len(obj.key_secret) <= 6:
            return "***"
        return f"{obj.key_secret[:3]}***{obj.key_secret[-3:]}"
    masked_secret.short_description = "Key Secret"
