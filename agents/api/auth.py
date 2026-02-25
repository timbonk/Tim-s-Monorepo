import os
import traceback

import httpx
from fastapi import Depends, Header, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from propelauth_py import init_base_async_auth
from pydantic import BaseModel
from shared.utils.vault import get_secret

from clients.giga_support_client import GigaSupportClient
from logger import GlobalLogger
from utils.ip_utils import get_client_ip, ip_matches_whitelist

is_local = os.environ.get('ENV') == 'local'

# Use async PropelAuth client with httpx (has proper timeout support)
auth = init_base_async_auth(
    get_secret("AUTH_URL"),
    get_secret("AUTH_API_KEY"),
    httpx_client=httpx.AsyncClient(timeout=httpx.Timeout(5.0)),
)

security = HTTPBearer()

class AuthenticatedUser(BaseModel):
    """Unified auth result for both API keys and access tokens."""
    org_id: str
    user_id: str | None = None

class AuthResult(BaseModel):
    """Result of authentication attempt (for non-Depends usage)."""
    authenticated: bool
    error_message: str | None = None
    user: AuthenticatedUser | None = None

async def _check_ip_whitelist(org_id: str, client_ip: str | None) -> str | None:
    """
    Check IP whitelist for orgs that require it.
    Returns error message if blocked, None if allowed.
    """
    if is_local:
        return None

    try:
        whitelisted_enabled, whitelisted_ips = await GigaSupportClient.get_whitelisted_ips(org_id)
        if not whitelisted_enabled:
            return None

        if not client_ip:
            return "Unauthorized - Missing client IP"

        if whitelisted_ips and not ip_matches_whitelist(client_ip, whitelisted_ips):
            GlobalLogger.warning(
                "IP not whitelisted",
                extra={"client_ip": client_ip, "org_id": org_id},
            )
            return "Unauthorized - IP not whitelisted"

        return None
    except Exception as e:
        # Fail-open to avoid blocking legitimate traffic if service unavailable
        GlobalLogger.warning(
            "Error verifying IP whitelist",
            extra={"error": str(e), "org_id": org_id, "client_ip": client_ip},
        )
        return None

async def _validate_auth(
    authorization: str,
    required_org_id: str | None = None,
    client_ip: str | None = None,
) -> AuthResult:
    """
    Core auth validation logic. Tries API key first, then access token.
    Checks IP whitelist for applicable orgs.

    Args:
        authorization: The bearer token (API key or access token)
        required_org_id: If provided, validates the token belongs to this org
        client_ip: Client IP for whitelist checking

    Returns:
        AuthResult with authenticated status and user info if successful
    """
    if not authorization:
        return AuthResult(authenticated=False, error_message="Unauthorized")

    # Strip "Bearer " prefix (if present) just for format detection
    raw_token = authorization.removeprefix("Bearer ").removeprefix("bearer ")

    # JWTs start with "eyJ" (base64-encoded '{"'), API keys are hex
    is_jwt = raw_token.startswith("eyJ")

    try:
        if is_jwt:
            # Validate as access token
            data = await auth.validate_access_token_and_get_user_with_org(
                authorization,
                required_org_id=required_org_id
            )
            org_id = data.org_member_info.org_id
            user_id = data.user_id
        else:
            # Validate as API key
            data = await auth.validate_api_key(authorization)
            if not data.org:
                return AuthResult(
                    authenticated=False,
                    error_message="API key must be org-scoped"
                )
            org_id = data.org.org_id
            user_id = getattr(data.user, 'user_id', None) if hasattr(data, 'user') else None

            if required_org_id and org_id != required_org_id:
                return AuthResult(
                    authenticated=False,
                    error_message="Unauthorized - Invalid organization"
                )

            # IP whitelist check for API keys only
            ip_error = await _check_ip_whitelist(org_id, client_ip)
            if ip_error:
                return AuthResult(authenticated=False, error_message=ip_error)

        return AuthResult(
            authenticated=True,
            user=AuthenticatedUser(org_id=org_id, user_id=user_id)
        )

    except Exception as e:
        GlobalLogger.warning(
            "Error validating auth token",
            extra={"error": str(e), "traceback": traceback.format_exc()},
        )
        return AuthResult(authenticated=False, error_message="Unauthorized")

