from django.urls import path
from notifications import views

urlpatterns = [
    path('', views.get_notifications, name='get_notifications'),
    path('<str:notification_id>/mark_as_read', views.mark_as_read, name='mark_as_read'),
    path('mark_all_as_read', views.mark_all_as_read, name='mark_all_as_read'),
    path('<str:notification_id>/dismiss', views.dismiss_notification, name='dismiss_notification'),
    path('unread_count', views.get_unread_count, name='get_unread_count'),
]