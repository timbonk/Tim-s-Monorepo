from django.urls import path
from .views import get_all_webhook_configs_no_auth

urlpatterns = [
    path('get_all_webhook_configs', get_all_webhook_configs_no_auth, name='get_all_webhook_configs'),
]