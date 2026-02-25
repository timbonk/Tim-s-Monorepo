from django.http import JsonResponse
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework import status

from auth.utils import auth, get_user_org_info
from logger import Backend
from ..models import ZendeskAuthInfo
from ..utils import exchange_zendesk_code_for_token, verify_zendesk_token
from accounts.permissions import require_service_auth


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated])
def zendesk_auth_callback(request):
    Backend.info("Processing Zendesk OAuth callback")

    try:
        data = request.data
        code = data.get("code")
        state = data.get("state")
        subdomain = state
        user_info = get_user_org_info(request.propelauth_user)

        Backend.info(f"Processing callback with code: {code}, subdomain: {subdomain}")

        if subdomain and code:
            token_data = exchange_zendesk_code_for_token(subdomain, code)
            access_token = token_data["access_token"]

            ZendeskAuthInfo.objects.update_or_create(
                user_id=user_info["user_id"],
                org_id=user_info["org_id"],
                defaults={"subdomain": subdomain, "access_token": access_token},
            )

            Backend.info(f"Zendesk auth successful for user: {user_info['user_id']}")
            return JsonResponse(
                {"success": True, "message": "Zendesk connected successfully"},
                status=200,
            )

        Backend.warning("Code or subdomain not provided")
        return JsonResponse(
            {"error": "Code and subdomain are required", "auth_status": "failed"},
            status=400,
        )

    except Exception as e:
        Backend.error(f"Error in Zendesk auth callback: {str(e)}")
        return JsonResponse({"error": str(e)}, status=500)


@api_view(["GET"])
@permission_classes([auth.IsUserAuthenticated])
def check_zendesk_connection(request):
    Backend.info("Checking Zendesk connection")
    user_info = get_user_org_info(request.propelauth_user)

    try:
        auth_info = ZendeskAuthInfo.objects.get(org_id=user_info["org_id"])

        try:
            _ = verify_zendesk_token(auth_info.subdomain, auth_info.access_token)
            Backend.info(
                f"Zendesk connection verified for user: {user_info['org_id']}"
            )
            return JsonResponse(
                {"connected": True, "subdomain": auth_info.subdomain}, status=200
            )

        except Exception as e:
            Backend.warning(
                f"Invalid Zendesk token for user: {user_info['org_id']} - {str(e)}"
            )
            return JsonResponse(
                {"connected": False, "error": "Invalid or expired token"}, status=401
            )

    except ZendeskAuthInfo.DoesNotExist:
        Backend.info(
            f"No Zendesk Auth info found for user: {user_info['org_id']}"
        )
        return JsonResponse(
            {"connected": False, "error": "No authentication info found"}, status=200
        )
    except Exception as e:
        Backend.error(f"Error checking Zendesk connection: {str(e)}")
        return JsonResponse({"connected": False, "error": str(e)}, status=500)


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated])
def disconnect_zendesk(request):
    """
    Disconnect the Zendesk account for the authenticated user.
    Requires both user_id and org_id to match.
    """
    Backend.info("Disconnecting Zendesk")
    user_info = get_user_org_info(request.propelauth_user)
    user_id = user_info.get("user_id")
    org_id = user_info.get("org_id")

    if not user_id:
        Backend.error("User ID not found in request")
        return Response({"success": False, "message": "User ID not found"}, status=400)

    try:
        auth_info = ZendeskAuthInfo.objects.filter(user_id=user_id, org_id=org_id).first()

        if auth_info:
            auth_info.delete()
            Backend.info(
                f"Zendesk Auth info deleted for user: {user_id} in org: {org_id}"
            )
            return Response(
                {"success": True, "message": "Zendesk disconnected successfully"},
                status=200,
            )
        else:
            Backend.warning(
                f"No Zendesk Auth info found for user: {user_id} in org: {org_id}"
            )
            return Response(
                {"success": False, "message": "No Zendesk connection found to disconnect"},
                status=404,
            )

    except Exception as e:
        Backend.error(f"Error disconnecting Zendesk: {str(e)}")
        return Response(
            {"success": False, "message": "Error disconnecting Zendesk"},
            status=500,
        )


@api_view(["GET"])
@permission_classes([require_service_auth({"jobs"})])
def get_zendesk_auth_info(request):
    """
    1. Gets all Zendesk auth info where is_sync_enabled=True
    2. Gets index and mapping info for each org
    3. For each integration, get new tickets and upload to elastic
    """

    Backend.info("Getting Zendesk auth info")

    is_sync_enabled = request.GET.get("is_sync_enabled", None)
    if is_sync_enabled is not None:
        zendesk_auth_info = ZendeskAuthInfo.objects.filter(
            is_sync_enabled=is_sync_enabled.lower() == "true"
        )
    else:
        zendesk_auth_info = ZendeskAuthInfo.objects.all()

    if not zendesk_auth_info:
        Backend.info("No Zendesk integrations found")
        return Response({"message": "No integrations to process"}, status=status.HTTP_200_OK)

    try:
        data = [
            {
                "subdomain": info.subdomain,
                "access_token": info.access_token,
                "org_id": info.org_id,
            }
            for info in zendesk_auth_info
        ]

        return Response(data, status=status.HTTP_200_OK)

    except Exception as e:
        Backend.error(f"Error in get_zendesk_auth_info: {str(e)}")
        return Response({"error": str(e), "success": False}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
