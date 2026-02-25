import traceback

from accounts.constants import DEFAULT_TEAM_NAME
from accounts.models import Team, TeamMembership
from accounts.services import TeamService
from accounts.types import AvailableTeam, SessionTeamInfo
from logger import Backend
from propelauth_django_rest_framework import init_auth
from shared.utils.vault import get_secret

from .types import AuthRole


class TempClass:
    def IsUserAuthenticated(self, request):
        return False

try:
    auth = init_auth(
        auth_url=get_secret('AUTH_URL'),
        api_key=get_secret('AUTH_API_KEY')
    )
except Exception as e:
    print(e)
    auth = TempClass()

def extract_bearer_token(auth_header: str) -> str | None:
    """
    Safely extracts the bearer token from an Authorization header.
    
    Args:
        auth_header (str): The Authorization header value
        
    Returns:
        str | None: The token if valid, None if malformed
        
    Examples:
        extract_bearer_token("Bearer abc123") -> "abc123"
        extract_bearer_token("Bearer ") -> None
        extract_bearer_token("Bearer") -> None
        extract_bearer_token("") -> None
    """
    if not auth_header or not auth_header.startswith("Bearer "):
        return None
    
    # Split and validate token exists
    auth_parts = auth_header.split(maxsplit=1)
    if len(auth_parts) < 2 or not auth_parts[1].strip():
        return None
        
    return auth_parts[1]

def get_user_org_info(user):
    """
    Retrieves the organization name, organization ID, user ID, and team info from the user object.

    Args:
        user: The propelauth user object.

    Returns:
        dict: A dictionary containing 'org_name', 'org_id', 'user_id', 'is_write_access', and 'team_info'.
              The team_info includes default team information for session management.
    """
    active_org = user.get_active_org()
    if active_org:
        org = user.get_org(active_org.org_id)
        if org:
            # Check role hierarchy: Internal Owner => Owner => Admin => Member
            if org.user_is_role(AuthRole.INTERNAL_OWNER):
                role = AuthRole.INTERNAL_OWNER
            elif org.user_is_role(AuthRole.OWNER):
                role = AuthRole.OWNER
            elif org.user_is_role(AuthRole.ADMIN):
                role = AuthRole.ADMIN
            else:
                role = AuthRole.MEMBER
            
            is_write_access = role in [AuthRole.INTERNAL_OWNER, AuthRole.OWNER, AuthRole.ADMIN]
            
            # Build a display name for the user – fall back to email if names are absent
            user_name = f"{getattr(user, 'first_name', '')} {getattr(user, 'last_name', '')}".strip()
            if not user_name:
                user_name = getattr(user, 'email', '')
            user_email = getattr(user, 'email', '')
            
            # Ensure user is added to default team during authentication
            _ensure_user_in_default_team(user.user_id, active_org.org_id, user_name=user_name, user_email=user_email)
            
            # Also ensure all existing team memberships have populated user info
            _populate_user_info_for_memberships(user.user_id, active_org.org_id, user_name=user_name, user_email=user_email)
            
            # Get team info for session (default team + available teams)
            team_info = _get_session_team_info(user.user_id, active_org.org_id)
            
            org_info = {
                'org_name': active_org.org_name,
                'org_id': active_org.org_id,
                'user_id': user.user_id,
                'user_name': user_name,
                'role': role,
                'is_write_access': is_write_access,
                # Add team info to session (default team + available teams)
                'team_info': team_info
            }
            return org_info
    
    return {'error': 'User has no active organization'}

def _ensure_user_in_default_team(user_id: str, org_id: str, user_name: str, user_email: str) -> bool:
    """
    Private helper function to ensure user is added to default team during authentication.
    This is called from get_user_org_info to centralize team membership management.
    
    Returns:
        bool: True if user was added or already exists, False if no default team exists
    """
    try:
        
        # Get default team for this org
        default_team = Team.objects.filter(org_id=org_id, is_default=True).first()
        if not default_team:
            # This might happen during migrations or for very new orgs
            return False
        
        # Add user to default team if not already a member
        membership, created = TeamMembership.objects.get_or_create(
            team=default_team,
            user_id=user_id,
            defaults={
                'user_name': user_name,
                'user_email': user_email
            }
        )
        
        # Update user details if membership already exists but fields are empty
        if not created and (not membership.user_name or not membership.user_email):
            if not membership.user_name:
                membership.user_name = user_name
            if not membership.user_email:
                membership.user_email = user_email
            membership.save(update_fields=['user_name', 'user_email'])
        
        if created:
            Backend.info(f"Added user {user_id} to default team during authentication for org {org_id}")
        
        return True
        
    except Exception as e:
        Backend.error(f"Error ensuring user {user_id} in default team during authentication for org {org_id}: {str(e)}")
        # Don't block authentication due to team errors
        return False

