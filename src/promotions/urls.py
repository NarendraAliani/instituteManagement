from django.urls import path

from .views import PromoDashboardView, PromoOfferCreateView, PromoCodeBulkGenerateView

urlpatterns = [
    path("promotions.html", PromoDashboardView.as_view(), name="promo_dashboard"),
    path("promotions/offers/new/", PromoOfferCreateView.as_view(), name="promo_offer_create"),
    path("promotions/offers/<uuid:offer_id>/bulk-generate/", PromoCodeBulkGenerateView.as_view(), name="promo_bulk_generate"),
]

