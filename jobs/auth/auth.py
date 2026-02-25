import traceback
from typing import Optional

import httpx
from propelauth_py import init_base_async_auth
from shared.utils.vault import get_secret

from logger import GlobalLogger

_auth = init_base_async_auth(
    get_secret("AUTH_URL"),
    get_secret("AUTH_API_KEY"),
    httpx_client=httpx.AsyncClient(timeout=httpx.Timeout(5.0)),
)


class AuthError(Exception):
    pass


async def validate_org_api_key(authorization: Optional[str]) -> str:
    """Validate an org API key and return org_id."""
    if not authorization:
        raise AuthError("Unauthorized")

    try:
        data = await _auth.validate_api_key(authorization)
        return data.org.org_id
    except Exception as e:
        GlobalLogger.warning("Error validating API key", extra={"error": str(e), "traceback": traceback.format_exc()})
        raise AuthError("Unauthorized")


async def validate_user_token(authorization: Optional[str], org_id: Optional[str] = None) -> str:
    """Validate a user access token and return org_id.

    When *org_id* is provided, also verifies the user belongs to that org.
    """
    if not authorization:
        raise AuthError("Unauthorized")

    try:
        # PropelAuth exposes token validation as synchronous methods (local JWT
        # verification) — no network calls, safe to call directly.
        if org_id:
            _auth.validate_access_token_and_get_user_with_org(authorization, org_id)
            return org_id

        user = _auth.validate_access_token_and_get_user(authorization)
        org = user.get_active_org()
        if not org:
            raise AuthError("No active organization")
        return org.org_id
    except AuthError:
        raise
    except Exception as e:
        GlobalLogger.warning("Error validating user token", extra={"error": str(e), "traceback": traceback.format_exc()})
        raise AuthError("Unauthorized")