def _populate_user_info_for_memberships(user_id: str, org_id: str, user_name: str, user_email: str) -> None:
    """
    Helper function to populate user_name and user_email for all team memberships
    where these fields are empty. Called during authentication to backfill data.
    """
    try:
        # Import here to avoid circular imports  
        from django.db import models
        
        # Find all memberships for this user in this org where name/email are missing
        memberships_to_update = TeamMembership.objects.filter(
            team__org_id=org_id,
            user_id=user_id
        ).filter(
            models.Q(user_name__isnull=True) | models.Q(user_name='') |
            models.Q(user_email__isnull=True) | models.Q(user_email='')
        )
        
        if memberships_to_update.exists():
            # Update all memberships that need it
            updated_count = 0
            for membership in memberships_to_update:
                fields_to_update = []
                
                if not membership.user_name:
                    membership.user_name = user_name
                    fields_to_update.append('user_name')
                    
                if not membership.user_email:
                    membership.user_email = user_email
                    fields_to_update.append('user_email')
                
                if fields_to_update:
                    membership.save(update_fields=fields_to_update)
                    updated_count += 1
            
            if updated_count > 0:
                Backend.info(f"Updated user info for {updated_count} team memberships for user {user_id} in org {org_id}")
                
    except Exception as e:
        Backend.error(f"Error populating user info for memberships for user {user_id} in org {org_id}: {str(e)}")

def _get_session_team_info(user_id: str, org_id: str) -> dict:
    """
    Get team context information for user session.
    
    This provides:
    1. Default team info (fallback when frontend doesn't specify a team)
    2. List of available teams user can switch between
    
    The frontend manages which team is "active" - this is just session data.
    
    Returns:
        dict: Default team + available teams list
    """
    try:
        
        # Get default team for this org (fallback team)
        default_team = Team.objects.filter(org_id=org_id, is_default=True).first()
        
        # Get all teams the user is a member of (for team switching)
        user_teams = TeamService.get_user_teams(user_id, org_id)
        available_teams = []
        
        for team in user_teams:
            available_team = AvailableTeam(
                id=str(team.id),
                name=team.name,
                description=team.description or "",
                is_default=team.is_default,
                member_count=team.memberships.count(),
                created_at=team.created_at.isoformat(),
                git_sync_enabled=team.git_sync_enabled
            )
            available_teams.append(available_team)
        
        if default_team:
            session_info = SessionTeamInfo(
                default_team_id=str(default_team.id),
                default_team_name=default_team.name,
                available_teams=available_teams
            )
        else:
            # Fallback if no default team exists
            session_info = SessionTeamInfo(
                default_team_id=None,
                default_team_name=DEFAULT_TEAM_NAME,
                available_teams=available_teams
            )
        
        return session_info.model_dump()
        
    except Exception as e:
        Backend.error(f"Error getting session team info for user {user_id} in org {org_id}: {str(e)}")
        # Return safe fallback
        fallback_info = SessionTeamInfo(
            default_team_id=None,
            default_team_name=DEFAULT_TEAM_NAME,
            available_teams=[]
        )
        return fallback_info.model_dump()

def get_org_users(org_id: str) -> list[dict]:
    """
    Retrieves all users in an organization with their user IDs and names.

    Args:
        org_id (str): The organization ID to get users for.

    Returns:
        list[dict]: A list of dictionaries containing 'user_id' and 'user_name' for each user.
    """
    try:
        # Get all users in the organization using PropelAuth API
        response = auth.fetch_users_in_org(
            org_id=org_id,
            include_orgs=False,
            page_size=100,  # Get a reasonable number of users
            page_number=0
        )
        
        users = []
        # The response contains a 'users' key with an array of user objects
        for user in response.get('users', []):
            user_name = f"{user.get('first_name', '')} {user.get('last_name', '')}".strip()
            if not user_name:
                user_name = user.get('email', 'Unknown User')
            
            users.append({
                'user_id': user.get('user_id'),
                'user_name': user_name
            })
        
        return users
    except Exception as e:
        print(f"Error fetching users for org {org_id}: {str(e)}, traceback: {traceback.format_exc()}")
        return []
    
def validate_authorization(authorization: str, org_id: str | None = None) -> tuple[bool, str | None, dict | None]:
    """
    Validates the authorization header against both API key and auth token.

    This function supports two types of authentication:
    1. API Key Authentication: Used for server-to-server or programmatic API access
    2. Access Token Authentication: Used when a user is logged in through the frontend
       and has a valid session token

    Behavior for org validation:
    - If `org_id` is provided and non-empty, enforce that the authenticated principal belongs to that org.
    - If `org_id` is None or an empty string, do not enforce the org check. For API keys, the returned
      metadata will include the org and callers can derive it.

    Args:
        authorization (str): The authorization header value. Can be either an API key
            or an access token from the frontend.
        org_id (str | None): The organization ID to validate against. Optional.

    Returns:
        tuple[bool, str | None, dict | None]:
            - bool: True if authentication is successful, False otherwise
            - str | None: Error message if authentication fails, None if successful
            - dict | None: User/API key metadata if authentication is successful, None otherwise
    """
    if not authorization:
        return False, "Unauthorized", None

    try:
        # Try API key first
        data = auth.validate_api_key(authorization)

        # Validate org membership only if an org_id was provided
        if org_id and data.org.org_id != org_id:
            return False, "Unauthorized - Invalid organization", None
            
        return True, None, data

    except Exception:
        try:
            # Try auth token if API key fails
            # Note: We do not enforce org membership here if org_id is provided
            data = auth.validate_access_token_and_get_user(authorization)
            if org_id:
                active_org = data.get_active_org()
                if not active_org or active_org.org_id != org_id:
                    return False, "Unauthorized - Invalid organization", None
            return True, None, data

        except Exception as token_error:
            print(f"Error validating auth token: {str(token_error)}, traceback: {traceback.format_exc()}")
            return False, "Unauthorized", None
