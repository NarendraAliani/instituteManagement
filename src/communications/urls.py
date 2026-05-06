from django.urls import path
from .views import CommunicationDashboardView

app_name = 'communications'

urlpatterns = [
    path('', CommunicationDashboardView.as_view(), name='dashboard'),
]
