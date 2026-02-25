
from accounts.models import Team
from accounts.permissions import HasValidTeamAccess, require_org_roles, require_service_auth
from auth.types import AuthRole
from auth.utils import auth, get_user_org_info
from botocore.exceptions import ClientError
from django.http import JsonResponse
from logger import Backend
from rest_framework.decorators import api_view, permission_classes
from shared.utils.audit import get_audit_metadata

from .serializers import (
    SecretAuditLogSerializer,
    SecretCreateSerializer,
    SecretRotateSerializer,
    TeamSecretSerializer,
)

from .aws_manager import get_team_secrets_manager
from .models import SecretStatus
from .resolver import SecretResolver
from .services import SecretService


@api_view(["GET"])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def list_secrets(request):
    """List all secrets for the team.

    Query params:
        include_disabled: Include disabled secrets (default: false)
    """
    try:
        team = request.resolved_team
        include_disabled = (
            request.query_params.get("include_disabled", "false").lower() == "true"
        )

        secrets = SecretService.list_secrets(team, include_disabled=include_disabled)
        serializer = TeamSecretSerializer(secrets, many=True)

        return JsonResponse({"secrets": serializer.data}, status=200)

    except Exception as e:
        Backend.error(f"Error listing secrets: {e}")
        return JsonResponse({"error": "Failed to list secrets"}, status=500)


@api_view(["POST"])
@permission_classes(
    [
        auth.IsUserAuthenticated,
        HasValidTeamAccess,
        require_org_roles({AuthRole.ADMIN, AuthRole.OWNER, AuthRole.INTERNAL_OWNER}),
    ]
)
def create_secret(request):
    """Create a new secret."""
    try:
        team = request.resolved_team
        user_info = getattr(request, "user_org_info", None) or get_user_org_info(
            request.propelauth_user
        )

        if "error" in user_info:
            return JsonResponse({"error": "Authentication required"}, status=401)

        serializer = SecretCreateSerializer(data=request.data)
        if not serializer.is_valid():
            first_field = next(iter(serializer.errors))
            first_msg = serializer.errors[first_field][0]
            return JsonResponse({"error": f"{first_field}: {first_msg}"}, status=400)

        data = serializer.validated_data
        metadata = get_audit_metadata(request)

        secret = SecretService.create_secret(
            team=team,
            name=data["name"],
            value=data["value"],
            description=data.get("description", ""),
            created_by_id=user_info["user_id"],
            created_by_name=user_info.get("user_name", ""),
            metadata=metadata,
        )

        response_serializer = TeamSecretSerializer(secret)
        return JsonResponse({"secret": response_serializer.data}, status=201)

    except ValueError as e:
        return JsonResponse({"error": str(e)}, status=400)
    except ClientError as e:
        Backend.error(f"AWS error creating secret: {e}")
        return JsonResponse({"error": "Failed to create secret in storage"}, status=500)
    except Exception as e:
        Backend.error(f"Error creating secret: {e}")
        return JsonResponse({"error": "Failed to create secret"}, status=500)


@api_view(["GET"])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def get_secret(request, secret_id):
    """Get a single secret by ID."""
    try:
        team = request.resolved_team

        secret = SecretService.get_secret_by_id(team, secret_id)
        if not secret:
            return JsonResponse({"error": "Secret not found"}, status=404)

        serializer = TeamSecretSerializer(secret)
        return JsonResponse({"secret": serializer.data}, status=200)

    except Exception as e:
        Backend.error(f"Error getting secret: {e}")
        return JsonResponse({"error": "Failed to get secret"}, status=500)


@api_view(["POST"])
@permission_classes(
    [
        auth.IsUserAuthenticated,
        HasValidTeamAccess,
        require_org_roles({AuthRole.ADMIN, AuthRole.OWNER, AuthRole.INTERNAL_OWNER}),
    ]
)
def rotate_secret(request, secret_id):
    """Rotate (update) a secret's value."""
    try:
        team = request.resolved_team
        user_info = getattr(request, "user_org_info", None) or get_user_org_info(
            request.propelauth_user
        )

        if "error" in user_info:
            return JsonResponse({"error": "Authentication required"}, status=401)

        secret = SecretService.get_secret_by_id(team, secret_id)
        if not secret:
            return JsonResponse({"error": "Secret not found"}, status=404)

        serializer = SecretRotateSerializer(data=request.data)
        if not serializer.is_valid():
            first_field = next(iter(serializer.errors))
            first_msg = serializer.errors[first_field][0]
            return JsonResponse({"error": f"{first_field}: {first_msg}"}, status=400)

        data = serializer.validated_data
        metadata = get_audit_metadata(request)

        secret = SecretService.rotate_secret(
            secret=secret,
            new_value=data["value"],
            rotated_by_id=user_info["user_id"],
            rotated_by_name=user_info.get("user_name", ""),
            metadata=metadata,
        )

        response_serializer = TeamSecretSerializer(secret)
        return JsonResponse({"secret": response_serializer.data}, status=200)

    except ValueError as e:
        return JsonResponse({"error": str(e)}, status=400)
    except ClientError as e:
        Backend.error(f"AWS error rotating secret: {e}")
        return JsonResponse({"error": "Failed to rotate secret in storage"}, status=500)
    except Exception as e:
        Backend.error(f"Error rotating secret: {e}")
        return JsonResponse({"error": "Failed to rotate secret"}, status=500)


