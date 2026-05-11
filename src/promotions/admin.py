from django.contrib import admin

from .models import PromoAuditLog, PromoCampaign, PromoCode, PromoOffer, PromoRedemption


@admin.register(PromoCampaign)
class PromoCampaignAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active", "starts_at", "ends_at", "created_at")
    search_fields = ("name",)


@admin.register(PromoOffer)
class PromoOfferAdmin(admin.ModelAdmin):
    list_display = ("name", "discount_type", "is_active", "starts_at", "ends_at", "first_purchase_only", "upgrade_only")
    search_fields = ("name",)
    list_filter = ("discount_type", "is_active", "first_purchase_only", "upgrade_only")


@admin.register(PromoCode)
class PromoCodeAdmin(admin.ModelAdmin):
    list_display = ("code", "offer", "is_active", "max_redemptions", "created_at")
    search_fields = ("code", "offer__name")
    list_filter = ("is_active",)


@admin.register(PromoRedemption)
class PromoRedemptionAdmin(admin.ModelAdmin):
    list_display = ("institute", "promo_code", "status", "plan_name", "amount_before", "discount_amount", "amount_after", "created_at")
    search_fields = ("institute__name", "promo_code__code")
    list_filter = ("status", "plan_name")


@admin.register(PromoAuditLog)
class PromoAuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "event", "promo_code", "institute", "actor_user")
    search_fields = ("promo_code", "event", "institute__name")
    list_filter = ("event",)

