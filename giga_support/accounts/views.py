# Standard library imports
import json
import os
import traceback
from uuid import UUID

# Django imports
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError
from django.http import HttpResponse, JsonResponse
from django.db.models import F, Window
from django.db.models.functions import RowNumber

# Third-party imports
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

# Local imports - auth
from auth.utils import auth, get_user_org_info, get_org_users
from auth.types import AuthRole
from accounts.team_access import resolve_and_enforce_team


# Local imports - logger
from logger import Backend

# Local imports - utilities
from shared.utils.pydantic_model_generator import generate_pydantic_model

# Local imports - agents
from agents.models import Experiment, Agent
from workspace.models import Workspace
from agents.types import ExperimentStatus

# Local imports - analytics
from analytics.models import DashboardView, TicketsTableView

# Local imports - clients
from clients.jobs import jobs_client

# Local imports - services
from services.github_service import github_service
from shared.github import build_clone_url, build_team_repo_info

# Local imports - accounts (current app)
from .models import Memory, MemoryConfig, OrgConfig, WhitelistedIp, Team, TeamMembership
from .serializers import MemorySerializer, TeamSerializer, TeamMembershipSerializer, TicketsTableViewSerializer
from .services import AccountService, MemoryService, TeamService
from .permissions import HasValidTeamAccess, require_org_roles, require_service_auth

# Create your views here.
@api_view(['GET'])
@permission_classes([auth.IsUserAuthenticated])
def whoami(request):
    return HttpResponse(request.propelauth_user.user_id)

    
