from django.urls import path

from . import views

urlpatterns = [
    path('', views.list_secrets, name='list_secrets'),
    path('create', views.create_secret, name='create_secret'),
    path('<str:secret_id>/', views.get_secret, name='get_secret'),
    path('<str:secret_id>/rotate', views.rotate_secret, name='rotate_secret'),
    path('<str:secret_id>/disable', views.disable_secret, name='disable_secret'),
    path('<str:secret_id>/enable', views.enable_secret, name='enable_secret'),
    path('<str:secret_id>/audit_logs', views.get_audit_logs, name='get_audit_logs'),
    # Internal endpoints (for agents service)
    path('internal/resolve_all', views.resolve_all_secrets, name='resolve_all_secrets'),
]