@api_view(["POST"])
@permission_classes(
    [
        auth.IsUserAuthenticated,
        HasValidTeamAccess,
        require_org_roles({AuthRole.ADMIN, AuthRole.OWNER, AuthRole.INTERNAL_OWNER}),
    ]
)
def disable_secret(request, secret_id):
    """Disable a secret (soft-delete)."""
    try:
        team = request.resolved_team
        user_info = getattr(request, "user_org_info", None) or get_user_org_info(
            request.propelauth_user
        )

        if "error" in user_info:
            return JsonResponse({"error": "Authentication required"}, status=401)

        secret = SecretService.get_secret_by_id(team, secret_id)
        if not secret:
            return JsonResponse({"error": "Secret not found"}, status=404)

        metadata = get_audit_metadata(request)

        secret = SecretService.disable_secret(
            secret=secret,
            disabled_by_id=user_info["user_id"],
            disabled_by_name=user_info.get("user_name", ""),
            metadata=metadata,
        )

        response_serializer = TeamSecretSerializer(secret)
        return JsonResponse({"secret": response_serializer.data}, status=200)

    except ValueError as e:
        return JsonResponse({"error": str(e)}, status=400)
    except ClientError as e:
        Backend.error(f"AWS error disabling secret: {e}")
        return JsonResponse(
            {"error": "Failed to disable secret in storage"}, status=500
        )
    except Exception as e:
        Backend.error(f"Error disabling secret: {e}")
        return JsonResponse({"error": "Failed to disable secret"}, status=500)


@api_view(["POST"])
@permission_classes(
    [
        auth.IsUserAuthenticated,
        HasValidTeamAccess,
        require_org_roles({AuthRole.ADMIN, AuthRole.OWNER, AuthRole.INTERNAL_OWNER}),
    ]
)
def enable_secret(request, secret_id):
    """Re-enable a disabled secret."""
    try:
        team = request.resolved_team
        user_info = getattr(request, "user_org_info", None) or get_user_org_info(
            request.propelauth_user
        )

        if "error" in user_info:
            return JsonResponse({"error": "Authentication required"}, status=401)

        secret = SecretService.get_secret_by_id(team, secret_id)
        if not secret:
            return JsonResponse({"error": "Secret not found"}, status=404)

        metadata = get_audit_metadata(request)

        secret = SecretService.enable_secret(
            secret=secret,
            enabled_by_id=user_info["user_id"],
            enabled_by_name=user_info.get("user_name", ""),
            metadata=metadata,
        )

        response_serializer = TeamSecretSerializer(secret)
        return JsonResponse({"secret": response_serializer.data}, status=200)

    except ValueError as e:
        return JsonResponse({"error": str(e)}, status=400)
    except ClientError as e:
        Backend.error(f"AWS error enabling secret: {e}")
        return JsonResponse({"error": "Failed to enable secret in storage"}, status=500)
    except Exception as e:
        Backend.error(f"Error enabling secret: {e}")
        return JsonResponse({"error": "Failed to enable secret"}, status=500)


@api_view(["GET"])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def get_audit_logs(request, secret_id):
    """Get audit logs for a secret.

    Query params:
        limit: Maximum number of logs to return (default: 50)
    """
    try:
        team = request.resolved_team

        secret = SecretService.get_secret_by_id(team, secret_id)
        if not secret:
            return JsonResponse({"error": "Secret not found"}, status=404)

        limit = int(request.query_params.get("limit", 50))
        limit = min(max(limit, 1), 100)  # Clamp between 1 and 100

        logs = SecretService.get_audit_logs(secret, limit=limit)
        serializer = SecretAuditLogSerializer(logs, many=True)

        return JsonResponse({"audit_logs": serializer.data}, status=200)

    except ValueError:
        return JsonResponse({"error": "Invalid limit parameter"}, status=400)
    except Exception as e:
        Backend.error(f"Error getting audit logs: {e}")
        return JsonResponse({"error": "Failed to get audit logs"}, status=500)


# =============================================================================
# Internal Endpoints (for agents service)
# =============================================================================


@api_view(["POST"])
@permission_classes([require_service_auth({"agents", "jobs"})])
def resolve_all_secrets(request):
    """Get all active secrets with values for a team. INTERNAL USE ONLY.

    Request body: {"team_id": "..."}
    Returns: {"secrets": {"SECRET_NAME": "value", ...}}
    """
    try:
        team_id = request.data.get("team_id")

        if not team_id:
            return JsonResponse({"error": "team_id is required"}, status=400)

        result = SecretResolver.resolve_all_secrets(team_id)
        return JsonResponse({"secrets": result}, status=200)

    except ClientError as e:
        Backend.error(f"AWS error resolving secrets: {e}")
        return JsonResponse({"error": "Failed to resolve secrets"}, status=500)
    except Exception as e:
        Backend.error(f"Error resolving secrets: {e}")
        return JsonResponse({"error": "Failed to resolve secrets"}, status=500)
