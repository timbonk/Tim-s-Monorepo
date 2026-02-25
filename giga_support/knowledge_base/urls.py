from django.urls import path
from knowledge_base.views import (
    get_all_knowledge_bases,
    create_knowledge_base,
    update_knowledge_base,
    delete_knowledge_base,
    get_upload_url,
    notify_upload_complete,
    get_latest_task_status,
    get_documents,
    update_document,
    get_document_versions,
    delete_knowledge_base_documents,
    list_url_configs,
    create_url_configs,
    update_url_config,
    delete_url_config,
    get_all_url_configs
)

urlpatterns = [
    path('get_all', get_all_knowledge_bases, name='get_all_knowledge_bases'),
    path('update', update_knowledge_base, name='update_knowledge_base'),
    path('create', create_knowledge_base, name='create_knowledge_base'),
    path('delete', delete_knowledge_base, name='delete_knowledge_base'),
    path('get_upload_url', get_upload_url, name='get_upload_url'),
    path('notify_upload_complete', notify_upload_complete, name='notify_upload_complete'),
    path('task_status/get', get_latest_task_status, name='get_latest_task_status'),
    path('documents/get', get_documents, name='get_documents'),
    path('documents/update', update_document, name='update_document'),
    path('documents/versions/get', get_document_versions, name='get_document_versions'),
    path('documents/delete', delete_knowledge_base_documents, name='delete_knowledge_base_documents'),
    # New granular URL config endpoints
    path('url_configs', list_url_configs, name='list_url_configs'),  # GET with ?knowledge_base_id=
    path('url_configs/create', create_url_configs, name='create_url_configs'),  # POST
    path('url_configs/<int:url_config_id>', update_url_config, name='update_url_config'),  # PATCH
    path('url_configs/<int:url_config_id>/delete', delete_url_config, name='delete_url_config'),  # DELETE
    path('url_configs/all', get_all_url_configs, name='get_all_url_configs'),  # GET (internal, for jobs)
]
