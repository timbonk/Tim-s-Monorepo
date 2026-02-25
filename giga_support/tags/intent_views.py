from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework import status
from django.db.models import ProtectedError, Q

from auth.utils import auth, get_user_org_info
from logger import Backend

from .models import TicketIntent
from agents.models import AgentTemplate, Agent
from .serializers import TicketIntentSerializer
from accounts.services import TeamService
from accounts.permissions import HasValidTeamAccess, require_service_auth

import json
import traceback


@api_view(['GET'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def get_all(request):
    """Return all intents for the current organisation."""
    user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if user_org_info.get('error'):
        Backend.error(f"User not found error in get_all intents: {user_org_info.get('error')}")
        return Response({"error": "User not found"}, status=401)

    org_id = user_org_info['org_id']

    agent_template_id = request.query_params.get('agent_template_id')
    # Resolved team via permission (selected or default)
    resolved_team = getattr(request, 'resolved_team', None)
    # Optional flag: if true/1, return intents for *all* templates plus globals.
    all_templates_param = request.query_params.get('all_templates', 'false').lower()
    all_templates = all_templates_param == "true"

    # Base queryset with single filter call
    base_filters = {"org_id": org_id}
    if resolved_team:
        # Use FK consistently; no string conversion
        base_filters["team"] = resolved_team
    intents_qs = TicketIntent.objects.filter(**base_filters)

    if not all_templates:
        if agent_template_id:
            # Global + specific template
            intents_qs = intents_qs.filter(
                Q(agent_template__isnull=True) | Q(agent_template_id=agent_template_id)
            )
        else:
            # Only global intents when no template specified and all_templates not requested
            intents_qs = intents_qs.filter(agent_template__isnull=True)

    intents = intents_qs
    serializer = TicketIntentSerializer(intents, many=True)

    Backend.info(f"Retrieved {len(intents)} intents for organization: {org_id}")
    return Response(serializer.data)


@api_view(['POST'])
@permission_classes([require_service_auth({'jobs'})])
def get_all_intents(request):
    """Get all intents for a specific organization - for service-to-service communication"""
    try:
        data = json.loads(request.body)
        org_id = data.get('org_id')
        agent_template_id = data.get('agent_template_id')
        agent_id = data.get('agent_id')
        all_templates = str(data.get('all_templates', 'false')).lower() in ("1", "true", "yes")
        client_team_id = data.get('team_id')
        
        if not org_id:
            Backend.error("org_id missing in get_all_for_org intents request")
            return Response({"error": "org_id is required"}, status=status.HTTP_400_BAD_REQUEST)
        
        intents_qs = TicketIntent.objects.filter(org_id=org_id)

        # Resolve team scoping: prefer explicit team_id, else infer from agent/template
        resolved_team_id = None
        if client_team_id:
            resolved_team_id = client_team_id
        else:
            if agent_id:
                try:
                    agent = Agent.objects.get(id=agent_id, agent_template__org_id=org_id)
                    resolved_team_id = agent.agent_template.team_id
                except Agent.DoesNotExist:
                    return Response({"error": "Agent not found"}, status=status.HTTP_400_BAD_REQUEST)
            elif agent_template_id:
                try:
                    tpl = AgentTemplate.objects.get(id=agent_template_id, org_id=org_id)
                    resolved_team_id = tpl.team_id
                except AgentTemplate.DoesNotExist:
                    return Response({"error": "Agent template not found"}, status=status.HTTP_400_BAD_REQUEST)

        if resolved_team_id:
            intents_qs = intents_qs.filter(team_id=resolved_team_id)
        if not all_templates:
            if agent_id:
                try:
                    agent = Agent.objects.get(id=agent_id, agent_template__org_id=org_id)
                    agent_template_id = agent.agent_template_id
                except Agent.DoesNotExist:
                    return Response({"error": "Agent not found"}, status=status.HTTP_400_BAD_REQUEST)

            if agent_template_id:
                intents_qs = intents_qs.filter(
                    Q(agent_template__isnull=True) | Q(agent_template_id=agent_template_id)
                )
            else:
                intents_qs = intents_qs.filter(agent_template__isnull=True)

        intents = intents_qs
        serializer = TicketIntentSerializer(intents, many=True)
        
        Backend.info(f"Retrieved {len(intents)} intents for organization: {org_id} via service call")
        return Response(serializer.data)
        
    except Exception as e:
        error_trace = traceback.format_exc()
        Backend.error(f"Error in get_all_for_org intents: {str(e)}, traceback: {error_trace}")
        return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def create(request):
    """Create a new intent for the organisation."""
    try:
        user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if user_org_info.get('error'):
            Backend.error(f"User not found error in create intent: {user_org_info.get('error')}")
            return Response({"error": "User not found"}, status=401)

        if not user_org_info.get('is_write_access', False):
            Backend.error("Invalid role")
            return Response({"error": "Invalid"}, status=400)

        org_id = user_org_info['org_id']
        user_id = user_org_info['user_id']

        intent_data = json.loads(request.body)

        # Resolve team id and enforce scoping
        resolved_team = getattr(request, 'resolved_team', None)
        intent_data['team'] = resolved_team.id if resolved_team else None

        # Ensure agent_template is explicitly present for validators (None -> global scope)
        intent_data['agent_template'] = None

        # Map incoming agent_template_id (optional) to FK field
        agent_template_id = intent_data.pop('agent_template_id', None)
        agent_template_obj = None
        if agent_template_id:
            try:
                agent_template_obj = AgentTemplate.objects.get(id=agent_template_id, org_id=org_id)
                intent_data['agent_template'] = agent_template_obj.id  # serializer expects id for FK
            except AgentTemplate.DoesNotExist:
                Backend.error(f"AgentTemplate with id: {agent_template_id} not found for org: {org_id}")
                return Response({"error": "Agent template not found"}, status=status.HTTP_400_BAD_REQUEST)

        name = intent_data.get('name', '').strip()
        if not name:
            Backend.error(f"Intent name missing in create request by user: {user_id}")
            return Response({"error": "Intent name cannot be empty"}, status=status.HTTP_400_BAD_REQUEST)

        # Set org and user info
        intent_data['org_id'] = org_id
        intent_data['user_id'] = user_id

        # Check for duplicate name within team scope (global vs template)
        base_qs = TicketIntent.objects.filter(name=name, org_id=org_id, team_id=intent_data['team'])
        if agent_template_obj:
            existing = base_qs.filter(agent_template=agent_template_obj).first()
        else:
            existing = base_qs.filter(agent_template__isnull=True).first()

        if existing:
            Backend.error(f"Intent with name: '{name}' already exists in organization: {org_id}")
            return Response({"error": "An intent with this name already exists"}, status=status.HTTP_400_BAD_REQUEST)

        serializer = TicketIntentSerializer(data=intent_data)
        if serializer.is_valid():
            intent = serializer.save()
            Backend.info(f"Successfully created intent with id: {intent.id}, name: '{intent.name}'")
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        else:
            Backend.error(f"Validation error during intent creation: {serializer.errors}")
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    except Exception as e:
        Backend.error(f"Error creating intent: {str(e)}, traceback: {traceback.format_exc()}")
        return Response({"error": str(e)}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def update(request):
    """Update an existing intent."""
    try:
        user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if user_org_info.get('error'):
            Backend.error(f"User not found error in update intent: {user_org_info.get('error')}")
            return Response({"error": "User not found"}, status=401)

        if not user_org_info.get('is_write_access', False):
            Backend.error("Invalid role")
            return Response({"error": "Invalid"}, status=400)

        org_id = user_org_info['org_id']
        user_id = user_org_info['user_id']

        intent_data = json.loads(request.body)
        intent_id = intent_data.get('id')
        if not intent_id:
            Backend.error(f"Intent ID missing in update request by user: {user_id}")
            return Response({"error": "Intent ID cannot be empty"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            filters = { 'id': intent_id, 'org_id': org_id }
            resolved_team = getattr(request, 'resolved_team', None)
            if resolved_team:
                filters['team_id'] = str(resolved_team.id)
            intent = TicketIntent.objects.get(**filters)
        except TicketIntent.DoesNotExist:
            Backend.error(f"Intent with id: {intent_id} not found during update")
            return Response({"error": "Intent not found"}, status=404)

        agent_template_provided = 'agent_template_id' in intent_data
        if agent_template_provided:
            agent_template_id = intent_data.pop('agent_template_id')  # may be None

            if agent_template_id is None:
                # Client explicitly wants to remove the template association
                intent_data['agent_template'] = None
            else:
                try:
                    agent_template = AgentTemplate.objects.get(id=agent_template_id, org_id=org_id)
                    intent_data['agent_template'] = agent_template.id
                except AgentTemplate.DoesNotExist:
                    Backend.error(
                        f"AgentTemplate with id: {agent_template_id} not found during intent update"
                    )
                    return Response({"error": "Agent template not found"}, status=status.HTTP_400_BAD_REQUEST)

        # Resolve team if provided and enforce scoping
        resolved_team = getattr(request, 'resolved_team', None)

        # Update with new data
        intent_data['org_id'] = org_id
        intent_data['user_id'] = user_id
        if resolved_team:
            intent_data['team'] = str(resolved_team.id)

        name = intent_data.get('name', '').strip()
        if name:
            # Duplicate-name validation uses the *target* template scope (which may be
            # explicitly set to `None`)
            dup_qs = TicketIntent.objects.filter(name=name, org_id=org_id, team_id=intent_data.get('team', intent.team_id))

            # Decide which template scope applies after this update
            if agent_template_provided:
                effective_template_id = agent_template_id  # could be None
            else:
                effective_template_id = intent.agent_template_id  # unchanged

            if effective_template_id is None:
                dup_qs = dup_qs.filter(agent_template__isnull=True)
            else:
                dup_qs = dup_qs.filter(agent_template_id=effective_template_id)

            existing_same_name = dup_qs.exclude(id=intent_id).first()
            if existing_same_name:
                Backend.error(
                    f"Duplicate intent name: '{name}' found during update of intent id: {intent_id}"
                )
                return Response({"error": "An intent with this name already exists"}, status=status.HTTP_400_BAD_REQUEST)

        serializer = TicketIntentSerializer(intent, data=intent_data)
        if serializer.is_valid():
            intent = serializer.save()
            Backend.info(f"Successfully updated intent with id: {intent_id}, name: '{intent.name}'")
            return Response(serializer.data, status=status.HTTP_200_OK)
        else:
            Backend.error(f"Validation error during intent update: {serializer.errors}")
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    except Exception as e:
        Backend.error(f"Error updating intent: {str(e)}, traceback: {traceback.format_exc()}")
        return Response({"error": str(e)}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def delete(request):
    """Delete an intent (and optionally cascade to tags)."""
    try:
        user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if user_org_info.get('error'):
            Backend.error(f"User not found error in delete intent: {user_org_info.get('error')}")
            return Response({"error": "User not found"}, status=401)

        if not user_org_info.get('is_write_access', False):
            Backend.error("Invalid role")
            return Response({"error": "Invalid"}, status=400)

        org_id = user_org_info['org_id']
        user_id = user_org_info['user_id']

        data = json.loads(request.body)
        intent_id = data.get('id')
        if not intent_id:
            Backend.error(f"Intent ID missing in delete request by user: {user_id}")
            return Response({"error": "Intent ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            resolved_team = getattr(request, 'resolved_team', None)
            filters = { 'id': intent_id, 'org_id': org_id }
            if resolved_team:
                filters['team_id'] = str(resolved_team.id)
            intent = TicketIntent.objects.get(**filters)
        except TicketIntent.DoesNotExist:
            Backend.error(f"Intent with id: {intent_id} not found during delete attempt")
            return Response({"error": "Intent not found"}, status=404)

        try:
            intent.delete()
        except ProtectedError:
            Backend.error(f"Intent id {intent_id} cannot be deleted because tags are still linked")
            return Response({"error": "Cannot delete intent while tags are linked to it"}, status=status.HTTP_400_BAD_REQUEST)

        Backend.info(f"Successfully deleted intent with id: {intent_id}, name: '{intent.name}'")
        return Response({"message": "Intent deleted successfully"}, status=200)

    except Exception as e:
        Backend.error(f"Error deleting intent: {str(e)}, traceback: {traceback.format_exc()}")
        return Response({"error": str(e)}, status=500) 