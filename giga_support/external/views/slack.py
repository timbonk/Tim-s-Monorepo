import json
from django.http import JsonResponse
from rest_framework.decorators import api_view, permission_classes

from auth.utils import auth, get_user_org_info
from logger import Backend
from ..models import SlackAuthInfo, SlackRouting
from accounts.permissions import require_service_auth
from external.serializers import SlackRoutingSerializer, SlackRouteConfigSerializer
from services.slack import SlackService

_slack_service = SlackService()


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated])
def slack_auth_callback(request):
    Backend.info("Handling Slack OAuth callback")
    json_data = json.loads(request.body)
    user_info = get_user_org_info(request.propelauth_user)
    code = json_data.get("code")
    if not code:
        Backend.warning("Authorization code not provided in Slack OAuth callback")
        return JsonResponse({"error": "Authorization code not provided"}, status=400)

    try:
        payload = _slack_service.oauth_access(code)

        if not payload.get("ok"):
            Backend.error(
                f"Slack OAuth token exchange failed: {payload.get('error')}"
            )
            return JsonResponse(
                {"error": f"Slack OAuth token exchange failed: {payload.get('error')}"},
                status=400,
            )

        Backend.info(f"Slack OAuth token exchange successful: {payload}")

        # Prefer storing the bot token (token_type == 'bot'). If Slack returns only a
        # user token, fall back to the token inside the authed_user object.
        bot_access_token = payload.get("access_token")

        if payload.get("token_type") != "bot" and payload.get("authed_user"):
            authed_user_info = payload["authed_user"]
            bot_access_token = authed_user_info.get(
                "access_token", bot_access_token
            )

        access_token = bot_access_token

        # No channel is auto-created during install – store bot credentials only.
        channel_id = None

        team = payload.get("team") or {}
        enterprise = payload.get("enterprise") or {}
        bot_user_id = payload.get("bot_user_id")

        SlackAuthInfo.objects.update_or_create(
            org_id=user_info["org_id"],
            defaults={
                "user_id": user_info["user_id"],
                "bot_access_token": access_token,
                "channel_id": channel_id,
                # workspace identifiers
                "team_id": team.get("id"),
                "team_name": team.get("name"),
                "team_domain": team.get("domain"),
                "enterprise_id": enterprise.get("id"),
                "bot_user_id": bot_user_id,
            },
        )

        return JsonResponse(
            {"status": "success", "message": "Authorization successful"},
            status=200,
        )
    except Exception as e:
        Backend.error(f"Error in slack_auth_callback: {str(e)}")
        return JsonResponse({"error": str(e)}, status=500)


@api_view(["GET"])
@permission_classes([auth.IsUserAuthenticated])
def check_slack_connection(request):
    Backend.info("Checking Slack connection")
    user_info = get_user_org_info(request.propelauth_user)

    try:
        auth_info = SlackAuthInfo.objects.get(org_id=user_info["org_id"])

        # Verify the token by making a test API call
        status_code, data = _slack_service.auth_test(auth_info.bot_access_token)
        Backend.debug(f"Slack auth test response: {data}")
        if status_code == 200:
            if data.get("ok"):
                # Backfill team_id if Slack returns it and we don't have it yet
                try:
                    if not getattr(auth_info, "team_id", None) and data.get("team_id"):
                        auth_info.team_id = data.get("team_id")
                        auth_info.save(update_fields=["team_id"]) 
                except Exception:
                    pass

                Backend.info(
                    f"Slack connection successful for user ID: {user_info['user_id']}"
                )
                # Enrich FE with workspace metadata we have or just fetched
                enriched_payload = {
                    "connected": True,
                    "team": data.get("team"),
                    "user": data.get("user"),
                    "team_id": data.get("team_id") or getattr(auth_info, "team_id", None),
                    "team_name": getattr(auth_info, "team_name", None) or data.get("team"),
                    "team_domain": getattr(auth_info, "team_domain", None),
                    "enterprise_id": getattr(auth_info, "enterprise_id", None),
                    "bot_user_id": getattr(auth_info, "bot_user_id", None),
                }
                return JsonResponse(enriched_payload, status=200)
            else:
                Backend.warning(
                    f"Slack auth test failed for user ID: {user_info['user_id']} - {data.get('error')}"
                )
                return JsonResponse(
                    {"connected": False, "error": data.get("error")}, status=200
                )
        else:
            Backend.error(
                f"Slack API request failed for user ID: {user_info['user_id']} - Status code: {status_code}"
            )
            return JsonResponse(
                {"connected": False, "error": "API request failed"}, status=200
            )

    except SlackAuthInfo.DoesNotExist:
        Backend.info(
            f"No Slack auth info found for user ID: {user_info['user_id']}"
        )
        return JsonResponse({"connected": False}, status=200)

    except Exception as e:
        Backend.error(f"Error in check_slack_connection: {str(e)}")
        return JsonResponse({"connected": False, "error": str(e)}, status=500)


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated])
def disconnect_slack(request):
    Backend.info("Disconnecting Slack")
    user_info = get_user_org_info(request.propelauth_user)
    try:
        auth_info = SlackAuthInfo.objects.get(org_id=user_info["org_id"])
        auth_info.delete()
        Backend.info(
            f"Slack Auth info deleted for user ID: {user_info['user_id']}"
        )
        return JsonResponse(
            {"success": True, "message": "Slack disconnected successfully"},
            status=200,
        )
    except SlackAuthInfo.DoesNotExist:
        Backend.warning(
            f"No Slack Auth info found to disconnect for user ID: {user_info['user_id']}"
        )
        return JsonResponse(
            {"success": False, "message": "No Slack connection found"}, status=404
        )
 

    
