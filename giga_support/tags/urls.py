from django.urls import path
from .views import (
    get_all,
    update,
    delete,
    create,
    get_all_tags,
)
from .intent_views import (
    get_all as intents_get_all,
    create as intents_create,
    update as intents_update,
    delete as intents_delete,
    get_all_intents,
)

urlpatterns = [
    path('get_all', get_all, name='get_all'),
    path('get_all_tags', get_all_tags, name='get_all_tags'),
    path('create', create, name='create'),
    path('update', update, name='update'),
    path('delete', delete, name='delete'),
    path('intents/get_all', intents_get_all, name='intents_get_all'),
    path('intents/get_all_intents', get_all_intents, name='get_all_intents'),
    path('intents/create', intents_create, name='intents_create'),
    path('intents/update', intents_update, name='intents_update'),
    path('intents/delete', intents_delete, name='intents_delete'),
]