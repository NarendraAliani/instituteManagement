from django.urls import path
from .views import (
    home_view, signup_view, demo_login_view, trial_expired_view,
    lead_list_view, toggle_lead_status, update_lead_status, update_demo_status,
    faq_view, demo_request_view, 
    privacy_policy_view, terms_of_service_view, cookie_policy_view
)

app_name = 'public'

urlpatterns = [
    path('', home_view, name='home'),
    path('signup/', signup_view, name='signup'),
    path('demo-login/', demo_login_view, name='demo_login'),
    path('faq/', faq_view, name='faq'),
    path('privacy/', privacy_policy_view, name='privacy'),
    path('terms/', terms_of_service_view, name='terms'),
    path('cookies/', cookie_policy_view, name='cookies'),
    path('trial-expired/', trial_expired_view, name='trial_expired'),
    path('demo-request/', demo_request_view, name='demo_request'),
    path('enquiries/', lead_list_view, name='enquiries'),
    path('enquiries/status/<int:pk>/<str:status>/', update_lead_status, name='update_lead_status'),
    path('enquiries/demo/status/<int:pk>/<str:status>/', update_demo_status, name='update_demo_status'),
    path('enquiries/toggle/<int:pk>/', toggle_lead_status, name='toggle_lead_status'),
]