@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def get_configs(request):
    """
    Return the configurations for the current user's organization.
    """
    try:
        Backend.info(f"get_configs endpoint accessed by user: {request.propelauth_user.user_id}")
        user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if user_info.get('error'):
            Backend.error(f"User not found error: {user_info.get('error')}")
            return JsonResponse({"error": "User not found"}, status=400)

        org_id = user_info['org_id']
        Backend.info(f"Fetching configs for organization: {org_id}")
        
        # Get config for the organization
        config_data = AccountService.get_all_configs(org_id=org_id)
        
        # Resolved team provided by DRF permission (falls back to default when no team_id provided)
        resolved_team = getattr(request, 'resolved_team', None)
        # Get dashboard views for the organization (optionally filter by team)
        # Exclude QA dashboards by name (accessed via dedicated route)
        views_qs = DashboardView.objects.filter(org_id=org_id).exclude(name="QA Review")
        if resolved_team:
            views_qs = views_qs.filter(team_id=resolved_team.id)
        dashboard_views = views_qs.values('id', 'name', 'ticket_medium', 'team_id', 'chart_filters')
        config_data['dashboard_views'] = [view for view in dashboard_views]

        # Get ticket table views for the organization
        ticket_table_views = TicketsTableView.objects.filter(org_id=org_id).prefetch_related('table_filters')
        tickets_serializer = TicketsTableViewSerializer(ticket_table_views, many=True)
        config_data['tickets_table_views'] = tickets_serializer.data
        
        # Get active experiments for all agent types (frontend filters by medium)
        # Filter by team if resolved_team is present (applies to all users for visual consistency)
        experiment_filter = {
            'status__in': [ExperimentStatus.RUNNING, ExperimentStatus.INACTIVE],
            'agent_template__org_id': org_id,
        }
        if resolved_team:
            experiment_filter['agent_template__team_id'] = resolved_team.id
        
        experiments = (
            Experiment.objects.filter(**experiment_filter)
            .select_related('control', 'agent_template')
            .prefetch_related('experiment_groups__agent')
        )
                
        # Build experiment lists - sort so RUNNING experiments appear first
        experiment_list = []
        experiment_agent_versions = {}
        
        # Sort experiments: RUNNING first, then INACTIVE
        sorted_experiments = sorted(
            experiments, 
            key=lambda x: (x.status != ExperimentStatus.RUNNING, x.name)
        )
        
        for experiment in sorted_experiments:
            experiment_list.append({
                'experiment_id': experiment.id,
                'experiment_name': experiment.name,
                'ticket_medium': experiment.agent_template.agent_type.lower(),
                "status": experiment.status
            })
            
            # Get agent versions for this experiment
            agent_versions = {}
            experiment_groups = experiment.experiment_groups.all()
            
            for group in experiment_groups:
                agent = group.agent
                # Determine if this is control or variant
                is_control = (experiment.control and experiment.control.id == agent.id)
                role = "control" if is_control else "variant"
                
                # Convert version to string to avoid JSON serialization issues
                version_key = str(agent.version) if agent.version is not None else 'Draft'
                agent_versions[version_key] = {
                    'role': role,
                    'agent_id': agent.id,
                    'agent_template_id': agent.agent_template.id,
                    'traffic_percentage': group.traffic_percentage
                }
            
            experiment_agent_versions[experiment.id] = agent_versions
        
        # Add experiment data to config
        config_data['experiments'] = experiment_list
        config_data['experiment_agent_versions'] = experiment_agent_versions
        
        # Add team info to config for frontend use
        config_data['team_info'] = user_info.get('team_info', {})
        # Get all agents in the organization organized by agent name
        # Use a window function to limit to the last 10 versions per template at the DB layer
        # Filter by team and workspace so versions from different workspaces don't mix
        agent_filter = {
            'agent_template__org_id': org_id,
        }
        if resolved_team:
            agent_filter['agent_template__team_id'] = resolved_team.id
            default_workspace = Workspace.objects.filter(team=resolved_team, is_default=True).first()
            if default_workspace:
                agent_filter['workspace'] = default_workspace
        
        agents_top10_per_template_qs = (
            Agent.objects
            .filter(**agent_filter)
            .annotate(
                rn=Window(
                    expression=RowNumber(),
                    partition_by=[F("agent_template_id")],
                    order_by=F("version").desc(nulls_last=True),
                )
            )
            .filter(rn__lte=10)
            .select_related("agent_template")
            .only(
                "id",
                "version",
                "commit_message",
                "last_published_date",
                "agent_template__id",
                "agent_template__name",
                "agent_template__live_version_id",
                "agent_template__agent_type",
            )
        )

        all_agents_by_name = []
        current_agent_name = None
        current_agent_template_id = None
        current_agent_type = None
        current_agent_versions = []

        for agent in agents_top10_per_template_qs.order_by("agent_template__name", "-version"):
            agent_name = agent.agent_template.name
            agent_template_id = agent.agent_template.id

            # If we're starting a new agent name, save the previous one
            if current_agent_name is not None and current_agent_name != agent_name:
                all_agents_by_name.append({
                    'agent_name': current_agent_name,
                    'agent_template_id': current_agent_template_id,
                    'agent_type': current_agent_type,
                    'agent_versions': current_agent_versions
                })
                current_agent_versions = []

            current_agent_name = agent_name
            current_agent_template_id = agent_template_id
            current_agent_type = agent.agent_template.agent_type.lower()

            current_agent_versions.append({
                'agent_id': agent.id,
                'version': str(agent.version) if agent.version is not None else 'Draft',
                'is_draft': agent.version is None,
                # Compare IDs to avoid joining live_version
                'is_live': agent.agent_template.live_version_id == agent.id,
                'commit_message': agent.commit_message,
                'last_published_date': agent.last_published_date,
            })

        # Don't forget to add the last agent
        if current_agent_name is not None:
            all_agents_by_name.append({
                'agent_name': current_agent_name,
                'agent_template_id': current_agent_template_id,
                'agent_type': current_agent_type,
                'agent_versions': current_agent_versions
            })

        config_data['agent_versions'] = all_agents_by_name
        
        Backend.info(f"Successfully retrieved configs for organization: {org_id}")
        return JsonResponse(config_data, status=200)

    except Exception as e:
        Backend.error(f"Error in get_configs: {str(e)}, traceback: {traceback.format_exc()}")
        return Response({"error": str(e)}, status=400)
    
@api_view(['POST'])
@permission_classes([require_service_auth({'jobs'})])
def get_all_org_configs(request):
    """
    Return the configurations for the current user's organization.
    """
    try:
        data = json.loads(request.body)
        filter_params = data.get('filter')

        configs_data = AccountService.get_all_org_configs(filter_params=filter_params)

        Backend.info(f"Successfully retrieved all org configs")
        return JsonResponse(configs_data, status=200, safe=False)

    except Exception as e:
        Backend.error(f"Error in get_all_org_configs: {str(e)}, traceback: {traceback.format_exc()}")
        return Response({"error": str(e)}, status=400)
    
