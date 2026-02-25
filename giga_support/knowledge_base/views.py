import json
import traceback
import uuid

import requests
from django.core.exceptions import ObjectDoesNotExist
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from accounts.permissions import HasValidTeamAccess
from auth.utils import auth, get_user_org_info
from clients.elastic import elastic_client
from clients.jobs import jobs_client
from knowledge_base.s3_utils import generate_presigned_url
from knowledge_base.types import (
    KnowledgeBaseDocumentFilter,
    KnowledgeBaseSortFields,
    TaskStatus,
)
from logger import Backend
from services.kb_service import KnowledgeBaseService
from tasks.models import Task
from shared.utils.audit import get_audit_metadata
from shared.utils.vault import get_secret

from .models import KnowledgeBase, UrlConfig
from .serializers import KBDocumentAuditLogSerializer, UrlConfigSerializer, UrlConfigWriteSerializer

JOBS_BACKEND_URL = get_secret("JOBS_URL")


@api_view(['GET'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def get_all_knowledge_bases(request):
    user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if user_org_info.get('error'):
        return Response({"error": "User not found"}, status=400)
    
    # Get KBs for the organization (optionally scoped by team)
    org_id = user_org_info['org_id']
    resolved_team = getattr(request, 'resolved_team', None)
    if resolved_team:
        kb_dicts = KnowledgeBaseService.get_all(org_id=org_id, team_id=str(resolved_team.id))
        return Response(kb_dicts, status=200)
    kb_dicts = KnowledgeBaseService.get_all(org_id=org_id)
    return Response(kb_dicts, status=200)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def create_knowledge_base(request):
    user_org_info = get_user_org_info(request.propelauth_user)
    if user_org_info.get('error'):
        return Response({"error": "User not found"}, status=400)
    
    if not user_org_info.get('is_write_access', False):
        # Intentionally masking the error in response
        Backend.error("Invalid role")
        return Response({"error": "Invalid"}, status=400)
    
    try:
        kb_data = KnowledgeBaseService.create_knowledge_base(
            name=request.data['name'],
            description=request.data['description'],
            org_id=user_org_info['org_id'],
            user_id=user_org_info['user_id'],
            team_id=request.data.get('team_id'),
        )
        return Response(kb_data, status=200)
    except Exception as e:
        return Response({"error": str(e)}, status=400)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def update_knowledge_base(request):
    user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if user_org_info.get('error'):
        return Response({"error": "User not found"}, status=400)
    
    if not user_org_info.get('is_write_access', False):
        # Intentionally masking the error in response
        Backend.error("Invalid role")
        return Response({"error": "Invalid"}, status=400)

    org_id = user_org_info['org_id']
    
    # Get the knowledge base
    resolved_team = getattr(request, 'resolved_team', None)
    kb_filters = { 'id': request.data['id'], 'org_id': org_id }
    if resolved_team:
        kb_filters['team_id'] = str(resolved_team.id)
    knowledge_base = KnowledgeBase.objects.get(**kb_filters)
    if not knowledge_base:
        return Response({"error": "Knowledge base not found"}, status=400)
    
    # Update the knowledge base with all fields from request.data
    KnowledgeBaseService.update(knowledge_base_id=request.data['id'], org_id=org_id, data=request.data)
    return Response({"message": "Knowledge base updated"}, status=200)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def delete_knowledge_base(request):
    user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if user_org_info.get('error'):
        return Response({"error": "User not found"}, status=400)

    if not user_org_info.get('is_write_access', False):
        # Intentionally masking the error in response
        Backend.error("Invalid role")
        return Response({"error": "Invalid"}, status=400)

    try:
        # Verify and delete in service using team_id to prevent cross-team deletion
        resolved_team = getattr(request, 'resolved_team', None)
        KnowledgeBaseService.delete_knowledge_base(
            knowledge_base_id=request.data['id'],
            org_id=user_org_info['org_id'],
            team_id=str(resolved_team.id) if resolved_team else None,
        )
        return Response({"message": "Knowledge base deleted"}, status=200)
    except ObjectDoesNotExist as e:
        return Response({"error": str(e)}, status=404)
    except Exception as e:
        return Response({"error": str(e)}, status=400)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def get_upload_url(request):
    """
    Generate a pre-signed URL for uploading a JSONL file to S3.
    The file will be uploaded to the gigaml-kb-data bucket.
    Maximum file size is 100MB.
    """
    try:
        user_org_info = get_user_org_info(request.propelauth_user)
        if user_org_info.get('error'):
            return Response({"error": "User not found"}, status=400)
        
        if not user_org_info.get('is_write_access', False):
            # Intentionally masking the error in response
            Backend.error("Invalid role")
            return Response({"error": "Invalid"}, status=400)

        data = json.loads(request.body)
        
        org_id = user_org_info['org_id']
        knowledge_base_id = data.get('knowledge_base_id')
        
        # Generate a unique filename with JSONL extension
        file_name = f"{org_id}_{knowledge_base_id}_{str(uuid.uuid4())}.jsonl"
        
        # Generate pre-signed URL with content type validation
        presigned_data = generate_presigned_url(
            file_name=file_name,
            content_type='application/jsonl',
            max_file_size=100 * 1024 * 1024  # 100MB
        )
        
        return Response({
            "url": presigned_data['url'],
            "fields": presigned_data['fields'],
            "file_name": file_name
        }, status=200)
    except Exception as e:
        Backend.error(f"Error generating upload URL: {str(e)}")
        return Response({"error": str(e)}, status=500)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def notify_upload_complete(request):
    """Upload to s3 is complete from the frontend"""
    try:
        user_org_info = get_user_org_info(request.propelauth_user)
        if user_org_info.get('error'):
            return Response({"error": "User not found"}, status=400)
        
        org_id = user_org_info['org_id']
        knowledge_base_id = request.data.get('knowledge_base_id')

        try:
            knowledge_base = KnowledgeBase.objects.get(id=knowledge_base_id, org_id=org_id)
        except KnowledgeBase.DoesNotExist:
            Backend.error(f"Knowledge base not found: {knowledge_base_id}")
            return Response({"error": "Knowledge base not found"}, status=400)
        
        file_name = request.data.get('file_name')

        print(f"Starting ingestion for knowledge base: {knowledge_base_id} with file name: {file_name}")
        response = requests.post(f"{JOBS_BACKEND_URL}/ingest", json={
            "index": elastic_client.get_kb_index(org_id),
            "knowledge_base_id": str(knowledge_base_id),
            "file_name": file_name
        }, headers={
            "Authorization": f"Bearer {get_secret('JOBS_API_TOKEN')}"
        })

        if response.status_code != 200:
            Backend.error(f"Failed to start ingestion, response: {response.json()}")
            return Response({"error": "Failed to start ingestion"}, status=500)

        #create a task to keep track of the ingestion
        task = Task.objects.create(
            org_id=org_id,
            user_id=user_org_info['user_id'],
            status=TaskStatus.PROCESSING,
            external_job_id=response.json().get("job_id")
        )
        knowledge_base.tasks.add(task)
        knowledge_base.save()

        return Response(status=200)
    except Exception as e:
        Backend.error(f"Error notifying upload complete: {str(e)}")
        return Response({"error": str(e)}, status=500)
    
@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def get_latest_task_status(request):
    try:
        user_org_info = get_user_org_info(request.propelauth_user)
        if user_org_info.get('error'):
            return Response({"error": "User not found"}, status=400)

        org_id = user_org_info['org_id']
        knowledge_base_id = request.data.get('knowledge_base_id')

        # Get knowledge base
        knowledge_base = KnowledgeBase.objects.get(id=knowledge_base_id, org_id=org_id)


        # If knowledge base is not found or has no tasks, return NOT_FOUND
        if not knowledge_base or not knowledge_base.tasks.exists():
            not_found_response: dict = {"created_at": 0, "updated_at": 0, "status": TaskStatus.NOT_FOUND}
            return Response(not_found_response, status=200)

        # Get the most recent task
        task: Task = knowledge_base.most_recent_task

        # If all tasks are finished, return most recent task
        # NOTE: This will change when we display all tasks in the frontend
        if not knowledge_base.is_any_task_unfinished:
            print(f"All tasks are finished for knowledge base: {knowledge_base_id}")
            return Response({
                "status": task.status,
                "created_at": int(task.created_at.timestamp() * 1000),
                "updated_at": int(task.updated_at.timestamp() * 1000)
            }, status=200)

        # If task is unfinished, get job status from jobs backend
        task_status, message, summary = jobs_client.get_job_status(task.external_job_id)
        task.status = task_status

        if task_status in [TaskStatus.FAILED, TaskStatus.NOT_FOUND]:
            task.failure_message = message

        print(f"Job status is: {task_status}")

        # Update the task
        task.save()

        result_data: dict = {
            "created_at": int(task.created_at.timestamp() * 1000),
            "updated_at": int(task.updated_at.timestamp() * 1000),
            "status": task_status,
        }
        return Response(result_data, status=200)

    except KnowledgeBase.DoesNotExist:
        Backend.error(f"Knowledge base not found: {knowledge_base_id}")
        return Response({"error": "Knowledge base not found"}, status=400)

    except Exception as e:
        Backend.error(f"Error setting ingestion status: {str(e)}, {traceback.format_exc()}")
        return Response({"error": str(e)}, status=500)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def get_documents(request):
    try:
        user_org_info = get_user_org_info(request.propelauth_user)
        if user_org_info.get('error'):
            return Response({"error": "User not found"}, status=400)
        
        org_id = user_org_info['org_id']
        data: dict = json.loads(request.body)
        knowledge_base_id = data.get('knowledge_base_id')
        filter_data = request.data.get('filter', {})

        # Convert the filter dict to a KnowledgeBaseDocumentFilter object
        sort_field = filter_data.get('sort_field', KnowledgeBaseSortFields.UPDATED_AT.value)
        sort_field_mapping = {
            'title': KnowledgeBaseSortFields.TITLE.value,
            'source': KnowledgeBaseSortFields.SOURCE.value,
            'updated_at': KnowledgeBaseSortFields.UPDATED_AT.value,
            'created_at': KnowledgeBaseSortFields.CREATED_AT.value
        }

        # Set filters with model defaults as fallback
        filters = KnowledgeBaseDocumentFilter(
            page=filter_data.get('page', KnowledgeBaseDocumentFilter.model_fields['page'].default),
            items_per_page=filter_data.get('items_per_page', KnowledgeBaseDocumentFilter.model_fields['items_per_page'].default),
            sort_by=sort_field_mapping.get(sort_field, KnowledgeBaseSortFields.UPDATED_AT.value),
            sort_order=filter_data.get('sort_direction', KnowledgeBaseDocumentFilter.model_fields['sort_order'].default),
            search_term=filter_data.get('search_term', KnowledgeBaseDocumentFilter.model_fields['search_term'].default)
        )

        # print(f"Knowledge base id is: {knowledge_base_id}")

        response = KnowledgeBaseService.fetch_documents(org_id, knowledge_base_id, filters)

        return Response({
            "documents": [doc.model_dump() for doc in response.documents],
            "pagination": response.pagination.model_dump()
        }, status=200)
    except Exception as e:
        Backend.error(f"Error getting docs: {str(e)}, {traceback.format_exc()}")
        return Response({"error": str(e)}, status=500)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def update_document(request):
    user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if user_org_info.get('error'):
        return Response({"error": "User not found"}, status=400)

    if not user_org_info.get('is_write_access', False):
        Backend.error("Invalid role")
        return Response({"error": "Invalid"}, status=400)

    knowledge_base_id = request.data.get('knowledge_base_id')
    document_data = request.data.get('document', {})
    if not isinstance(document_data, dict):
        return Response({"error": "document must be an object"}, status=400)
    document_id = document_data.get('id') or request.data.get('document_id')

    if not knowledge_base_id:
        return Response({"error": "knowledge_base_id is required"}, status=400)
    if not document_id:
        return Response({"error": "document id is required"}, status=400)

    try:
        resolved_team = getattr(request, 'resolved_team', None)
        updated_document = KnowledgeBaseService.update_knowledge_base_document(
            knowledge_base_id=knowledge_base_id,
            org_id=user_org_info['org_id'],
            document_id=document_id,
            updates=document_data,
            performed_by_id=user_org_info['user_id'],
            performed_by_name=user_org_info.get('user_name', ''),
            metadata=get_audit_metadata(request),
            team_id=str(resolved_team.id) if resolved_team else None,
        )
        return Response({"document": updated_document.model_dump()}, status=200)
    except ObjectDoesNotExist as e:
        return Response({"error": str(e)}, status=404)
    except (TypeError, ValueError) as e:
        return Response({"error": str(e)}, status=400)
    except Exception as e:
        Backend.error(f"Error updating KB document: {str(e)}, {traceback.format_exc()}")
        return Response({"error": str(e)}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def get_document_versions(request):
    user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if user_org_info.get('error'):
        return Response({"error": "User not found"}, status=400)

    knowledge_base_id = request.data.get('knowledge_base_id')
    document_id = request.data.get('document_id')
    if not knowledge_base_id:
        return Response({"error": "knowledge_base_id is required"}, status=400)
    if not document_id:
        return Response({"error": "document_id is required"}, status=400)

    try:
        page = int(request.data.get('page', 1))
        items_per_page = int(request.data.get('items_per_page', 20))
        resolved_team = getattr(request, 'resolved_team', None)
        version_payload = KnowledgeBaseService.get_document_versions(
            knowledge_base_id=knowledge_base_id,
            org_id=user_org_info['org_id'],
            document_id=document_id,
            page=page,
            items_per_page=items_per_page,
            team_id=str(resolved_team.id) if resolved_team else None,
        )
        serializer = KBDocumentAuditLogSerializer(version_payload["versions"], many=True)
        return Response(
            {
                "versions": serializer.data,
                "pagination": version_payload["pagination"],
            },
            status=200,
        )
    except ObjectDoesNotExist as e:
        return Response({"error": str(e)}, status=404)
    except ValueError as e:
        return Response({"error": str(e)}, status=400)
    except Exception as e:
        Backend.error(f"Error getting KB document versions: {str(e)}, {traceback.format_exc()}")
        return Response({"error": str(e)}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def delete_knowledge_base_documents(request):
    user_org_info = get_user_org_info(request.propelauth_user)
    if user_org_info.get('error'):
        return Response({"error": "User not found"}, status=400)

    if not user_org_info.get('is_write_access', False):
        # Intentionally masking the error in response
        Backend.error("Invalid role")
        return Response({"error": "Invalid"}, status=400)

    try:
        resolved_team = getattr(request, 'resolved_team', None)
        knowledge_base_id = request.data.get('knowledge_base_id')
        if not knowledge_base_id:
            return Response({"error": "knowledge_base_id is required"}, status=400)
        document_ids = request.data.get('document_ids')
        if document_ids is None:
            return Response({"error": "document_ids is required"}, status=400)
        if not isinstance(document_ids, list):
            return Response({"error": "document_ids must be a list"}, status=400)

        delete_result = KnowledgeBaseService.delete_knowledge_base_documents(
            knowledge_base_id=knowledge_base_id,
            org_id=user_org_info['org_id'],
            document_ids=document_ids,
            performed_by_id=user_org_info['user_id'],
            performed_by_name=user_org_info.get('user_name', ''),
            metadata=get_audit_metadata(request),
            team_id=str(resolved_team.id) if resolved_team else None,
        )
        return Response(
            {
                "message": "Knowledge base documents deleted",
                "deleted_count": delete_result["deleted_count"],
                "deleted_document_ids": delete_result["deleted_document_ids"],
            },
            status=200,
        )
    except ObjectDoesNotExist as e:
        return Response({"error": str(e)}, status=404)
    except Exception as e:
        return Response({"error": str(e)}, status=400)

@api_view(['GET'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def list_url_configs(request):
    """
    GET /url_configs?knowledge_base_id={kb_id}
    Returns all UrlConfig objects for a knowledge base.
    """
    try:
        user_org_info = get_user_org_info(request.propelauth_user)
        if user_org_info.get('error'):
            return Response({"error": "User not found"}, status=400)
        
        org_id = user_org_info['org_id']
        knowledge_base_id = request.query_params.get('knowledge_base_id')
        
        if not knowledge_base_id:
            return Response({"error": "knowledge_base_id is required"}, status=400)
        
        resolved_team = getattr(request, 'resolved_team', None)

        # Get knowledge base with team filter
        kb_filters = {'id': knowledge_base_id, 'org_id': org_id}
        if resolved_team:
            kb_filters['team_id'] = str(resolved_team.id)
        knowledge_base = KnowledgeBase.objects.get(**kb_filters)
        
        # Get all URL configs for this KB
        url_configs = UrlConfig.objects.filter(knowledge_base=knowledge_base)
        serializer = UrlConfigSerializer(url_configs, many=True)
        
        return Response(serializer.data, status=200)

    except KnowledgeBase.DoesNotExist:
        return Response({"error": "Knowledge base not found"}, status=404)
    except Exception as e:
        Backend.error(f"Error listing URL configs: {str(e)}")
        return Response({"error": str(e)}, status=500)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def create_url_configs(request):
    """
    POST /url_configs
    Body: {knowledge_base_id, urls: [{url, frequency, crawl_options}, ...]}
    Creates one or multiple UrlConfig objects.
    """
    try:
        user_org_info = get_user_org_info(request.propelauth_user)
        if user_org_info.get('error'):
            return Response({"error": "User not found"}, status=400)
        
        if not user_org_info.get('is_write_access', False):
            return Response({"error": "User not found"}, status=400)
        
        org_id = user_org_info['org_id']
        knowledge_base_id = request.data.get('knowledge_base_id')
        urls = request.data.get('urls', [])
        
        if not knowledge_base_id:
            return Response({"error": "knowledge_base_id is required"}, status=400)
        
        if not urls:
            return Response({"error": "At least one URL is required"}, status=400)
        
        resolved_team = getattr(request, 'resolved_team', None)

        # Get knowledge base with team filter
        kb_filters = {'id': knowledge_base_id, 'org_id': org_id}
        if resolved_team:
            kb_filters['team_id'] = str(resolved_team.id)
        knowledge_base = KnowledgeBase.objects.get(**kb_filters)
        
        # Create URL configs
        created_configs = []
        for url_data in urls:
            serializer = UrlConfigWriteSerializer(data=url_data)
            if serializer.is_valid():
                url_config = serializer.save(knowledge_base=knowledge_base)
                created_configs.append(url_config)
            else:
                return Response(serializer.errors, status=400)
        
        # Return created configs
        response_serializer = UrlConfigSerializer(created_configs, many=True)
        return Response(response_serializer.data, status=201)

    except KnowledgeBase.DoesNotExist:
        return Response({"error": "Knowledge base not found"}, status=404)
    except Exception as e:
        Backend.error(f"Error creating URL configs: {str(e)}")
        return Response({"error": str(e)}, status=500)

@api_view(['PATCH'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def update_url_config(request, url_config_id):
    """
    PATCH /url_configs/{url_config_id}
    Body: {url?, frequency?, crawl_options?}
    Updates a single UrlConfig.
    """
    try:
        user_org_info = get_user_org_info(request.propelauth_user)
        if user_org_info.get('error'):
            return Response({"error": "User not found"}, status=400)
        
        if not user_org_info.get('is_write_access', False):
            return Response({"error": "User not found"}, status=400)
        
        org_id = user_org_info['org_id']
        resolved_team = getattr(request, 'resolved_team', None)
        
        # Get URL config and verify access through KB
        url_config = UrlConfig.objects.select_related('knowledge_base').get(id=url_config_id)
        
        kb_filters = {'id': url_config.knowledge_base.id, 'org_id': org_id}
        if resolved_team:
            kb_filters['team_id'] = str(resolved_team.id)
        
        # Verify user has access to this KB
        KnowledgeBase.objects.get(**kb_filters)
        
        # Update the config
        serializer = UrlConfigWriteSerializer(url_config, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            response_serializer = UrlConfigSerializer(url_config)
            return Response(response_serializer.data, status=200)
        else:
            return Response(serializer.errors, status=400)

    except UrlConfig.DoesNotExist:
        return Response({"error": "URL config not found"}, status=404)
    except KnowledgeBase.DoesNotExist:
        return Response({"error": "Access denied"}, status=403)
    except Exception as e:
        Backend.error(f"Error updating URL config: {str(e)}")
        return Response({"error": str(e)}, status=500)

@api_view(['DELETE'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def delete_url_config(request, url_config_id):
    """
    DELETE /url_configs/{url_config_id}
    Deletes a single UrlConfig.
    """
    try:
        user_org_info = get_user_org_info(request.propelauth_user)
        if user_org_info.get('error'):
            return Response({"error": "User not found"}, status=400)
        
        if not user_org_info.get('is_write_access', False):
            return Response({"error": "User not found"}, status=400)
        
        org_id = user_org_info['org_id']
        resolved_team = getattr(request, 'resolved_team', None)
        
        # Get URL config and verify access through KB
        url_config = UrlConfig.objects.select_related('knowledge_base').get(id=url_config_id)
        
        kb_filters = {'id': url_config.knowledge_base.id, 'org_id': org_id}
        if resolved_team:
            kb_filters['team_id'] = str(resolved_team.id)
        
        # Verify user has access to this KB
        KnowledgeBase.objects.get(**kb_filters)
        
        # Delete the config
        url_config.delete()
        return Response({"message": "URL config deleted successfully"}, status=200)

    except UrlConfig.DoesNotExist:
        return Response({"error": "URL config not found"}, status=404)
    except KnowledgeBase.DoesNotExist:
        return Response({"error": "Access denied"}, status=403)
    except Exception as e:
        Backend.error(f"Error deleting URL config: {str(e)}")
        return Response({"error": str(e)}, status=500)

@api_view(['GET'])
def get_all_url_configs(request):
    """
    GET /url_configs/all?frequency={weekly|monthly}
    Internal endpoint for jobs service to fetch all URL configs.
    Requires bearer token authentication.
    Groups results by knowledge_base_id.
    """
    try:
        # Verify bearer token
        auth_header = request.headers.get("Authorization", "Bearer ")
        token = auth_header.replace("Bearer ", "")
        expected_token = get_secret("JOBS_API_TOKEN")
        
        if token != expected_token:
            Backend.warning("Unauthorized access attempt to get_all_url_configs")
            return Response({"error": "Unauthorized"}, status=401)
        
        # Get frequency filter from query params
        frequency = request.query_params.get('frequency')
        
        # Query URL configs
        query = UrlConfig.objects.select_related('knowledge_base')
        if frequency:
            query = query.filter(frequency=frequency)
        
        url_configs = query.all()
        
        # Group by knowledge_base
        kb_map = {}
        for config in url_configs:
            kb_id = config.knowledge_base.id
            if kb_id not in kb_map:
                kb_map[kb_id] = {
                    'knowledge_base_id': kb_id,
                    'org_id': config.knowledge_base.org_id,
                    'urls': []
                }
            
            serializer = UrlConfigSerializer(config)
            kb_map[kb_id]['urls'].append(serializer.data)
        
        result = list(kb_map.values())
        return Response(result, status=200)
    
    except Exception as e:
        Backend.error(f"Error fetching all URL configs: {str(e)}, {traceback.format_exc()}")
        return Response({"error": str(e)}, status=500)
