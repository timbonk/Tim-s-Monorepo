from typing import Iterable, Optional, Tuple

from django.http import JsonResponse

from accounts.services import TeamService
from auth.types import AuthRole
from auth.utils import get_user_org_info
from logger import Backend

X_TEAM_ID_HEADER = 'X-Team-Id'


def resolve_and_enforce_team(request) -> Tuple[Optional[object], Optional[JsonResponse]]:
    """
    Resolve user's active team from X-Team-Id header and validate membership via DB.
    
    Flow:
    1. Read team_id from X-Team-Id header
    2. If header provided → validate user has access to that team
    3. If no header → fall back to user's default team
    
    Returns (resolved_team, error_response). If error_response is not None, return it from the view.
    """
    user_info = get_user_org_info(request.propelauth_user)
    # Cache for downstream views to avoid re-fetching
    try:
        setattr(request, 'user_org_info', user_info)
    except Exception:
        pass
    if user_info.get('error'):
        return None, JsonResponse({"error": "User not found"}, status=401)

    user_id = user_info['user_id']
    org_id = user_info['org_id']
    
    # Get team_id from header
    header_team_id = request.headers.get(X_TEAM_ID_HEADER)
    
    if header_team_id:
        # Header provided - strict validation: user must have access to this specific team.
        # TeamService.get_user_active_team checks membership, but falls back to default if failed.
        resolved_team = TeamService.get_user_active_team(
            user_id=user_id,
            org_id=org_id,
            client_team_id=header_team_id,
        )

        # Ensure we got the team we asked for (no fallback)
        if not resolved_team or str(resolved_team.id) != str(header_team_id):
            Backend.warning(f"Team access denied: user={user_id} not member of team={header_team_id}")
            return None, JsonResponse({"error": "Not a member of this team"}, status=403)
            
        return resolved_team, None

    # No header provided - fall back to user's default team
    resolved_team = TeamService.get_user_active_team(
        user_id=user_id,
        org_id=org_id,
        client_team_id=None, 
    )
    
    return resolved_team, None



def enforce_org_roles(request, allowed_roles: Iterable[AuthRole]) -> Optional[JsonResponse]:
    """
    Enforce that the user's org role is in allowed_roles. Caches request.user_org_info.

    Returns:
        Optional[JsonResponse]: Error response if unauthorized, otherwise None.
    """
    user_info = get_user_org_info(request.propelauth_user)
    try:
        setattr(request, 'user_org_info', user_info)
    except Exception:
        pass
    if user_info.get('error'):
        return JsonResponse({"error": "User not found"}, status=401)
    role = user_info.get('role')
    if role not in set(allowed_roles):
        return JsonResponse({"error": "Access denied"}, status=403)
    return None