# ---------------------------------------------------------------------------
# Slack Routing Endpoints
# ---------------------------------------------------------------------------


def _ensure_team_id(auth_info: SlackAuthInfo) -> str | None:
    """Ensure team_id is present on SlackAuthInfo; backfill via auth.test if missing."""
    try:
        if not getattr(auth_info, "team_id", None):
            status_code, data = _slack_service.auth_test(auth_info.bot_access_token)
            if status_code == 200 and data.get("ok") and data.get("team_id"):
                auth_info.team_id = data["team_id"]
                try:
                    auth_info.save(update_fields=["team_id"])  # best-effort
                except Exception:
                    pass
        return auth_info.team_id
    except Exception:
        return getattr(auth_info, "team_id", None)


def _serialize_route(route: SlackRouting) -> dict:
    return SlackRoutingSerializer(route).data


@api_view(["GET"])
@permission_classes([auth.IsUserAuthenticated])
def get_slack_routes(request):
    """Return default and channel-specific routes for the org's Slack workspace."""
    user_info = get_user_org_info(request.propelauth_user)
    try:
        auth_info = SlackAuthInfo.objects.get(org_id=user_info["org_id"])
    except SlackAuthInfo.DoesNotExist:
        return JsonResponse({"error": "Slack not connected"}, status=400)

    team_id = _ensure_team_id(auth_info)
    if not team_id:
        return JsonResponse({"error": "Slack team not determined"}, status=400)

    routes_qs = SlackRouting.objects.filter(org_id=user_info["org_id"], team_id=team_id)
    default_route = routes_qs.filter(channel_id__isnull=True).first()

    # Compute the caller's DM channel id and any existing route for it
    requester_email = getattr(getattr(request, "propelauth_user", None), "email", None)
    if not requester_email:
        potential_email = user_info.get("user_name")
        requester_email = (
            potential_email if isinstance(potential_email, str) and "@" in potential_email else None
        )

    dm_channel_id = None
    self_dm_route = None
    if requester_email:
        try:
            dm_channel_id, _ = _get_self_dm_channel_and_user_id(auth_info, requester_email)
            if dm_channel_id:
                self_dm_route = routes_qs.filter(channel_id=dm_channel_id).first()
        except ValueError:
            dm_channel_id = None
            self_dm_route = None
        except Exception:
            dm_channel_id = None
            self_dm_route = None

    # Exclude all 1:1 DM routes (Slack IM channels start with 'D') from channel mappings
    # and additionally exclude the caller's DM route if present
    channel_routes_qs = routes_qs.exclude(channel_id__isnull=True).exclude(channel_id__startswith="D")
    if dm_channel_id:
        channel_routes_qs = channel_routes_qs.exclude(channel_id=dm_channel_id)
    channel_routes = list(channel_routes_qs)

    payload = {
        "team_id": team_id,
        "default_route": _serialize_route(default_route) if default_route else None,
        "channel_routes": [_serialize_route(r) for r in channel_routes],
        "self_dm_route": _serialize_route(self_dm_route) if self_dm_route else None,
        "self_dm_channel_id": dm_channel_id,
    }
    return JsonResponse(payload, status=200)


