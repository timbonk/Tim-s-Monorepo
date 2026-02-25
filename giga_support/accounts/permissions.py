from rest_framework.permissions import BasePermission

from constants import JOBS_AUTH_HEADERS, AGENTS_AUTH_HEADERS, ANALYTICS_AUTH_HEADERS
from logger import Backend
from .team_access import resolve_and_enforce_team, enforce_org_roles


SERVICE_AUTH_HEADERS = {
    'jobs': JOBS_AUTH_HEADERS['Authorization'],
    'agents': AGENTS_AUTH_HEADERS['Authorization'],
    'analytics': ANALYTICS_AUTH_HEADERS['Authorization'],
}


def require_service_auth(allowed_services: set[str]):
    """Factory that creates a permission class for service-to-service auth.

    Args:
        allowed_services: Set of allowed service names ('jobs', 'agents')

    Usage:
        @permission_classes([require_service_auth({'jobs'})])
        @permission_classes([require_service_auth({'jobs', 'agents'})])
    """
    allowed_tokens = {SERVICE_AUTH_HEADERS[s] for s in allowed_services}

    class HasServiceAuth(BasePermission):
        message = "Unauthorized"

        def has_permission(self, request, view):
            auth_header = request.headers.get('Authorization')

            if auth_header not in allowed_tokens:
                client_ip = request.META.get('HTTP_X_FORWARDED_FOR', request.META.get('REMOTE_ADDR', 'unknown'))
                auth_parts = auth_header.split() if auth_header else []
                auth_type = auth_parts[0] if auth_parts else 'missing'
                Backend.error(
                    f"Unauthorized service request to {request.path} - "
                    f"auth: {auth_type}, ip: {client_ip}, allowed: {allowed_services}"
                )
                return False
            return True

    return HasServiceAuth


class HasValidTeamAccess(BasePermission):
    """DRF permission that enforces team access via X-Team-Id header."""

    message = "Access denied for requested team"

    def has_permission(self, request, view):
        resolved_team, error_response = resolve_and_enforce_team(request)
        if error_response is not None:
            # DRF evaluates has_permission; we cannot directly return a response.
            # Store a flag for view code (optional) and deny permission.
            request._team_access_denied = True  # type: ignore[attr-defined]
            return False

        setattr(request, 'resolved_team', resolved_team)
        return True


def require_org_roles(allowed_roles):
    class HasOrgRoleAccess(BasePermission):
        message = "Insufficient role"

        def has_permission(self, request, view):
            error_response = enforce_org_roles(request, allowed_roles)
            if error_response is not None:
                return False
            return True

    return HasOrgRoleAccess