@api_view(['POST'])
@permission_classes([require_service_auth({'jobs', 'agents'})])
def fetch_memories(request):
    """
    Fetch memories for a given end_user_id and org_id.
    
    If agent_id is provided and agent-specific config exists:
    - Get or create memory associated with agent-specific config
    - If creating new memory, migrate data from lastest memory 
        associated to memory config agent_template_id or org-level memory
    - Validate migrated data against agent-specific schema
    
    Otherwise, uses org-level memory/config.
    """
    data = json.loads(request.body)
    end_user_id = data.get('end_user_id')
    org_id = data.get('org_id')
    agent_id = data.get('agent_id')

    memory = MemoryService.fetch_memory(
        end_user_id=end_user_id,
        org_id=org_id,
        agent_id=agent_id,
    )
    
    serializer = MemorySerializer(memory)
    return JsonResponse(serializer.data, status=200)

@api_view(['POST'])
@permission_classes([require_service_auth({'jobs'})])
def update_memory(request):
    """
    Update memory for a specific end_user_id and org_id, or create if it doesn't exist.
    Utilize explicit memory_config_id to update the relevant memory.
    """
    try:
        data = json.loads(request.body)

        end_user_id = data.get('end_user_id')
        org_id = data.get('org_id')
        memory_data = data.get('memory_data', {})
        memory_config_id = data.get('memory_config_id')

        # Ensure memory_data is a dictionary
        if not isinstance(memory_data, dict):
            return JsonResponse({"error": "memory_data must be an object"}, status=400)

        if not end_user_id or not org_id:
            return JsonResponse({"error": "end_user_id and org_id are required"}, status=400)

        if not memory_config_id:
            return JsonResponse({"error": "memory_config_id is required"}, status=400)

        try:
            memory_config = MemoryConfig.objects.get(id=memory_config_id)
        except MemoryConfig.DoesNotExist:
            return JsonResponse({"error": f"MemoryConfig with id {memory_config_id} not found"}, status=404)

        # Validate that the provided org_id matches the memory_config's org_id
        if memory_config.org_id != org_id:
            Backend.error(f"org_id mismatch: provided {org_id}, memory_config has {memory_config.org_id}")
            return JsonResponse({"error": "org_id does not match memory_config"}, status=403)

        try:
            MemorySchema = generate_pydantic_model(memory_config.memory_config, "MemorySchema")
        except Exception as e:
            Backend.error(f"Error generating MemorySchema: {str(e)}")
            return JsonResponse({"error": "Invalid memory configuration schema"}, status=500)

        # Fetch or create memory object first so we have existing data for merging
        memory, created = Memory.objects.get_or_create(
            end_user_id=end_user_id,
            memory_config=memory_config,
            defaults={'memory_data': {}}
        )

        # Merge incoming data with existing memory (shallow merge)
        existing_data = memory.memory_data or {}
        merged_data = existing_data.copy()
        merged_data.update(memory_data or {})

        # Validate the merged data against the schema
        try:
            _ = MemorySchema(**merged_data)  # Validation only; we don't need the object.
        except Exception as e:
            Backend.error(f"Memory data validation failed: {str(e)}")
            return JsonResponse({"error": f"Memory data validation failed: {str(e)}"}, status=400)

        # Persist the (validated) merged data
        memory.memory_data = merged_data
        memory.save()

        # Use serializer to return properly formatted data
        serializer = MemorySerializer(memory)

        action = "created" if created else "updated"
        Backend.info(f"Memory {action} for end_user_id: {end_user_id}, org_id: {org_id}")

        return JsonResponse({
            "message": f"Memory {action} successfully",
            "memory": serializer.data
        }, status=200)
    
    except Exception as e:
        Backend.error(f"Error in update_memory: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=500)

@api_view(['POST'])
@permission_classes([require_service_auth({'jobs'})])
def get_org_config(request):
    """Return configuration data for a single organisation (jobs-only)."""
    try:
        data = json.loads(request.body or '{}')
        org_id = data.get('org_id')

        if not org_id:
            return JsonResponse({"error": "org_id is required"}, status=400)

        # Reuse existing service helper
        config_data = AccountService.get_all_configs(org_id=org_id)

        return JsonResponse({"org_id": org_id, "config_data": config_data}, status=200)

    except Exception as e:
        Backend.error(f"Error in get_org_config: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=400)


@api_view(['POST'])
@permission_classes([require_service_auth({'jobs'})])
def get_team_by_github_repo(request):
    """Look up team by GitHub repo name (jobs-only).

    Used by GitHub webhook to find which team a repo belongs to.
    """
    try:
        data = json.loads(request.body or '{}')
    except json.JSONDecodeError as e:
        return JsonResponse({"error": f"Invalid JSON: {e.msg}"}, status=400)

    repo_name = data.get('repo_name')
    if not repo_name:
        return JsonResponse({"error": "repo_name is required"}, status=400)

    try:
        team = Team.objects.filter(github_repo_name=repo_name).first()
    except Exception as e:
        Backend.error(f"Database error in get_team_by_github_repo: {e}\n{traceback.format_exc()}")
        return JsonResponse({"error": "Database error"}, status=500)

    if not team:
        return JsonResponse({"error": f"Team not found for repo: {repo_name}"}, status=404)

    # Look up org-specific GitHub installation secret (if configured)
    org_config = OrgConfig.objects.filter(org_id=team.org_id).first()
    installation_id_secret_name = org_config.github_installation_id_secret_name if org_config else None

    return JsonResponse({
        "team_id": str(team.id),
        "org_id": team.org_id,
        "git_sync_enabled": team.git_sync_enabled,
        "installation_id_secret_name": installation_id_secret_name,
    }, status=200)


@api_view(['GET'])
@permission_classes([require_service_auth({'agents'})])
def get_whitelisted_ips(request):
    """Return list of enabled whitelisted IP strings for the given org_id (internal call from agents service)."""
    try:
        org_id = request.query_params.get('org_id')
        if not org_id:
            return JsonResponse({"error": "org_id is required"}, status=400)

        # Database query to get whitelisted IPs for organization
        ips_entry = WhitelistedIp.objects.filter(org_config__org_id=org_id).first()
        ip_list = []
        enabled = False
        if ips_entry and ips_entry.enabled:
            ip_list = ips_entry.ips
            enabled = True
        
        return JsonResponse({
            "whitelisted_ips": ip_list,
            "enabled": enabled
        }, status=200)
    except Exception as e:
        Backend.error(f"Error in get_whitelisted_ips: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=500)


# ---------------------------------------------------------------------------
# Team Views for Stage 1 Implementation
# ---------------------------------------------------------------------------

@api_view(['GET'])
@permission_classes([auth.IsUserAuthenticated])
def get_my_teams(request):
    """Get all teams for current user"""
    try:
        user_info = get_user_org_info(request.propelauth_user)
        if user_info.get('error'):
            Backend.error(f"User not found error: {user_info.get('error')}")
            return Response({'error': user_info['error']}, status=400)
        
        teams = TeamService.get_user_teams(user_info['user_id'], user_info['org_id'])
        serializer = TeamSerializer(teams, many=True)
        return Response(serializer.data)
    except Exception as e:
        Backend.error(f"Error getting user teams: {str(e)}")
        return Response({'error': 'Internal server error'}, status=500)


@api_view(['GET'])
@permission_classes([auth.IsUserAuthenticated])
def get_team_members(request):
    """Get all members of a team"""
    try:
        user_info = get_user_org_info(request.propelauth_user)
        if user_info.get('error'):
            Backend.error(f"User not found error: {user_info.get('error')}")
            return Response({'error': user_info['error']}, status=400)
        
        team_id = request.GET.get('team_id')
        if not team_id:
            Backend.error("Missing team_id parameter in get_team_members")
            return Response({'error': 'team_id parameter is required'}, status=400)
        
        # Validate team_id is a UUID
        try:
            _ = UUID(team_id)
        except Exception:
            return Response({'error': 'Invalid team_id'}, status=400)
        
        # Enforce org scope and confirm team exists in user's org
        team = Team.objects.filter(id=team_id, org_id=user_info['org_id']).first()
        if not team:
            return Response({'error': 'Team not found'}, status=404)
        
        # Validate user belongs to this team
        if not TeamMembership.objects.filter(team=team, user_id=user_info['user_id']).exists():
            Backend.error(f"User {user_info['user_id']} does not have access to team {team_id}")
            return Response({'error': 'Access denied'}, status=403)
        
        members = TeamService.get_team_members(str(team.id))
        return Response({'members': members})
    except Exception as e:
        Backend.error(f"Error getting team members: {str(e)}")
        return Response({'error': 'Internal server error'}, status=500)

@api_view(['GET'])
@permission_classes([auth.IsUserAuthenticated])
def get_teams(request):
    """Get all teams in user's organization"""
    try:
        user_info = get_user_org_info(request.propelauth_user)
        if user_info.get('error'):
            Backend.error(f"User not found error: {user_info.get('error')}")
            return Response({'error': user_info['error']}, status=400)
        
        teams = Team.objects.filter(org_id=user_info['org_id'])
        serializer = TeamSerializer(teams, many=True)
        return Response(serializer.data)
    except Exception as e:
        Backend.error(f"Error getting teams: {str(e)}")
        return Response({'error': 'Internal server error'}, status=500)

@api_view(['GET'])
@permission_classes([auth.IsUserAuthenticated])
def get_team_memberships(request):
    """Get team memberships for current user"""
    try:
        user_info = get_user_org_info(request.propelauth_user)
        if user_info.get('error'):
            Backend.error(f"User not found error: {user_info.get('error')}")
            return Response({'error': user_info['error']}, status=400)
        
        memberships = TeamMembership.objects.filter(
            team__org_id=user_info['org_id'],
            user_id=user_info['user_id']
        ).select_related('team')
        
        serializer = TeamMembershipSerializer(memberships, many=True)
        return Response(serializer.data)
    except Exception as e:
        Backend.error(f"Error getting team memberships: {str(e)}")
        return Response({'error': 'Internal server error'}, status=500)


# ----------------------------
# Mutations
# ----------------------------
@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, require_org_roles({AuthRole.OWNER, AuthRole.INTERNAL_OWNER, AuthRole.ADMIN})])
def create_team(request):
    """Create a new team within the user's org."""
    try:
        Backend.info("HTTP POST /accounts/create_team received")
        user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if user_info.get('error'):
            Backend.error(f"create_team: user_info error: {user_info['error']}")
            return Response({'error': user_info['error']}, status=400)
        data = json.loads(request.body or '{}')
        name = (data.get('name') or '').strip()
        description = (data.get('description') or '').strip()
        if not name:
            Backend.error("create_team: missing name")
            return Response({'error': 'name is required'}, status=400)
        # Basic constraints mirroring serializer
        if len(name) < 2 or len(name) > 100:
            Backend.error("create_team: invalid name length")
            return Response({'error': 'Team name must be between 2 and 100 characters'}, status=400)
        if description and len(description) > 500:
            Backend.error("create_team: description too long")
            return Response({'error': 'Description must be less than 500 characters'}, status=400)
        try:
            team = TeamService.create_team(user_info['org_id'], name=name, description=description)
        except IntegrityError:
            Backend.error(f"create_team: duplicate team name '{name}' in org {user_info['org_id']}")
            return Response({'error': 'A team with this name already exists in the organization'}, status=409)
        # Add the creator to the new team so it shows up in their UI immediately
        try:
            TeamService.add_member(team_id=str(team.id), user_id=user_info['user_id'])
        except Exception as ex:
            Backend.error(f"create_team: failed to add creator {user_info['user_id']} to team {team.id}: {ex}")
        Backend.info(f"create_team: created team {team.id} in org {user_info['org_id']}")
        return Response(TeamSerializer(team).data, status=201)
    except Exception as e:
        Backend.error(f"Error creating team: {e}")
        return Response({'error': 'Failed to create team'}, status=500)


@api_view(['DELETE'])
@permission_classes([auth.IsUserAuthenticated, require_org_roles({AuthRole.OWNER, AuthRole.INTERNAL_OWNER})])
def delete_team(request):
    """Delete a non-default team within user's org. team_id should be provided in query params or body."""
    try:
        Backend.info("HTTP DELETE /accounts/delete_team received")
        user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if user_info.get('error'):
            Backend.error(f"delete_team: user_info error: {user_info['error']}")
            return Response({'error': user_info['error']}, status=400)
        team_id = request.query_params.get('team_id')
        if not team_id:
            try:
                data = json.loads(request.body or '{}')
                team_id = data.get('team_id')
            except Exception:
                team_id = None
        if not team_id:
            Backend.error("delete_team: missing team_id")
            return Response({'error': 'team_id is required'}, status=400)
        # Validate UUID format
        try:
            _ = UUID(str(team_id))
        except Exception:
            Backend.error(f"delete_team: invalid team_id format: {team_id}")
            return Response({'error': 'Invalid team_id'}, status=400)
        # Validate team exists and is in org; Team.delete prevents deleting default
        team = Team.objects.filter(id=team_id, org_id=user_info['org_id']).first()
        if not team:
            Backend.error(f"delete_team: team not found: {team_id} in org {user_info['org_id']}")
            return Response({'error': 'Team not found'}, status=404)
        try:
            TeamService.delete_team(user_info['org_id'], team_id)
        except PermissionDenied as e:
            Backend.error(f"delete_team: permission denied for team {team_id}: {e}")
            return Response({'error': str(e)}, status=403)
        except Exception as e:
            Backend.error(f"delete_team: failed to delete team {team_id}: {e}")
            return Response({'error': 'Failed to delete team'}, status=500)
        Backend.info(f"delete_team: deleted team {team_id}")
        return Response(status=204)
    except Exception as e:
        Backend.error(f"Error deleting team: {e}")
        return Response({'error': 'Failed to delete team'}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, require_org_roles({AuthRole.OWNER, AuthRole.INTERNAL_OWNER, AuthRole.ADMIN})])
