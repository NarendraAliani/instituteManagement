from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView
from .auth import CustomTokenView
from .views import StudentViewSet, FeeReceiptViewSet
from .health_views import superadmin_health
from .docs_views import api_documentation
from .payment_views import payment_webhook, create_order, get_payment_audit_log, test_razorpay_credentials
from .promo_views import validate_coupon, apply_coupon
from .promo_admin_views import coupon_analytics
from .promo_track_views import track_coupon_event

router = DefaultRouter()
router.register(r'students', StudentViewSet, basename='student')
router.register(r'fees', FeeReceiptViewSet, basename='fee')

urlpatterns = [
    path('docs/', api_documentation, name='api_documentation'),
    path('', include(router.urls)),
    path('health/', superadmin_health, name='api_health'),
    path('payment/create-order/', create_order, name='payment_create_order'),
    path('payment/webhook/', payment_webhook, name='payment_webhook'),
    path('payment/test-credentials/', test_razorpay_credentials, name='payment_test_credentials'),
    path('finance/audit-log/<str:payment_id>/', get_payment_audit_log, name='api_payment_audit_log'),
    path('billing/coupons/validate/', validate_coupon, name='coupon_validate'),
    path('billing/coupons/apply/', apply_coupon, name='coupon_apply'),
    path('billing/coupons/analytics/', coupon_analytics, name='coupon_analytics'),
    path('billing/coupons/track/', track_coupon_event, name='coupon_track'),
    path('token/', CustomTokenView.as_view(), name='token_obtain_pair'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
]
