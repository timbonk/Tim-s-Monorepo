from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from auth.utils import auth, get_user_org_info
from django.db.models import Q
from constants import MAX_CUSTOM_FIELD_BACKFILL
from .serializers import (
    CustomFieldDefinitionWithAttachmentsSerializer,
)
from .models import CustomFieldAttachment, CustomFieldDefinition, CustomFieldFeedback
from .services import (
    create_custom_field,
    update_custom_field,
    delete_custom_field_attachment,
    delete_custom_field_definition,
    archive_custom_field,
    unarchive_custom_field,
    build_team_visibility_query,
    backfill_custom_field,
)
from .permissions import HasCustomFieldScopeAccess
from rest_framework import status
import traceback
import json
from logger import Backend
from accounts.permissions import HasValidTeamAccess, require_service_auth
from auth.types import AuthRole
from custom_fields.feedback_service import filter_feedback_by_similarity, format_feedback_context
from custom_fields.constants import CF_FEEDBACK_CANDIDATE_LIMIT
from custom_fields.embedding_service import get_gemini_embedding
from clients.elastic import elastic_client, TicketMedium
from shared.schemas import OpenAIMessage

@api_view(['GET'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def get_all(request):
    user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if user_org_info.get('error'):
        Backend.error(f"User not found error in get_all custom fields: {user_org_info.get('error')}")
        return Response({"error": "User not found"}, status=401)

    org_id = user_org_info['org_id']

    resolved_team = getattr(request, 'resolved_team', None)
    if not resolved_team:
        return Response({"error": "team_id is required"}, status=400)

    try:
        status_param = (request.GET.get('status') or 'active').lower()
        only_rubrics_param = (request.GET.get('only_rubrics') or '').strip().lower()
        only_rubrics = only_rubrics_param in ('1', 'true', 'yes')

        # Build team visibility filter (TEAM, TEMPLATE, AGENT scopes)
        team_id = str(resolved_team.id)
        team_q = build_team_visibility_query(team_id)

        if status_param == 'archived':
            # Get archived definitions that have attachments in this org
            archived_attachments = (
                CustomFieldAttachment.objects
                .select_related('custom_field', 'agent_template', 'agent', 'agent__agent_template', 'team')
                .filter(org_id=org_id, custom_field__is_archived=True)
                .filter(team_q)
            )

            attachments_by_field = {}
            field_definition_ids = set()
            for attachment in archived_attachments:
                attachments_by_field.setdefault(attachment.custom_field_id, []).append(attachment)
                field_definition_ids.add(attachment.custom_field_id)

            qs = CustomFieldDefinition.objects.filter(
                id__in=field_definition_ids, is_archived=True
            )
            if only_rubrics:
                qs = qs.filter(used_in_rubrics=True)
            field_definitions = qs.order_by('name')
            serializer = CustomFieldDefinitionWithAttachmentsSerializer(
                field_definitions, many=True,
                context={'attachments_by_cf': attachments_by_field}
            )
            return Response(serializer.data, status=200)

        # Default: active
        base_q = Q(org_id=org_id) & Q(custom_field__is_archived=False)
        active_attachments = (
            CustomFieldAttachment.objects
            .select_related('custom_field', 'agent_template', 'agent', 'agent__agent_template', 'team')
            .filter(base_q & team_q)
            .order_by('custom_field__name', 'agent_template__name')
        )

        attachments_by_field = {}
        for attachment in active_attachments:
            attachments_by_field.setdefault(attachment.custom_field_id, []).append(attachment)

        field_definition_ids = list(attachments_by_field.keys())
        if not field_definition_ids:
            return Response([], status=200)

        qs = CustomFieldDefinition.objects.filter(
            id__in=field_definition_ids, is_archived=False
        )
        if only_rubrics:
            qs = qs.filter(used_in_rubrics=True)
        field_definitions = qs.order_by('name')
        serializer = CustomFieldDefinitionWithAttachmentsSerializer(
            field_definitions, many=True,
            context={'attachments_by_cf': attachments_by_field}
        )
        return Response(serializer.data, status=200)
    except Exception as e:
        Backend.error(f"Error getting custom fields: {str(e)}, traceback: {traceback.format_exc()}")
        return Response({"error": str(e)}, status=500)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess, HasCustomFieldScopeAccess])