def add_team_member(request):
    """Add a member to a team by user_id (PropelAuth/agent id)."""
    try:
        Backend.info("HTTP POST /accounts/add_team_member received")
        user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if user_info.get('error'):
            Backend.error(f"add_team_member: user_info error: {user_info['error']}")
            return Response({'error': user_info['error']}, status=400)
        data = json.loads(request.body or '{}')
        team_id = (data.get('team_id') or '').strip()
        user_id = (data.get('user_id') or '').strip()
        if not team_id or not user_id:
            Backend.error("add_team_member: missing team_id or user_id")
            return Response({'error': 'team_id and user_id are required'}, status=400)
        # Validate team_id UUID format
        try:
            _ = UUID(str(team_id))
        except Exception:
            Backend.error(f"add_team_member: invalid team_id format: {team_id}")
            return Response({'error': 'Invalid team_id'}, status=400)
        # Ensure team is in user's org
        team = Team.objects.filter(id=team_id, org_id=user_info['org_id']).first()
        if not team:
            Backend.error(f"add_team_member: team not found: {team_id} in org {user_info['org_id']}")
            return Response({'error': 'Team not found'}, status=404)
        # Prevent duplicate membership
        if TeamMembership.objects.filter(team=team, user_id=user_id).exists():
            Backend.info(f"add_team_member: user {user_id} already member of team {team_id}")
            return Response({'error': 'User is already a member of this team'}, status=409)
        # Verify the target user is in the same org using existing fetch_users_in_org helper
        try:
            org_users = get_org_users(user_info['org_id']) or []
            target_in_org = any(u.get('user_id') == user_id for u in org_users)
        except Exception as ex:
            Backend.error(f"add_team_member: failed to fetch org users for org {user_info['org_id']}: {ex}")
            return Response({'error': 'Unable to verify user membership'}, status=500)
        if not target_in_org:
            Backend.error(f"add_team_member: user {user_id} is not in org {user_info['org_id']}")
            return Response({'error': 'User is not a member of this organization'}, status=400)
        membership = TeamService.add_member(team_id=team_id, user_id=user_id)
        Backend.info(f"add_team_member: added user {user_id} to team {team_id}")
        return Response(TeamMembershipSerializer(membership).data, status=201)
    except Exception as e:
        Backend.error(f"Error adding team member: {e}")
        return Response({'error': 'Failed to add member'}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, require_org_roles({AuthRole.OWNER, AuthRole.INTERNAL_OWNER, AuthRole.ADMIN})])
