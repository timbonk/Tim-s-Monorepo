from django.urls import path
from .views import (
    template_list,
    template_attach_list,
    template_detail,
    template_create,
    template_update,
    template_versions,
    template_publish,
    template_delete,
    test_action,
)

urlpatterns = [
    path('template_list', template_list, name='action_template_list'),
    path('template_attach_list', template_attach_list, name='action_template_attach_list'),
    path('template_detail', template_detail, name='action_template_detail'),
    path('template_create', template_create, name='action_template_create'),
    path('template_update', template_update, name='action_template_update'),
    path('template_versions', template_versions, name='action_template_versions'),
    path('template_publish', template_publish, name='action_template_publish'),
    path('template_delete', template_delete, name='action_template_delete'),
    path('test', test_action, name='test_action'),
]