def _validate_template_and_agent(org_id: str, agent_template_id: str, agent_id: str | None):
    serializer = SlackRouteConfigSerializer(
        data={"agent_template_id": agent_template_id, "agent_id": agent_id},
        context={"org_id": org_id},
    )
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data["agent_template"], serializer.validated_data["agent"]


def _get_self_dm_channel_and_user_id(auth_info: SlackAuthInfo, requester_email: str) -> tuple[str, str]:
    """Resolve the caller's DM channel id and Slack user id.

    1) Lookup Slack user by email
    2) Ensure/open a DM channel via conversations.open
    Returns: (channel_id, slack_user_id)
    Raises ValueError on failures
    """
    if not requester_email:
        raise ValueError("requester_email_unavailable")

    # Lookup user by email
    status_code, lookup_data = _slack_service.users_lookup_by_email(
        auth_info.bot_access_token,
        requester_email,
    )
    if status_code != 200 or not lookup_data.get("ok"):
        err = lookup_data.get("error", f"http_{status_code}")
        Backend.error(f"users.lookupByEmail failed: {err}")
        raise ValueError(f"failed_to_lookup_user_by_email: {err}")

    slack_user_id = (lookup_data.get("user") or {}).get("id")
    if not slack_user_id:
        raise ValueError("slack_user_id_not_found")

    # Ensure/open DM channel
    status_code, open_data = _slack_service.conversations_open(
        auth_info.bot_access_token,
        slack_user_id,
    )
    if status_code != 200 or not open_data.get("ok"):
        err = open_data.get("error", f"http_{status_code}")
        Backend.error(f"conversations.open failed: {err}")
        raise ValueError(f"failed_to_open_dm: {err}")

    channel_id = (open_data.get("channel") or {}).get("id")
    if not channel_id:
        raise ValueError("dm_channel_id_not_found")

    return channel_id, slack_user_id


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated])
def set_slack_default_route(request):
    """Create or update the workspace default route (channel_id=None)."""
    user_info = get_user_org_info(request.propelauth_user)
    try:
        data = json.loads(request.body or "{}")
        agent_template_id = data.get("agent_template_id")
        agent_id = data.get("agent_id")
        if not agent_template_id:
            return JsonResponse({"error": "agent_template_id is required"}, status=400)

        auth_info = SlackAuthInfo.objects.get(org_id=user_info["org_id"])
        team_id = _ensure_team_id(auth_info)
        if not team_id:
            return JsonResponse({"error": "Slack team not determined"}, status=400)

        template, agent = _validate_template_and_agent(user_info["org_id"], agent_template_id, agent_id)

        route, _ = SlackRouting.objects.update_or_create(
            org_id=user_info["org_id"], team_id=team_id, channel_id=None,
            defaults={
                "channel_name": "",
                "agent_template": template,
                "agent": agent,
            },
        )

        return JsonResponse(_serialize_route(route), status=200)
    except SlackAuthInfo.DoesNotExist:
        return JsonResponse({"error": "Slack not connected"}, status=400)
    except Exception as e:
        # Handle DRF validation errors and generic errors uniformly
        if hasattr(e, 'detail'):
            return JsonResponse({"error": e.detail}, status=400)
        if isinstance(e, (ValueError, KeyError, TypeError)):
            return JsonResponse({"error": str(e)}, status=400)
        Backend.error(f"Error in set_slack_default_route: {e}")
        return JsonResponse({"error": str(e)}, status=500)


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated])
def upsert_slack_channel_route(request):
    """Create or update a channel-specific route.

    Supports two modes:
    - Explicit channel: provide channel_id (current behavior)
    - Personal DM: set for_self=true to route the caller's DM with the bot
    """
    user_info = get_user_org_info(request.propelauth_user)
    try:
        data = json.loads(request.body or "{}")
        channel_id = data.get("channel_id")
        channel_name = data.get("channel_name", "")
        agent_template_id = data.get("agent_template_id")
        agent_id = data.get("agent_id")
        for_self = bool(data.get("for_self", False))

        if not agent_template_id:
            return JsonResponse({"error": "agent_template_id is required"}, status=400)

        auth_info = SlackAuthInfo.objects.get(org_id=user_info["org_id"])
        team_id = _ensure_team_id(auth_info)
        if not team_id:
            return JsonResponse({"error": "Slack team not determined"}, status=400)

        # Determine channel for personal DM if requested
        if for_self:
            requester_email = getattr(getattr(request, "propelauth_user", None), "email", None)
            if not requester_email:
                # As a fallback, use user_info.user_name if it looks like an email
                potential_email = user_info.get("user_name")
                requester_email = potential_email if isinstance(potential_email, str) and "@" in potential_email else None
            if not requester_email:
                return JsonResponse({"error": "requester_email_unavailable"}, status=400)

            try:
                channel_id, _ = _get_self_dm_channel_and_user_id(auth_info, requester_email)
            except ValueError as e:
                return JsonResponse({"error": str(e)}, status=400)
        else:
            if not channel_id:
                return JsonResponse({"error": "channel_id is required"}, status=400)

        template, agent = _validate_template_and_agent(user_info["org_id"], agent_template_id, agent_id)

        route, _ = SlackRouting.objects.update_or_create(
            org_id=user_info["org_id"], team_id=team_id, channel_id=channel_id,
            defaults={
                "channel_name": channel_name or "",
                "agent_template": template,
                "agent": agent,
            },
        )

        return JsonResponse(_serialize_route(route), status=200)
    except SlackAuthInfo.DoesNotExist:
        return JsonResponse({"error": "Slack not connected"}, status=400)
    except Exception as e:
        if hasattr(e, 'detail'):
            return JsonResponse({"error": e.detail}, status=400)
        if isinstance(e, (ValueError, KeyError, TypeError)):
            return JsonResponse({"error": str(e)}, status=400)
        Backend.error(f"Error in upsert_slack_channel_route: {e}")
        return JsonResponse({"error": str(e)}, status=500)


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated])
def delete_slack_channel_route(request):
    """Delete a channel-specific route (falls back to default at runtime).

    Supports deleting the caller's personal DM override via for_self=true.
    """
    user_info = get_user_org_info(request.propelauth_user)
    try:
        data = json.loads(request.body or "{}")
        channel_id = data.get("channel_id")
        for_self = bool(data.get("for_self", False))

        auth_info = SlackAuthInfo.objects.get(org_id=user_info["org_id"])
        team_id = _ensure_team_id(auth_info)
        if not team_id:
            return JsonResponse({"error": "Slack team not determined"}, status=400)

        if for_self:
            requester_email = getattr(getattr(request, "propelauth_user", None), "email", None)
            if not requester_email:
                potential_email = user_info.get("user_name")
                requester_email = potential_email if isinstance(potential_email, str) and "@" in potential_email else None
            if not requester_email:
                return JsonResponse({"error": "requester_email_unavailable"}, status=400)

            try:
                channel_id, _ = _get_self_dm_channel_and_user_id(auth_info, requester_email)
            except ValueError as e:
                return JsonResponse({"error": str(e)}, status=400)
        else:
            if not channel_id:
                return JsonResponse({"error": "channel_id is required"}, status=400)

        deleted, _ = SlackRouting.objects.filter(
            org_id=user_info["org_id"], team_id=team_id, channel_id=channel_id
        ).delete()
        if deleted == 0:
            return JsonResponse({"error": "Route not found"}, status=404)
        return JsonResponse({"success": True}, status=200)
    except SlackAuthInfo.DoesNotExist:
        return JsonResponse({"error": "Slack not connected"}, status=400)
    except Exception as e:
        Backend.error(f"Error in delete_slack_channel_route: {e}")
        return JsonResponse({"error": str(e)}, status=500)