def update(request):
    try:
        user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if user_org_info.get('error'):
            Backend.error(f"User not found error in update custom field: {user_org_info.get('error')}")
            return Response({"error": "User not found"}, status=401)

        if not user_org_info.get('is_write_access', False):
            # Intentionally masking the error in response
            Backend.error(f"Invalid role")
            return Response({"error": "Invalid"}, status=400)

        org_id = user_org_info['org_id']
        data = request.data if hasattr(request, 'data') else json.loads(request.body or '{}')

        # RBAC validation is handled by HasCustomFieldScopeAccess permission class

        try:
            result = update_custom_field(org_id, data)
            return Response(result, status=status.HTTP_200_OK)
        except CustomFieldDefinition.DoesNotExist:
            return Response({"error": "Custom field definition not found"}, status=status.HTTP_404_NOT_FOUND)
        except Exception as exc:
            return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
            
    except Exception as e:
        error_trace = traceback.format_exc()
        Backend.error(f"Error updating custom field: {str(e)}, traceback: {error_trace}")
        return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess, HasCustomFieldScopeAccess])
def create(request):
    try:
        user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if user_org_info.get('error'):
            Backend.error(f"User not found error in create custom field: {user_org_info.get('error')}")
            return Response({"error": "User not found"}, status=401)

        if not user_org_info.get('is_write_access', False):
            # Intentionally masking the error in response
            Backend.error(f"Invalid role")
            return Response({"error": "Invalid"}, status=400)

        org_id = user_org_info['org_id']
        data = request.data if hasattr(request, 'data') else json.loads(request.body or '{}')

        # RBAC validation is handled by HasCustomFieldScopeAccess permission class

        try:
            result = create_custom_field(org_id, data)
            return Response(result, status=status.HTTP_201_CREATED)
        except Exception as exc:
            return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
            
    except Exception as e:
        error_trace = traceback.format_exc()
        Backend.error(f"Error creating custom field: {str(e)}, traceback: {error_trace}")
        return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess, HasCustomFieldScopeAccess])
