from rest_framework.permissions import BasePermission
from auth.utils import get_user_org_info
from auth.types import AuthRole
from agents.models import Agent, AgentTemplate
from .models import CustomFieldAttachment
from logger import Backend
from accounts.permissions import SERVICE_AUTH_HEADERS
from typing import Set, Optional, Tuple


# ------------------------------------------------------------
# RBAC Helper Functions
# ------------------------------------------------------------

def extract_permitted_team_ids(user_org_info: dict) -> Set[str]:
    """Extract set of team IDs the user has access to.

    Args:
        user_org_info: User organization info dict from auth

    Returns:
        Set of team ID strings the user is a member of
    """
    team_info = user_org_info.get('team_info') or {}
    permitted_team_ids = set()

    # Add default team if present
    if team_info.get('default_team_id'):
        permitted_team_ids.add(str(team_info['default_team_id']))

    # Add all available teams
    for t in team_info.get('available_teams', []) or []:
        tid = t.get('id')
        if tid:
            permitted_team_ids.add(str(tid))

    return permitted_team_ids


def validate_scope_access(
    org_id: str,
    is_org_admin: bool,
    permitted_team_ids: Set[str],
    *,
    team_id: Optional[str] = None,
    agent_template_id: Optional[str] = None,
    agent_id: Optional[str] = None
) -> Tuple[bool, Optional[str]]:
    """Validate user has permission to access the specified scope.

    Enforces RBAC rules:
    - Must specify at least one scope identifier (no ORG scope)
    - Org admins can access any scope
    - Non-admins can only access scopes within their permitted teams
    - Non-admins cannot access templates/agents that have no team assignment

    Args:
        org_id: Organization ID
        is_org_admin: Whether user is an org admin (ADMIN/OWNER/INTERNAL_OWNER)
        permitted_team_ids: Set of team IDs user has access to
        team_id: Team ID for TEAM scope (optional)
        agent_template_id: Agent template ID for TEMPLATE scope (optional)
        agent_id: Agent ID for AGENT scope (optional)

    Returns:
        Tuple of (is_valid: bool, error_message: Optional[str])
        If is_valid is True, error_message is None
        If is_valid is False, error_message contains the reason
    """
    # ORG scope no longer allowed - must specify at least one scope identifier
    if not any([team_id, agent_template_id, agent_id]):
        return False, "ORG-level scope is no longer supported. Specify team_id, agent_template_id, or agent_id."

    # Admins can access any scope
    if is_org_admin:
        return True, None

    # TEAM scope check: verify user is member of the team
    if team_id and str(team_id) not in permitted_team_ids:
        return False, "Forbidden: cannot access a team you are not a member of"

    # TEMPLATE or AGENT scope check: verify the template/agent belongs to a permitted team
    if agent_template_id or agent_id:
        try:
            if agent_id:
                ag = Agent.objects.select_related('agent_template__team').only(
                    'id', 'agent_template__team__id', 'agent_template__org_id'
                ).get(id=str(agent_id))

                # Validate agent has a template with matching org_id
                if not ag.agent_template or str(ag.agent_template.org_id) != str(org_id):
                    return False, "Invalid agent context"

                team_of_item = str(ag.agent_template.team.id) if ag.agent_template.team else None
            else:
                tpl = AgentTemplate.objects.select_related('team').only(
                    'id', 'team__id', 'org_id'
                ).get(id=str(agent_template_id))

                # Validate template has matching org_id
                if str(tpl.org_id) != str(org_id):
                    return False, "Invalid template context"

                team_of_item = str(tpl.team.id) if tpl.team else None

            # SECURITY: If template/agent has no team, only org admins can access it
            # This prevents RBAC bypass where team_of_item=None would bypass the check
            if team_of_item is None:
                return False, "Forbidden: only org admins can access team-unassigned templates/agents"

            # Verify the item's team is in the user's permitted teams
            if team_of_item not in permitted_team_ids:
                return False, "Forbidden: cannot access items outside your teams"

            return True, None

        except Exception as e:
            Backend.error(f"Error validating scope identifiers: {str(e)}")
            return False, "Invalid scope identifiers"

    return True, None


# ------------------------------------------------------------
# DRF Permission Classes
# ------------------------------------------------------------

class HasCustomFieldScopeAccess(BasePermission):
    """DRF permission that enforces RBAC for custom field scope operations.

    Validates that the user has permission to create/update/delete custom fields
    at the requested scope level (TEAM/TEMPLATE/AGENT - ORG scope no longer allowed).

    Rules enforced:
    - Org admins can access any scope
    - Non-admins can only access scopes within their permitted teams
    - Non-admins cannot access team-unassigned templates/agents
    - Must specify team_id, agent_template_id, or agent_id (no ORG scope)

    Attaches request.custom_field_scope_validated = True on success.
    """

    message = "Forbidden: insufficient permissions for requested custom field scope"

    def has_permission(self, request, view):
        # Only enforce on write operations (POST)
        if request.method != 'POST':
            return True

        # Skip for service-to-service calls (resolve_service endpoint)
        auth_header = request.headers.get('Authorization', '')
        if auth_header == SERVICE_AUTH_HEADERS.get('jobs'):
            return True

        try:
            user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
            if user_org_info.get('error'):
                Backend.error(f"User not found in HasCustomFieldScopeAccess: {user_org_info.get('error')}")
                return False

            # Extract scope identifiers from request data or resolved_team from header
            data = request.data if hasattr(request, 'data') else {}
            org_id = user_org_info['org_id']
            resolved_team = getattr(request, 'resolved_team', None)
            team_id = data.get('team_id') or (str(resolved_team.id) if resolved_team else None)
            agent_template_id = data.get('agent_template_id')
            agent_id = data.get('agent_id')
            custom_field_id = data.get('id')

            # Determine if user is org admin
            role = user_org_info.get('role')
            is_org_admin = role in [AuthRole.ADMIN, AuthRole.OWNER, AuthRole.INTERNAL_OWNER]

            # Extract permitted teams and validate scope access
            permitted_team_ids = extract_permitted_team_ids(user_org_info) if not is_org_admin else set()
            is_valid, error_msg = validate_scope_access(
                org_id=org_id,
                is_org_admin=is_org_admin,
                permitted_team_ids=permitted_team_ids,
                team_id=team_id,
                agent_template_id=agent_template_id,
                agent_id=agent_id
            )

            if not is_valid:
                self.message = error_msg or self.message
                return False

            # Mark request as validated
            setattr(request, 'custom_field_scope_validated', True)
            return True

        except Exception as e:
            Backend.error(f"Error in HasCustomFieldScopeAccess: {str(e)}")
            return False
