import os
import re
import secrets
import time
from dataclasses import dataclass
from typing import Any, Optional

import jwt
from fastapi import FastAPI, Header, Request
from fastapi.middleware.cors import CORSMiddleware

# Defaults are valid UUIDs so propelauth-py helpers that validate IDs still work.
DEFAULT_USER_ID = os.getenv("PROPELAUTH_DEFAULT_USER_ID", "b52a4bc5-3346-4a85-8c0d-9f1bb7e3b03a")
DEFAULT_ORG_ID = os.getenv("PROPELAUTH_DEFAULT_ORG_ID", "f7d83568-5f58-4ea3-a6f8-a0f3fe42a410")
DEFAULT_EMAIL = os.getenv("PROPELAUTH_DEFAULT_EMAIL", "local@example.com")
DEFAULT_FIRST_NAME = os.getenv("PROPELAUTH_DEFAULT_FIRST_NAME", "Local")
DEFAULT_LAST_NAME = os.getenv("PROPELAUTH_DEFAULT_LAST_NAME", "User")
DEFAULT_ORG_NAME = os.getenv("PROPELAUTH_DEFAULT_ORG_NAME", "Local Organization")
DEFAULT_ROLE = os.getenv("PROPELAUTH_DEFAULT_ROLE", "Owner")
TOKEN_TTL_SECONDS = int(os.getenv("PROPELAUTH_TOKEN_TTL_SECONDS", str(60 * 60 * 8)))
ISSUER = os.getenv("PROPELAUTH_ISSUER", "https://propelauth-mock-tls")
_cors_origins = os.getenv(
    "PROPELAUTH_CORS_ALLOWED_ORIGINS",
    "http://localhost:3000,http://127.0.0.1:3000",
)
CORS_ALLOWED_ORIGINS = [origin.strip() for origin in _cors_origins.split(",") if origin.strip()]

_PRIVATE_KEY_PATH = os.getenv("PROPELAUTH_PRIVATE_KEY_PATH", "/app/keys/propelauth-mock-tls.key")
_PUBLIC_KEY_PATH = os.getenv("PROPELAUTH_PUBLIC_KEY_PATH", "/app/keys/propelauth-mock-tls.pub.pem")

with open(_PRIVATE_KEY_PATH, "r", encoding="utf-8") as f:
    PRIVATE_KEY_PEM = f.read()

with open(_PUBLIC_KEY_PATH, "r", encoding="utf-8") as f:
    PUBLIC_KEY_PEM = f.read()

_api_keys: dict[str, dict[str, Any]] = {}


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "local-organization"


def _normalize_role(role: str) -> str:
    normalized = (role or "").strip().lower()
    role_map = {
        "member": "Member",
        "admin": "Admin",
        "owner": "Owner",
        "internal owner": "Internal Owner",
        "internal_owner": "Internal Owner",
        "internal-owner": "Internal Owner",
    }
    return role_map.get(normalized, DEFAULT_ROLE)


def _inherited_roles(role: str) -> list[str]:
    if role == "Member":
        return ["Member"]
    if role == "Admin":
        return ["Member", "Admin"]
    if role == "Owner":
        return ["Member", "Admin", "Owner"]
    if role == "Internal Owner":
        return ["Member", "Admin", "Owner", "Internal Owner"]
    return ["Member", "Admin", "Owner"]


@dataclass
class Identity:
    user_id: str
    email: str
    first_name: str
    last_name: str
    org_id: str
    org_name: str
    role: str


class AuthInput:
    HEADER_USER_ID = "x-mock-user-id"
    HEADER_EMAIL = "x-mock-email"
    HEADER_FIRST_NAME = "x-mock-first-name"
    HEADER_LAST_NAME = "x-mock-last-name"
    HEADER_ORG_ID = "x-mock-org-id"
    HEADER_ORG_NAME = "x-mock-org-name"
    HEADER_ROLE = "x-mock-role"


def _identity_from_request(request: Request, active_org_id: Optional[str] = None) -> Identity:
    headers = request.headers
    role = _normalize_role(headers.get(AuthInput.HEADER_ROLE, DEFAULT_ROLE))

    return Identity(
        user_id=headers.get(AuthInput.HEADER_USER_ID, DEFAULT_USER_ID),
        email=headers.get(AuthInput.HEADER_EMAIL, DEFAULT_EMAIL),
        first_name=headers.get(AuthInput.HEADER_FIRST_NAME, DEFAULT_FIRST_NAME),
        last_name=headers.get(AuthInput.HEADER_LAST_NAME, DEFAULT_LAST_NAME),
        org_id=active_org_id or headers.get(AuthInput.HEADER_ORG_ID, DEFAULT_ORG_ID),
        org_name=headers.get(AuthInput.HEADER_ORG_NAME, DEFAULT_ORG_NAME),
        role=role,
    )