def delete(request):
    try:
        user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if user_org_info.get('error'):
            Backend.error(f"User not found error in delete custom field: {user_org_info.get('error')}")
            return Response({"error": "User not found"}, status=401)

        if not user_org_info.get('is_write_access', False):
            # Intentionally masking the error in response
            Backend.error(f"Invalid role")
            return Response({"error": "Invalid"}, status=400)

        org_id = user_org_info['org_id']

        data = request.data if hasattr(request, 'data') else json.loads(request.body or '{}')
        role = user_org_info.get('role')
        is_org_admin = role in (
            AuthRole.ADMIN,
            AuthRole.OWNER,
            AuthRole.INTERNAL_OWNER,
        )
        delete_definition = bool(data.get('delete_definition'))

        # RBAC validation is handled by HasCustomFieldScopeAccess permission class

        try:
            if delete_definition:
                # Deleting a definition is an org-admin-only operation
                # Even if field was created at team/template/agent scope, permanent deletion
                # should require admin approval
                if not is_org_admin:
                    return Response(
                        {"error": "Forbidden: only org admins can permanently delete field definitions"},
                        status=status.HTTP_403_FORBIDDEN
                    )

                # Intent: delete the definition itself (only when archived)
                # Deletion logic is in services layer for proper transaction handling
                custom_field_id = data.get('id')
                if not custom_field_id:
                    return Response({"error": "id is required"}, status=status.HTTP_400_BAD_REQUEST)

                result = delete_custom_field_definition(custom_field_id, org_id)
                return Response(result, status=status.HTTP_200_OK)

            # Default: delete a scoped attachment
            result = delete_custom_field_attachment(org_id, data)
            return Response(result, status=status.HTTP_200_OK)

        except CustomFieldAttachment.DoesNotExist:
            Backend.error("Custom field attachment not found for delete")
            return Response({"error": "Custom field attachment not found"}, status=status.HTTP_404_NOT_FOUND)
        except ValueError as exc:
            # Service layer raises ValueError for validation errors
            return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as exc:
            Backend.error(f"Unexpected error in delete view: {str(exc)}")
            return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
            
    except Exception as e:
        Backend.error(f"Error deleting custom field: {str(e)}, traceback: {traceback.format_exc()}")
        return Response({"error": str(e)}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def archive(request):
    try:
        user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if user_org_info.get('error'):
            Backend.error(f"User not found error in archive custom field: {user_org_info.get('error')}")
            return Response({"error": "User not found"}, status=401)

        if not user_org_info.get('is_write_access', False):
            # Intentionally masking the error in response
            Backend.error(f"Invalid role")
            return Response({"error": "Invalid"}, status=400)

        # Archive/unarchive modifies the global CustomFieldDefinition
        # Only org admins can perform this operation
        role = user_org_info.get('role')
        is_org_admin = role in (
            AuthRole.ADMIN,
            AuthRole.OWNER,
            AuthRole.INTERNAL_OWNER,
        )

        if not is_org_admin:
            return Response(
                {"error": "Forbidden: only org admins can archive custom field definitions"},
                status=status.HTTP_403_FORBIDDEN
            )

        org_id = user_org_info['org_id']
        data = request.data if hasattr(request, 'data') else json.loads(request.body or '{}')

        custom_field_id = data.get('id')
        if not custom_field_id:
            return Response({"error": "id is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            result = archive_custom_field(custom_field_id, requesting_org_id=org_id)
            return Response(result, status=status.HTTP_200_OK)
        except ValueError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except CustomFieldDefinition.DoesNotExist:
            return Response({"error": "Custom field definition not found"}, status=status.HTTP_404_NOT_FOUND)

    except Exception as e:
        error_trace = traceback.format_exc()
        Backend.error(f"Error archiving custom field: {str(e)}, traceback: {error_trace}")
        return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def unarchive(request):
    try:
        user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if user_org_info.get('error'):
            Backend.error(f"User not found error in unarchive custom field: {user_org_info.get('error')}")
            return Response({"error": "User not found"}, status=401)

        if not user_org_info.get('is_write_access', False):
            # Intentionally masking the error in response
            Backend.error(f"Invalid role")
            return Response({"error": "Invalid"}, status=400)

        # Archive/unarchive modifies the global CustomFieldDefinition
        # Only org admins can perform this operation
        role = user_org_info.get('role')
        is_org_admin = role in (
            AuthRole.ADMIN,
            AuthRole.OWNER,
            AuthRole.INTERNAL_OWNER,
        )

        if not is_org_admin:
            return Response(
                {"error": "Forbidden: only org admins can unarchive custom field definitions"},
                status=status.HTTP_403_FORBIDDEN
            )

        org_id = user_org_info['org_id']
        data = request.data if hasattr(request, 'data') else json.loads(request.body or '{}')

        custom_field_id = data.get('id')
        if not custom_field_id:
            return Response({"error": "id is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            result = unarchive_custom_field(custom_field_id, requesting_org_id=org_id)
            return Response(result, status=status.HTTP_200_OK)
        except ValueError as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except CustomFieldDefinition.DoesNotExist:
            return Response({"error": "Custom field definition not found"}, status=status.HTTP_404_NOT_FOUND)

    except Exception as e:
        error_trace = traceback.format_exc()
        Backend.error(f"Error unarchiving custom field: {str(e)}, traceback: {error_trace}")
        return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess, HasCustomFieldScopeAccess])
def backfill(request):
    """
    Queue a backfill job to re-extract a single custom field for up to MAX_CUSTOM_FIELD_BACKFILL tickets.

    Request body:
        - custom_field_id (str, required): ID of the custom field to backfill
        - ticket_medium (str, required): "voice", "chat", or "email"
        - limit (int, optional): Max tickets to process (default MAX_CUSTOM_FIELD_BACKFILL, max MAX_CUSTOM_FIELD_BACKFILL)
        - overwrite (bool, optional): Whether to recompute existing values (default True)
        - dry_run (bool, optional): If True, extract samples and return preview without persisting (default False)

    Returns:
        Normal mode:
        - job_id (str): Job ID for tracking
        - accepted (int): Number of tickets accepted for processing

        Dry run mode (dry_run=True):
        - preview (list): List of extraction previews
        - stats (dict): Preview statistics
        - total_available (int): Total tickets available for selection
    """
    try:
        user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if user_org_info.get('error'):
            Backend.error(f"User not found error in backfill custom field: {user_org_info.get('error')}")
            return Response({"error": "User not found"}, status=401)

        if not user_org_info.get('is_write_access', False):
            Backend.error("Invalid role for backfill")
            return Response({"error": "Invalid"}, status=400)

        org_id = user_org_info['org_id']
        data = request.data if hasattr(request, 'data') else json.loads(request.body or '{}')

        # Extract and validate required fields
        custom_field_id = data.get('custom_field_id')
        ticket_medium = data.get('ticket_medium')

        if not custom_field_id:
            return Response({"error": "custom_field_id is required"}, status=status.HTTP_400_BAD_REQUEST)
        if not ticket_medium:
            return Response({"error": "ticket_medium is required"}, status=status.HTTP_400_BAD_REQUEST)

        # Extract optional fields
        limit = data.get('limit', MAX_CUSTOM_FIELD_BACKFILL)
        overwrite = data.get('overwrite', True)
        dry_run = data.get('dry_run', False)

        # For dry runs, cap at a reasonable preview size
        if dry_run and limit > 50:
            Backend.info(f"Dry run limit capped from {limit} to 50")
            limit = 50

        try:
            result = backfill_custom_field(
                org_id=org_id,
                custom_field_id=custom_field_id,
                ticket_medium=ticket_medium,
                limit=limit,
                overwrite=overwrite,
                dry_run=dry_run
            )
            return Response(result, status=status.HTTP_200_OK)

        except ValueError as e:
            Backend.error(f"Validation error in backfill: {str(e)}")
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except CustomFieldDefinition.DoesNotExist:
            return Response({"error": "Custom field not found"}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            Backend.error(f"Unexpected error in backfill: {str(e)}, traceback: {traceback.format_exc()}")
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    except Exception as e:
        error_trace = traceback.format_exc()
        Backend.error(f"Error in backfill custom field: {str(e)}, traceback: {error_trace}")
        return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def submit_feedback(request):
    """Submit user feedback for a custom field computation.

    POST /custom_fields/feedback/submit
    Body: {
        "ticket_medium": "voice",
        "ticket_id": "call_123",
        "custom_field_name": "custom_field_name",
        "string_val": "..." OR "number_val": 8 OR "boolean_val": true OR "json_val": {...},
        "is_correct": true/false,
        "reason": "explanation"
    }
    """
    try:
        user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if user_org_info.get('error'):
            Backend.error(f"User not found in submit_feedback: {user_org_info.get('error')}")
            return Response({"error": "User not found"}, status=401)

        org_id = user_org_info['org_id']
        data = request.data if hasattr(request, 'data') else json.loads(request.body or '{}')

        # Extract required fields
        ticket_medium = data.get('ticket_medium')
        ticket_id = data.get('ticket_id')
        custom_field_name = data.get('custom_field_name')
        is_correct = data.get('is_correct')
        reason = data.get('reason', '')

        if not all([ticket_medium, ticket_id]):
            return Response({"error": "Missing required fields"}, status=400)

        try:
            ticket_medium_enum = TicketMedium(ticket_medium)
        except ValueError:
            return Response({"error": f"Invalid ticket medium: {ticket_medium}"}, status=400)

        if not custom_field_name:
            return Response({"error": "custom_field_name is required"}, status=400)

        if is_correct is None:
            return Response({"error": "is_correct is required"}, status=400)

        # Look up by name within the org's scope
        # First try to find custom fields attached to this org
        attachments = CustomFieldAttachment.objects.filter(
            org_id=org_id,
            custom_field__name=custom_field_name
        ).select_related('custom_field')

        if not attachments.exists():
            return Response({"error": f"Custom field '{custom_field_name}' not found for this organization"}, status=404)

        # Get the custom field definition from the first attachment
        field_def = attachments.first().custom_field

        # Check if feedback already exists for this ticket + custom field
        existing_feedback = CustomFieldFeedback.objects.filter(
            org_id=org_id,
            ticket_id=ticket_id,
            custom_field=field_def
        ).first()

        # Fetch ticket and build transcript (only if creating new feedback or updating transcript/embedding)
        if existing_feedback:
            # Update existing feedback - only update is_correct and reason
            existing_feedback.is_correct = is_correct
            existing_feedback.reason = reason
            existing_feedback.save()

            return Response({
                'success': True,
                'feedback_id': str(existing_feedback.id),
                'updated': True
            }, status=200)

        ticket = elastic_client.get_ticket(
            id=ticket_id,
            org_id=org_id,
            ticket_medium=ticket_medium_enum
        )

        if not ticket:
            return Response({"error": f"Ticket not found: {ticket_id}"}, status=404)

        # Get conversation field - unified as "messages" for all ticket types
        messages = ticket.get("messages", [])

        if not messages:
            return Response({"error": f"No messages found in ticket: {ticket_id}"}, status=400)

        # Build conversation string
        openai_messages = [OpenAIMessage(**msg) for msg in messages]
        transcript = OpenAIMessage.get_conv_history_str(openai_messages)

        # Compute embedding from transcript
        embedding = get_gemini_embedding(transcript, "gemini/gemini-embedding-001")

        # Create feedback with computed embedding and transcript
        feedback = CustomFieldFeedback.objects.create(
            org_id=org_id,
            ticket_medium=ticket_medium,
            ticket_id=ticket_id,
            custom_field=field_def,
            field_value_string=data.get('string_val'),
            field_value_number=data.get('number_val'),
            field_value_boolean=data.get('boolean_val'),
            field_value_json=data.get('json_val'),
            is_correct=is_correct,
            reason=reason,
            embedding=embedding,
            transcript=transcript
        )

        return Response({'success': True, 'feedback_id': str(feedback.id)}, status=201)

    except Exception as e:
        Backend.error(f"Error submitting feedback: {str(e)}, traceback: {traceback.format_exc()}")
        return Response({"error": str(e)}, status=500)


@api_view(['GET'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def get_feedback_by_ticket(request):
    """Get all existing feedback for a ticket.
    
    GET /custom_fields/feedback/by_ticket?ticket_id=<ticket_id>
    Returns: [{
        "custom_field_name": "field_name",
        "is_correct": true,
        "reason": "...",
        "created_at": "..."
    }]
    """
    try:
        user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if user_org_info.get('error'):
            Backend.error(f"User not found in get_feedback_by_ticket: {user_org_info.get('error')}")
            return Response({"error": "User not found"}, status=401)
        
        org_id = user_org_info['org_id']
        ticket_id = request.GET.get('ticket_id')
        
        if not ticket_id:
            return Response({"error": "ticket_id is required"}, status=400)
        
        # Get all feedback for this ticket in this org
        feedbacks = CustomFieldFeedback.objects.filter(
            org_id=org_id,
            ticket_id=ticket_id
        ).select_related('custom_field')
        
        result = []
        for fb in feedbacks:
            result.append({
                'custom_field_name': fb.custom_field.name,
                'is_correct': fb.is_correct,
                'reason': fb.reason,
                'created_at': fb.created_at.isoformat(),
            })
        
        return Response(result, status=200)
        
    except Exception as e:
        Backend.error(f"Error getting feedback by ticket: {str(e)}, traceback: {traceback.format_exc()}")
        return Response({"error": str(e)}, status=500)

@api_view(['POST'])
@permission_classes([require_service_auth({'jobs'})])
def get_calibration_context(request):
    """Get calibration context for multiple custom fields (internal endpoint for Jobs).

    POST /custom_fields/feedback/calibration_context
    Body: {
        "org_id": "...",
        "custom_field_names": ["field1", "field2", ...],  # List of field names
        "transcript": "...",
        "ticket_id": "..."
    }

    Returns map of field_name -> formatted feedback context string for LLM.
    """
    try:
        data = request.data if hasattr(request, 'data') else json.loads(request.body or '{}')
        
        org_id = data.get('org_id')
        custom_field_names = data.get('custom_field_names')
        transcript = data.get('transcript')
        ticket_id = data.get('ticket_id')

        if not all([org_id, custom_field_names, transcript, ticket_id]):
            return Response({"error": "Missing required parameters: org_id, custom_field_names, transcript, ticket_id"}, status=400)

        # There may be multiple attachments per field name (different scopes), but they all
        # point to the same CustomFieldDefinition, so we use distinct() to avoid duplicates
        attachments = CustomFieldAttachment.objects.filter(
            org_id=org_id,
            custom_field__name__in=custom_field_names
        ).select_related('custom_field').distinct('custom_field_id')

        field_defs = {att.custom_field.name: att.custom_field for att in attachments}
        
        # Build contexts for each field
        contexts = {}
        for field_name, field_def in field_defs.items():
            feedbacks = CustomFieldFeedback.objects.filter(
                org_id=org_id,
                custom_field=field_def,
                embedding__isnull=False
            ).order_by('-created_at')[:CF_FEEDBACK_CANDIDATE_LIMIT]

            if not feedbacks:
                contexts[field_name] = ""
                continue

            # Filter feedback by similarity and format for LLM
            similar = filter_feedback_by_similarity(feedbacks, transcript)
            context = format_feedback_context(similar, field_name)
            contexts[field_name] = context

            similar_ids = [fb.ticket_id for fb in similar]
            Backend.info(f"Calibration context for ticket_id={ticket_id}, custom_field={field_name}, found {len(similar_ids)} similar feedback: {similar_ids}")
        
        return Response({
            'success': True,
            'contexts': contexts  # Map of field_name -> context
        }, status=200)
        
    except Exception as e:
        Backend.error(f"Error getting calibration context: {str(e)}, traceback: {traceback.format_exc()}")
        return Response({"error": str(e)}, status=500)
