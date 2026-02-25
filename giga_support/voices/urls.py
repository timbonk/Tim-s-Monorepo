from django.urls import path
from . import views

urlpatterns = [
    # Public endpoints (no authentication required)
    path('', views.get_voices, name='get_voices'),
]