def _org_member_info(identity: Identity) -> dict[str, Any]:
    return {
        "org_id": identity.org_id,
        "org_name": identity.org_name,
        "org_metadata": {},
        "url_safe_org_name": _slugify(identity.org_name),
        "user_role": identity.role,
        "inherited_user_roles_plus_current_role": _inherited_roles(identity.role),
        "user_permissions": [],
        "org_role_structure": "single_role_in_hierarchy",
        "additional_roles": [],
    }


def _user_metadata(identity: Identity) -> dict[str, Any]:
    return {
        "user_id": identity.user_id,
        "email": identity.email,
        "email_confirmed": True,
        "has_password": True,
        "username": None,
        "first_name": identity.first_name,
        "last_name": identity.last_name,
        "locked": False,
        "enabled": True,
        "mfa_enabled": False,
        "can_create_orgs": True,
        "created_at": int(time.time()) - 3600,
        "last_active_at": int(time.time()),
        "org_id_to_org_info": {
            identity.org_id: {
                "org_id": identity.org_id,
                "org_name": identity.org_name,
                "metadata": {},
            }
        },
        "metadata": {},
        "properties": {},
    }


def _claims(identity: Identity) -> dict[str, Any]:
    now = int(time.time())
    org_member_info = _org_member_info(identity)
    return {
        "user_id": identity.user_id,
        "email": identity.email,
        "first_name": identity.first_name,
        "last_name": identity.last_name,
        "properties": {},
        "active_org_id": identity.org_id,
        "org_member_info": org_member_info,
        "org_id_to_org_member_info": {
            identity.org_id: org_member_info,
        },
        "iat": now - 1,
        "exp": now + TOKEN_TTL_SECONDS,
        "iss": ISSUER,
    }


def _mint_access_token(identity: Identity) -> tuple[str, int]:
    claims = _claims(identity)
    token = jwt.encode(claims, PRIVATE_KEY_PEM, algorithm="RS256")
    return token, claims["exp"]


def _org_from_api_key(identity: Identity) -> dict[str, Any]:
    return {
        "org_id": identity.org_id,
        "org_name": identity.org_name,
        "metadata": {},
    }


def _api_key_validation_response(identity: Identity) -> dict[str, Any]:
    return {
        "metadata": {},
        "org": _org_from_api_key(identity),
        "user": _user_metadata(identity),
        "user_in_org": _org_member_info(identity),
    }


