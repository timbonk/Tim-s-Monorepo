from django.urls import path
from . import views

urlpatterns = [
    path("rotate", views.rotate_key, name="rotate_bootstrap_key"),
]