def remove_team_member(request):
    """Remove a member from a team by user_id."""
    try:
        Backend.info("HTTP POST /accounts/remove_team_member received")
        user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if user_info.get('error'):
            Backend.error(f"remove_team_member: user_info error: {user_info['error']}")
            return Response({'error': user_info['error']}, status=400)
        data = json.loads(request.body or '{}')
        team_id = (data.get('team_id') or '').strip()
        user_id = (data.get('user_id') or '').strip()
        if not team_id or not user_id:
            Backend.error("remove_team_member: missing team_id or user_id")
            return Response({'error': 'team_id and user_id are required'}, status=400)
        # Validate team_id UUID format
        try:
            _ = UUID(str(team_id))
        except Exception:
            Backend.error(f"remove_team_member: invalid team_id format: {team_id}")
            return Response({'error': 'Invalid team_id'}, status=400)
        # Ensure team is in user's org
        team = Team.objects.filter(id=team_id, org_id=user_info['org_id']).first()
        if not team:
            Backend.error(f"remove_team_member: team not found: {team_id} in org {user_info['org_id']}")
            return Response({'error': 'Team not found'}, status=404)
        # Prevent removing the last member from a team
        existing_membership = TeamMembership.objects.filter(team=team, user_id=user_id).first()
        if not existing_membership:
            Backend.info(f"remove_team_member: membership not found for user {user_id} in team {team_id}; idempotent 204")
            return Response(status=204)
        member_count = TeamMembership.objects.filter(team=team).count()
        if member_count <= 1:
            if team.is_default:
                Backend.error(f"remove_team_member: attempt to remove last member from default team {team_id}")
                return Response({'error': 'Cannot remove the last member from the default team'}, status=400)
            Backend.error(f"remove_team_member: attempt to remove last remaining member {user_id} from team {team_id}")
            return Response({'error': 'Cannot remove the last member from a team. Delete the team instead or add another member first.'}, status=400)
        TeamService.remove_member(team_id=team_id, user_id=user_id)
        Backend.info(f"remove_team_member: removed user {user_id} from team {team_id}")
        return Response(status=204)
    except Exception as e:
        Backend.error(f"Error removing team member: {e}")
        return Response({'error': 'Failed to remove member'}, status=500)