app = FastAPI(title="PropelAuth Local Emulator", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/v1/token_verification_metadata")
def token_verification_metadata() -> dict[str, str]:
    return {"verifier_key_pem": PUBLIC_KEY_PEM}


@app.get("/api/v1/refresh_token")
def refresh_token(request: Request, active_org_id: Optional[str] = None) -> dict[str, Any]:
    identity = _identity_from_request(request, active_org_id=active_org_id)
    token, exp = _mint_access_token(identity)

    return {
        "access_token": token,
        "expires_at_seconds": exp,
        "user": _user_metadata(identity),
        "org_id_to_org_member_info": {
            identity.org_id: _org_member_info(identity),
        },
    }


@app.post("/api/backend/v1/end_user_api_keys/validate")
def validate_end_user_api_key(request: Request) -> dict[str, Any]:
    identity = _identity_from_request(request)
    return _api_key_validation_response(identity)


@app.post("/api/backend/v1/validate_api_key")
def validate_legacy_api_key(request: Request) -> dict[str, Any]:
    identity = _identity_from_request(request)
    return {
        "org": {
            "org_id": identity.org_id,
            "org_name": identity.org_name,
            "user_assigned_role": identity.role,
        },
        "user": {
            "user_id": identity.user_id,
            "email": identity.email,
        },
    }


@app.get("/api/backend/v1/org/{org_id}")
def fetch_org(org_id: str, request: Request) -> dict[str, Any]:
    identity = _identity_from_request(request, active_org_id=org_id)
    return {
        "org_id": identity.org_id,
        "org_name": identity.org_name,
        "name": identity.org_name,
        "metadata": {},
    }


@app.post("/api/backend/v1/fetch_org")
def fetch_org_legacy(request: Request) -> dict[str, Any]:
    identity = _identity_from_request(request)
    return {
        "org_id": identity.org_id,
        "org_name": identity.org_name,
        "name": identity.org_name,
        "metadata": {},
    }


@app.get("/api/backend/v1/user/org/{org_id}")
def fetch_users_in_org(org_id: str, request: Request, page_size: int = 10, page_number: int = 0) -> dict[str, Any]:
    identity = _identity_from_request(request, active_org_id=org_id)
    return {
        "users": [
            {
                "user_id": identity.user_id,
                "email": identity.email,
                "first_name": identity.first_name,
                "last_name": identity.last_name,
            }
        ],
        "total_users": 1,
        "current_page": page_number,
        "page_size": page_size,
        "has_more_results": False,
    }


@app.get("/api/backend/v1/user/{user_id}")
def fetch_user_by_id(user_id: str, request: Request) -> dict[str, Any]:
    identity = _identity_from_request(request)
    return {
        **_user_metadata(identity),
        "user_id": user_id,
    }


@app.post("/api/backend/v1/end_user_api_keys")
def create_api_key(request: Request) -> dict[str, Any]:
    identity = _identity_from_request(request)
    api_key_id = secrets.token_hex(16)
    api_key_token = f"local_{api_key_id}"
    created_at = int(time.time())
    key_record = {
        "api_key_id": api_key_id,
        "api_key_token": api_key_token,
        "created_at": created_at,
        "expires_at_seconds": created_at + TOKEN_TTL_SECONDS,
        "metadata": {},
        "org_id": identity.org_id,
        "user_id": identity.user_id,
    }
    _api_keys[api_key_id] = key_record
    return key_record


@app.get("/api/backend/v1/end_user_api_keys")
def list_api_keys(page_size: int = 10, page_number: int = 0) -> dict[str, Any]:
    keys = list(_api_keys.values())
    return {
        "api_keys": keys,
        "total_api_keys": len(keys),
        "current_page": page_number,
        "page_size": page_size,
        "has_more_results": False,
    }


@app.get("/api/backend/v1/end_user_api_keys/archived")
def list_archived_api_keys(page_size: int = 10, page_number: int = 0) -> dict[str, Any]:
    return {
        "api_keys": [],
        "total_api_keys": 0,
        "current_page": page_number,
        "page_size": page_size,
        "has_more_results": False,
    }


@app.get("/api/backend/v1/end_user_api_keys/{api_key_id}")
def get_api_key(api_key_id: str) -> dict[str, Any]:
    return _api_keys.get(
        api_key_id,
        {
            "api_key_id": api_key_id,
            "created_at": int(time.time()) - 600,
            "expires_at_seconds": int(time.time()) + TOKEN_TTL_SECONDS,
            "metadata": {},
            "org_id": DEFAULT_ORG_ID,
            "user_id": DEFAULT_USER_ID,
        },
    )


@app.patch("/api/backend/v1/end_user_api_keys/{api_key_id}")
def update_api_key(api_key_id: str) -> dict[str, bool]:
    if api_key_id not in _api_keys:
        _api_keys[api_key_id] = {
            "api_key_id": api_key_id,
            "created_at": int(time.time()),
            "expires_at_seconds": int(time.time()) + TOKEN_TTL_SECONDS,
            "metadata": {},
            "org_id": DEFAULT_ORG_ID,
            "user_id": DEFAULT_USER_ID,
        }
    return {"success": True}


@app.delete("/api/backend/v1/end_user_api_keys/{api_key_id}")
def delete_api_key(api_key_id: str) -> dict[str, bool]:
    _api_keys.pop(api_key_id, None)
    return {"success": True}


@app.post("/api/backend/v1/validate_access_token_and_get_user")
def validate_access_token_and_get_user(request: Request) -> dict[str, Any]:
    identity = _identity_from_request(request)
    return {
        "user_id": identity.user_id,
        "email": identity.email,
        "active_org_id": identity.org_id,
        "org_id_to_org_member_info": {
            identity.org_id: _org_member_info(identity),
        },
    }


@app.post("/api/backend/v1/validate_access_token_and_get_user_with_org")
def validate_access_token_and_get_user_with_org(request: Request) -> dict[str, Any]:
    identity = _identity_from_request(request)
    return {
        "user_id": identity.user_id,
        "email": identity.email,
        "org_member_info": _org_member_info(identity),
    }


@app.post("/api/backend/v1/fetch_user_metadata_by_user_id")
def fetch_user_metadata_by_user_id(request: Request) -> dict[str, Any]:
    identity = _identity_from_request(request)
    return {
        "user_id": identity.user_id,
        "user_metadata": {
            "first_name": identity.first_name,
            "last_name": identity.last_name,
            "email": identity.email,
        },
    }


@app.api_route("/{path_name:path}", methods=["GET", "POST", "PATCH", "PUT", "DELETE"])
def fallback(path_name: str, authorization: Optional[str] = Header(default=None)) -> dict[str, Any]:
    # Keep local dev resilient when less-common endpoints are hit.
    return {
        "path": f"/{path_name}",
        "authorization_present": bool(authorization),
        "ok": True,
    }