@api_view(["GET"])
@permission_classes([auth.IsUserAuthenticated])
def list_slack_channels(request):
    """List channels available to the bot in the connected workspace.

    Query params:
      - types: comma-separated Slack types (default: public_channel,private_channel,im)
      - limit: page size (default 200)
      - cursor: pagination cursor
      - q: optional substring filter on name
    """
    user_info = get_user_org_info(request.propelauth_user)
    try:
        auth_info = SlackAuthInfo.objects.get(org_id=user_info["org_id"])
    except SlackAuthInfo.DoesNotExist:
        return JsonResponse({"error": "Slack not connected"}, status=400)

    types = request.GET.get("types", "public_channel,private_channel,im")
    limit = int(request.GET.get("limit", 200))
    cursor = request.GET.get("cursor")
    name_filter = request.GET.get("q", "").strip().lower()

    # Trace incoming request
    try:
        team_id_for_log = _ensure_team_id(auth_info)
    except Exception:
        team_id_for_log = getattr(auth_info, "team_id", None)
    Backend.info(
        f"Slack:list_channels request org={user_info['org_id']} team={team_id_for_log} types={types} limit={limit} cursor={'set' if cursor else 'none'} q={'set' if name_filter else 'none'}"
    )

    try:
        status_code, payload = _slack_service.conversations_list(
            auth_info.bot_access_token,
            types=types,
            limit=limit,
            cursor=cursor,
        )
    except Exception as exc:
        Backend.error(f"Slack:list_channels request error: {exc}")
        return JsonResponse({"error": "Slack API request failed"}, status=400)

    Backend.info(f"Slack:list_channels response status={status_code}")
    if status_code != 200:
        Backend.error(
            f"Slack:list_channels non-200 status={status_code} body={(str(payload)[:500])}"
        )
        return JsonResponse({"error": f"Slack API error {status_code}"}, status=400)

    if not payload.get("ok"):
        Backend.error(
            f"Slack:list_channels error ok=false error={payload.get('error')} needed={payload.get('needed')} provided={payload.get('provided')}"
        )
        return JsonResponse({"error": payload.get("error", "unknown_error")}, status=400)

    channels = []
    for ch in payload.get("channels", []):
        name = ch.get("name") or ch.get("user") or ch.get("id")
        if name_filter and name and name_filter not in name.lower():
            continue
        channels.append({
            "id": ch.get("id"),
            "name": name,
            "is_private": ch.get("is_private", False),
            "is_member": ch.get("is_member", False),
            "is_im": ch.get("is_im", False),
            "num_members": ch.get("num_members"),
            "purpose": (ch.get("purpose", {}) or {}).get("value", ""),
            "topic": (ch.get("topic", {}) or {}).get("value", ""),
        })

    next_cursor = (payload.get("response_metadata", {}) or {}).get("next_cursor")
    Backend.info(
        f"Slack:list_channels ok channels_returned={len(channels)} next_cursor={'set' if next_cursor else 'none'}"
    )
    return JsonResponse({"channels": channels, "next_cursor": next_cursor}, status=200)