# FastAPI Dependencies

async def require_auth(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> AuthenticatedUser:
    """
    FastAPI dependency that requires authentication.
    Validates API key or access token, checks IP whitelist.

    Usage:
        @router.post("/endpoint")
        async def my_endpoint(user: AuthenticatedUser = Depends(require_auth)):
            org_id = user.org_id
    """
    client_ip = get_client_ip(request)
    result = await _validate_auth(credentials.credentials, client_ip=client_ip)

    if not result.authenticated or not result.user:
        raise HTTPException(status_code=401, detail=result.error_message or "Unauthorized")

    return result.user

# Function-based auth (for conditional auth scenarios)

async def validate_authorization(
    authorization: str,
    org_id: str | None = None,
    client_ip: str | None = None,
) -> AuthResult:
    """
    Validate authorization for cases where Depends can't be used
    (e.g., conditional auth based on agent.is_public).

    Args:
        authorization: The bearer token
        org_id: Required org ID to validate against
        client_ip: Client IP for whitelist checking

    Returns:
        AuthResult with authenticated status and user info

    Usage:
        auth_result = await validate_authorization(token, org_id, client_ip)
        if not auth_result.authenticated:
            return Response(status_code=401, content=auth_result.error_message)
        # Use auth_result.user.org_id if needed
    """
    return await _validate_auth(authorization, required_org_id=org_id, client_ip=client_ip)


# Internal service-to-service authentication
# Auth headers for different internal services (matches GS pattern)
# Format: "Authorization: Bearer <token>"
# Note: Both jobs and giga_support currently use the same token (BACKEND_TO_AGENTS_TOKEN)
# This can be split into separate tokens if needed for finer-grained access control
_BACKEND_TO_AGENTS_TOKEN = get_secret("BACKEND_TO_AGENTS_TOKEN")

# Only add valid headers (token must be non-empty string)
SERVICE_AUTH_HEADERS = {}
if _BACKEND_TO_AGENTS_TOKEN:
    SERVICE_AUTH_HEADERS["jobs"] = f"Bearer {_BACKEND_TO_AGENTS_TOKEN}"
    SERVICE_AUTH_HEADERS["giga_support"] = f"Bearer {_BACKEND_TO_AGENTS_TOKEN}"


def require_service_auth(allowed_services: set[str]):
    """Factory that creates a FastAPI Security dependency for service-to-service auth.

    Checks Authorization header for "Bearer <token>" (matches GS pattern).

    Args:
        allowed_services: Set of allowed service names ('jobs', 'giga_support')

    Usage:
        @router.post("/internal-endpoint")
        async def my_internal_endpoint(
            request: MyRequest,
            _: str = Security(require_service_auth({'jobs'}))
        ):
            ...

        # Multiple services allowed:
        @router.post("/shared-endpoint")
        async def shared_endpoint(
            _: str = Security(require_service_auth({'jobs', 'giga_support'}))
        ):
            ...
    """
    if not _BACKEND_TO_AGENTS_TOKEN:
        async def _no_token_configured(authorization: str = Header(None)) -> str:
            GlobalLogger.error(f"No valid tokens configured for services: {allowed_services}")
            raise HTTPException(status_code=500, detail="Server auth not configured")
        return _no_token_configured

    # Build set of valid auth headers for allowed services
    allowed_headers = {
        SERVICE_AUTH_HEADERS[s]
        for s in allowed_services
        if s in SERVICE_AUTH_HEADERS
    }

    async def _verify_service_auth(authorization: str = Header(None)) -> str:
        """Verify service-to-service authentication via Authorization header."""
        if not authorization:
            GlobalLogger.warning(
                "Internal request missing Authorization header",
                extra={"allowed_services": list(allowed_services)},
            )
            raise HTTPException(status_code=401, detail="Missing authentication header")

        if authorization not in allowed_headers:
            GlobalLogger.warning(
                "Invalid service auth attempt",
                extra={"allowed_services": list(allowed_services)},
            )
            raise HTTPException(status_code=401, detail="Unauthorized")

        # Return the service name for logging
        for service, header in SERVICE_AUTH_HEADERS.items():
            if header == authorization:
                return service
        return "unknown"

    return _verify_service_auth
