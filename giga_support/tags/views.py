from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from auth.utils import auth, get_user_org_info
from .models import TicketTag
from .models import TicketIntent
from .serializers import TicketTagSerializer
from rest_framework import status
import traceback
import json
from logger import Backend
from accounts.permissions import HasValidTeamAccess, require_service_auth
from agents.models import Agent

@api_view(['GET'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def get_all(request):
    user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if user_org_info.get('error'):
        Backend.error(f"User not found error in get_all tags: {user_org_info.get('error')}")
        return Response({"error": "User not found"}, status=401)
    
    org_id = user_org_info['org_id']

    # Optional team filter to scope tags by their intent's team
    resolved_team = getattr(request, 'resolved_team', None)

    tags = TicketTag.objects.filter(org_id=org_id)
    if resolved_team:
        # Filter via FK, no string conversion
        tags = tags.filter(intent__team=resolved_team)
    serializer = TicketTagSerializer(tags, many=True)
    
    Backend.info(f"Retrieved {len(tags)} tags for organization: {org_id}")
    return Response(serializer.data)

@api_view(['POST'])
@permission_classes([require_service_auth({'jobs'})])
def get_all_tags(request):
    """Get tags for an organisation (service-to-service).

    Team scoping mirrors intents S2S: if ``agent_id`` is provided, resolve the
    team from the agent's template and filter tags via their intent's team. If
    not provided, returns org-wide tags for backward compatibility.
    """
    try:
        data = json.loads(request.body)
        org_id = data.get('org_id')
        agent_id = data.get('agent_id')

        if not org_id:
            Backend.error("org_id missing in get_all_for_org tags request")
            return Response({"error": "org_id is required"}, status=status.HTTP_400_BAD_REQUEST)

        tags_qs = TicketTag.objects.filter(org_id=org_id)

        # Resolve team scoping from agent_id only (jobs is the sole caller)
        resolved_team_id = None
        if agent_id:
            # Fetch only the fields we need (agent existence + team_id) in a single query
            agent_row = (
                Agent.objects
                .filter(id=agent_id, agent_template__org_id=org_id)
                .values('id', 'agent_template__team_id')
                .first()
            )
            if not agent_row:
                return Response({"error": "Agent not found"}, status=status.HTTP_400_BAD_REQUEST)
            resolved_team_id = agent_row.get('agent_template__team_id')

        if resolved_team_id:
            # Filter via tag->intent FK
            tags_qs = tags_qs.filter(intent__team_id=resolved_team_id)

        tags = tags_qs
        serializer = TicketTagSerializer(tags, many=True)

        Backend.info(
            f"Retrieved {len(tags)} tags for organization: {org_id} via service call; team_id={resolved_team_id}"
        )
        return Response(serializer.data)
        
    except Exception as e:
        error_trace = traceback.format_exc()
        Backend.error(f"Error in get_all_for_org tags: {str(e)}, traceback: {error_trace}")
        return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def update(request):
    try:
        user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if user_org_info.get('error'):
            Backend.error(f"User not found error in update tag: {user_org_info.get('error')}")
            return Response({"error": "User not found"}, status=401)
        
        if not user_org_info.get('is_write_access', False):
            # Intentionally masking the error in response
            Backend.error(f"Invalid role")
            return Response({"error": "Invalid"}, status=400)
        
        org_id = user_org_info['org_id']
        user_id = user_org_info['user_id']
        
        tag_data = request.data if hasattr(request, 'data') else json.loads(request.body or '{}')
        tag_id = tag_data.get('id', '')
                
        if not tag_id:
            Backend.error(f"Tag ID missing in update request by user: {user_id}")
            return Response({"error": "Tag ID cannot be empty"}, status=status.HTTP_400_BAD_REQUEST)
        
        # Map incoming intent_id (if any) to FK field
        intent_id = tag_data.pop('intent_id', None)
        if intent_id:
            try:
                # Fetch by org and id, then validate team explicitly for clearer errors
                intent = TicketIntent.objects.get(id=intent_id, org_id=org_id)
                resolved_team = getattr(request, 'resolved_team', None)
                if resolved_team and intent.team_id and str(intent.team_id) != str(resolved_team.id):
                    Backend.error(
                        f"Intent {intent_id} not in selected team during tag update for user: {user_id}"
                    )
                    return Response({"error": "Intent not in selected team"}, status=status.HTTP_403_FORBIDDEN)
                tag_data['intent'] = intent.id  # serializer expects id for FK
            except TicketIntent.DoesNotExist:
                Backend.error(f"Intent with id: {intent_id} not found during tag update for user: {user_id}")
                return Response({"error": "Intent not found"}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            # Enforce tag ownership via its intent’s team
            resolved_team = getattr(request, 'resolved_team', None)
            tag_filters = { 'id': tag_id, 'org_id': org_id }
            if resolved_team:
                tag_filters['intent__team_id'] = str(resolved_team.id)
            tag = TicketTag.objects.get(**tag_filters)
            
            # Update tag data with organization and user info
            tag_data['org_id'] = org_id
            tag_data['user_id'] = user_id

            # Check if tag name already exists (for another tag)
            name = tag_data.get('name', '').strip()
            if name:
                existing_tag_with_name = TicketTag.objects.filter(name=name, org_id=org_id, intent_id=tag_data.get('intent', tag.intent.id)).exclude(id=tag_id).first()
                if existing_tag_with_name:
                    Backend.error(f"Duplicate tag name: '{name}' found during update of tag id: {tag_id}")
                    return Response({"error": "A tag with this name already exists"}, status=status.HTTP_400_BAD_REQUEST)
            
            # Update existing tag
            serializer = TicketTagSerializer(tag, data=tag_data, partial=True)
            if serializer.is_valid():
                tag = serializer.save()
                Backend.info(f"Successfully updated tag with id: {tag_id}, name: '{tag.name}'")
                return Response(serializer.data, status=status.HTTP_200_OK)
            else:
                Backend.error(f"Validation error during tag update: {serializer.errors}")
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except TicketTag.DoesNotExist:
            Backend.error(f"Tag with id: {tag_id} not found during update attempt, traceback: {traceback.format_exc()}")
            return Response({"error": "Tag not found"}, status=404)
            
    except Exception as e:
        error_trace = traceback.format_exc()
        Backend.error(f"Error updating tag: {str(e)}, traceback: {error_trace}")
        return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def create(request):
    try:
        user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if user_org_info.get('error'):
            Backend.error(f"User not found error in create tag: {user_org_info.get('error')}")
            return Response({"error": "User not found"}, status=401)
        
        if not user_org_info.get('is_write_access', False):
            # Intentionally masking the error in response
            Backend.error(f"Invalid role")
            return Response({"error": "Invalid"}, status=400)

        org_id = user_org_info['org_id']
        user_id = user_org_info['user_id']
        
        tag_data = json.loads(request.body)
        # resolved_team is set by permission (falls back to default when no team_id provided)
        resolved_team = getattr(request, 'resolved_team', None)
        # Map incoming intent_id (if any) to FK field
        intent_id = tag_data.pop('intent_id', None)
        if intent_id:
            try:
                intent = TicketIntent.objects.get(id=intent_id, org_id=org_id)
                tag_data['intent'] = intent.id
            except TicketIntent.DoesNotExist:
                Backend.error(f"Intent with id: {intent_id} not found during tag create for user: {user_id}")
                return Response({"error": "Intent not found"}, status=status.HTTP_400_BAD_REQUEST)
        else:
            # Fallback to default 'Uncategorized' intent for org, create if needed
            # Use FK consistently to avoid duplicate records due to type mismatches
            intent, _ = TicketIntent.objects.get_or_create(
                org_id=org_id,
                team=resolved_team if resolved_team else None,
                name='Uncategorized',
                agent_template=None,
                defaults={
                    'user_id': user_id,
                    'description': 'Default intent to pick if none of the other intents are applicable',
                }
            )
            tag_data['intent'] = intent.id
        
        name = tag_data.get('name', '').strip()
                
        if not name:
            Backend.error(f"Tag name missing in create request by user: {user_id}")
            return Response({"error": "Tag name cannot be empty"}, status=status.HTTP_400_BAD_REQUEST)
        
        # Set organization and user info
        tag_data['org_id'] = org_id
        tag_data['user_id'] = user_id
        
        # Check if a tag with this name already exists within the org
        existing_tag = TicketTag.objects.filter(name=name, org_id=org_id, intent_id=tag_data['intent']).first()
        if existing_tag:
            Backend.error(f"Tag with name: '{name}' already exists in organization: {org_id}")
            return Response({"error": "A tag with this name already exists"}, status=status.HTTP_400_BAD_REQUEST)
        
        # Create new tag
        serializer = TicketTagSerializer(data=tag_data)
        if serializer.is_valid():
            tag = serializer.save()
            Backend.info(f"Successfully created new tag with id: {tag.id}, name: '{tag.name}'")
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        else:
            Backend.error(f"Validation error during tag creation: {serializer.errors}")
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
            
    except Exception as e:
        error_trace = traceback.format_exc()
        Backend.error(f"Error creating tag: {str(e)}, traceback: {error_trace}")
        return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def delete(request):
    try:
        user_org_info = get_user_org_info(request.propelauth_user)
        if user_org_info.get('error'):
            Backend.error(f"User not found error in delete tag: {user_org_info.get('error')}")
            return Response({"error": "User not found"}, status=401)

        if not user_org_info.get('is_write_access', False):
            # Intentionally masking the error in response
            Backend.error(f"Invalid role")
            return Response({"error": "Invalid"}, status=400)

        org_id = user_org_info['org_id']
        user_id = user_org_info['user_id']
        
        data = request.data if hasattr(request, 'data') else json.loads(request.body or '{}')
        tag_id = data.get('id')
                
        if not tag_id:
            Backend.error(f"Tag ID missing in delete request by user: {user_id}")
            return Response({"error": "Tag ID is required"}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            resolved_team = getattr(request, 'resolved_team', None)
            filters = { 'id': tag_id, 'org_id': org_id }
            if resolved_team:
                filters['intent__team_id'] = str(resolved_team.id)
            tag = TicketTag.objects.get(**filters)
            tag.delete()
            Backend.info(f"Successfully deleted tag with id: {tag_id}, name: '{tag.name}'")
            return Response({"message": "Tag deleted successfully"}, status=200)
        except TicketTag.DoesNotExist:
            Backend.error(f"Tag with id: {tag_id} not found during delete attempt")
            return Response({"error": "Tag not found"}, status=404)
    except Exception as e:
        Backend.error(f"Error deleting tag: {str(e)}, traceback: {traceback.format_exc()}")
        return Response({"error": str(e)}, status=500)