@api_view(["POST"])
@permission_classes([require_service_auth({'agents'})])
def resolve_slack_route(request):
    """Agents-only endpoint to resolve Slack route for team/channel and return bot token + routing.

    Request body: {"team_id": "T123", "channel_id": "C456"}
    Response 200: {
      "org_id": str,
      "team_id": str,
      "channel_id": str,
      "bot_access_token": str,
      "bot_user_id": str,
      "agent_template_id": str,
      "effective_agent_id": str | None
    }
    """
    try:
        data = json.loads(request.body or "{}")
        team_id = data.get("team_id")
        channel_id = data.get("channel_id")
        if not team_id or not channel_id:
            return JsonResponse({"error": "team_id and channel_id are required"}, status=400)

        # Find Slack auth by team_id
        try:
            auth_info = SlackAuthInfo.objects.get(team_id=team_id)
        except SlackAuthInfo.DoesNotExist:
            return JsonResponse({"error": "Slack not connected for team"}, status=404)

        # Determine route – prefer channel-specific, fall back to default (channel_id NULL)
        route = (
            SlackRouting.objects.filter(team_id=team_id, channel_id=channel_id).first()
            or SlackRouting.objects.filter(team_id=team_id, channel_id__isnull=True).first()
        )
        if not route:
            return JsonResponse({"error": "No route found"}, status=404)

        # Compute effective agent: direct route.agent or template.live_version.id
        effective_agent_id = None
        try:
            if route.agent_id:
                effective_agent_id = str(route.agent_id)
            else:
                # Access live_version on template if present
                live = getattr(route.agent_template, "live_version", None)
                if live:
                    effective_agent_id = str(live.id)
        except Exception:
            effective_agent_id = None

        payload = {
            "org_id": str(auth_info.org_id),
            "team_id": team_id,
            "channel_id": channel_id,
            "bot_access_token": auth_info.bot_access_token,
            "bot_user_id": getattr(auth_info, "bot_user_id", None),
            "agent_template_id": str(route.agent_template_id),
            "effective_agent_id": effective_agent_id,
        }
        return JsonResponse(payload, status=200)
    except Exception as e:
        Backend.error(f"Error in resolve_slack_route: {e}")
        return JsonResponse({"error": str(e)}, status=500)
