from django.urls import path
from .views import (
    get_all, create, update, delete, archive, unarchive,
    backfill,
    submit_feedback, get_calibration_context, get_feedback_by_ticket
)

urlpatterns = [
    path('get_all', get_all, name='get_all'),
    path('create', create, name='create'),
    path('update', update, name='update'),
    path('delete', delete, name='delete'),
    path('archive', archive, name='archive'),
    path('unarchive', unarchive, name='unarchive'),
    path('backfill', backfill, name='backfill'),
    path('feedback/submit', submit_feedback, name='submit_feedback'),
    path('feedback/calibration_context', get_calibration_context, name='get_calibration_context'),
    path('feedback/by_ticket', get_feedback_by_ticket, name='get_feedback_by_ticket'),
] 