@api_view(['PATCH'])
@permission_classes([auth.IsUserAuthenticated, require_org_roles({AuthRole.INTERNAL_OWNER})])
def update_team(request):
    """Update team settings (e.g., git_sync_enabled)."""
    try:
        Backend.info("HTTP PATCH /accounts/update_team received")

        # Resolve and validate team from X-Team-Id header
        team, error_response = resolve_and_enforce_team(request)
        if error_response:
            return error_response
        if not team:
            return Response({'error': 'Team not found'}, status=404)

        # Parse request body for update fields
        data = json.loads(request.body or '{}')

        # Update git_sync_enabled if provided
        if 'git_sync_enabled' in data:
            git_sync_enabled = data['git_sync_enabled']
            if not isinstance(git_sync_enabled, bool):
                Backend.error(f"update_team: git_sync_enabled must be boolean, got {type(git_sync_enabled)}")
                return Response({'error': 'git_sync_enabled must be a boolean'}, status=400)

            team.git_sync_enabled = git_sync_enabled
            team.save(update_fields=['git_sync_enabled', 'updated_at'])
            Backend.info(f"update_team: set git_sync_enabled={git_sync_enabled} for team {team.id}")

        return Response({'success': True, 'team_id': str(team.id)}, status=200)

    except Exception as e:
        Backend.error(f"Error updating team: {e}\n{traceback.format_exc()}")
        return Response({'error': f'Failed to update team: {str(e)}'}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, require_org_roles({AuthRole.INTERNAL_OWNER})])
