from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView
from .auth import CustomTokenView
from .views import StudentViewSet, FeeReceiptViewSet
from .health_views import superadmin_health
from .payment_views import payment_webhook, create_order

router = DefaultRouter()
router.register(r'students', StudentViewSet, basename='student')
router.register(r'fees', FeeReceiptViewSet, basename='fee')

urlpatterns = [
    path('', include(router.urls)),
    path('health/', superadmin_health, name='api_health'),
    path('payment/create-order/', create_order, name='payment_create_order'),
    path('payment/webhook/', payment_webhook, name='payment_webhook'),
    path('token/', CustomTokenView.as_view(), name='token_obtain_pair'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
]
