from django.urls import path
from .views import get_all, create, update, delete, get_attributes, auto_assign, get_qa_dashboard_view, get_qa_metrics

urlpatterns = [
    path('get_all', get_all, name='get_all'),
    path('create', create, name='create'),
    path('update', update, name='update'),
    path('delete', delete, name='delete'),
    path('get_attributes', get_attributes, name='get_attributes'),
    path('auto_assign', auto_assign, name='auto_assign'),
    path('get_qa_dashboard_view', get_qa_dashboard_view, name='get_qa_dashboard_view'),
    path('get_qa_metrics', get_qa_metrics, name='get_qa_metrics'),
] 