def sync_team_to_git(request):
    """Force push team configs from Django to GitHub (overwrites git changes)."""
    try:
        Backend.info("HTTP POST /accounts/sync_team_to_git received")

        # Resolve and validate team from X-Team-Id header
        team, error_response = resolve_and_enforce_team(request)
        if error_response:
            return error_response
        if not team:
            return Response({'error': 'Team not found'}, status=404)

        # Check if git sync is enabled for this team
        if not team.git_sync_enabled:
            Backend.error(f"sync_team_to_git: git sync not enabled for team {team.id}")
            return Response({'error': 'Git sync is not enabled for this team'}, status=400)

        # Create GitHub repo (idempotent)
        clone_url = github_service.create_repo(team)

        # Look up org-specific GitHub installation secret (if configured)
        org_config = OrgConfig.objects.filter(org_id=team.org_id).first()
        installation_secret = org_config.github_installation_id_secret_name if org_config else None

        # Trigger export job (Django → Git force push)
        # [NO-SYNC] prevents webhook from re-importing this commit
        response = jobs_client.sync_team_to_git(
            team_id=str(team.id),
            org_id=team.org_id,
            repo_clone_url=clone_url,
            commit_message="[NO-SYNC] Manual push from Giga",
            installation_id_secret_name=installation_secret,
        )

        Backend.info(f"sync_team_to_git: job queued for team {team.id}, job_id: {response.get('job_id')}")
        return Response(response, status=200)

    except Exception as e:
        Backend.error(f"Error syncing team to git: {e}\n{traceback.format_exc()}")
        return Response({'error': f'Failed to sync team to git: {str(e)}'}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, require_org_roles({AuthRole.INTERNAL_OWNER})])
def pull_from_git(request):
    """Queue import job to pull team configs from GitHub to Django.

    Returns job_id immediately. Poll get_job_status for status and summary.
    """
    try:
        Backend.info("HTTP POST /accounts/pull_from_git received")

        # Only allow pull from git in local/preview/dev environments
        env = os.environ.get("ENV", "").lower()
        if env not in ("local", "preview", "dev"):
            Backend.error(f"pull_from_git: blocked in {env} environment")
            return Response({
                'error': 'Pull from git is only available in local/preview/dev environments'
            }, status=403)

        # Resolve and validate team from X-Team-Id header
        team, error_response = resolve_and_enforce_team(request)
        if error_response:
            return error_response
        if not team:
            return Response({'error': 'Team not found'}, status=404)

        # Check if git sync is enabled for this team
        if not team.git_sync_enabled:
            Backend.error(f"pull_from_git: git sync not enabled for team {team.id}")
            return Response({'error': 'Git sync is not enabled for this team'}, status=400)

        # Get GitHub repo info
        if not team.github_repo_name:
            return Response({'error': 'GitHub repo not configured for this team'}, status=400)
        clone_url = build_clone_url(team.github_repo_name)

        # Look up org-specific GitHub installation secret (if configured)
        org_config = OrgConfig.objects.filter(org_id=team.org_id).first()
        installation_secret = org_config.github_installation_id_secret_name if org_config else None

        # Trigger async import job (Git → Django)
        import_response = jobs_client.import_from_git(
            repository_name=team.github_repo_name,
            repository_id=str(team.id),
            branch_name="main",
            clone_url=clone_url,
            org_id=team.org_id,
            installation_id_secret_name=installation_secret,
        )

        job_id = import_response.get('job_id')
        Backend.info(f"pull_from_git: job queued for team {team.id}, job_id={job_id}")

        # Return job_id for polling (like sync_team_to_git)
        return Response({
            'job_id': job_id,
            'message': 'Import job started',
        }, status=200)

    except Exception as e:
        Backend.error(f"Error pulling from git: {e}\n{traceback.format_exc()}")
        return Response({'error': f'Failed to pull from git: {str(e)}'}, status=500)


@api_view(['GET'])
@permission_classes([auth.IsUserAuthenticated])
def get_git_sync_job_status(request):
    """Get the status and results of a git sync job.

    Returns status, message, and the full job summary when complete.
    """
    try:
        job_id = request.GET.get('job_id')
        if not job_id:
            return Response({'error': 'job_id is required'}, status=400)

        status, message, summary = jobs_client.get_job_status(job_id)
        Backend.info(f"get_git_sync_job_status: job_id={job_id}, status={status}")

        return Response({
            'status': status,
            'message': message,
            **({'summary': summary} if summary else {}),
        }, status=200)

    except Exception as e:
        Backend.error(f"Error getting job status: {e}\n{traceback.format_exc()}")
        return Response({'error': f'Failed to get job status: {str(e)}'}, status=500)


@api_view(['GET'])
@permission_classes([auth.IsUserAuthenticated, require_org_roles({AuthRole.INTERNAL_OWNER})])
def get_team_repo_info(request):
    """Get GitHub repository info for a team.

    Returns GitHub repository URLs for the team's agent config repository.
    """
    try:
        Backend.info("HTTP GET /accounts/get_team_repo_info received")

        # Resolve and validate team from X-Team-Id header
        team, error_response = resolve_and_enforce_team(request)
        if error_response:
            return error_response
        if not team:
            return Response({'error': 'Team not found'}, status=404)

        # Build and return GitHub repo info
        repo_info = build_team_repo_info(team)
        return Response(repo_info, status=200)

    except Exception as e:
        Backend.error(f"Error getting team repo info: {e}\n{traceback.format_exc()}")
        return Response({'error': f'Failed to get repo info: {str(e)}'}, status=500)


@api_view(['POST'])
@permission_classes([require_service_auth({'analytics'})])
def validate_team_membership(request):
    try:
        data = json.loads(request.body or '{}')
        user_id = data.get('user_id')
        org_id = data.get('org_id')
        team_id = data.get('team_id')

        if not all([user_id, org_id, team_id]):
            return JsonResponse({"error": "user_id, org_id, and team_id are required"}, status=400)

        is_member = TeamMembership.objects.filter(
            team_id=team_id,
            team__org_id=org_id,
            user_id=user_id,
        ).exists()

        return JsonResponse({"is_member": is_member})

    except Exception as e:
        Backend.error(f"Error in validate_team_membership: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=500)
