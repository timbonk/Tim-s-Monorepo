import json

from django.db.models import Q
from django.http import JsonResponse
from rest_framework.decorators import api_view, permission_classes

from auth.utils import auth, get_user_org_info
from accounts.team_access import resolve_and_enforce_team
from logger import Backend
from agents.models import AgentTemplate, Agent
from external.models import EmailRouting
from external.serializers import EmailRoutingSerializer


@api_view(["GET"])
@permission_classes([auth.IsUserAuthenticated])
def list_email_routes(request):
    """List email routes for the caller's org (optionally filtered by domain_id, scoped by X-Team-Id header)."""
    user_info = get_user_org_info(request.propelauth_user)
    org_id = user_info["org_id"]
    domain_id = request.GET.get("domain_id")

    resolved_team, error = resolve_and_enforce_team(request)
    if error:
        return error

    qs = EmailRouting.objects.filter(org_id=org_id)
    # Filter by team from X-Team-Id header, including org-wide (default) routes
    if resolved_team:
        # Show both team-specific routes AND org-wide (default) routes
        qs = qs.filter(Q(team_id=resolved_team.id) | Q(team_id__isnull=True))
    else:
        # No team header - show only org-wide routes
        qs = qs.filter(team_id__isnull=True)
    if domain_id:
        qs = qs.filter(domain_id=domain_id)
    routes = qs.select_related("agent_template", "agent", "domain").order_by("email")
    data = EmailRoutingSerializer(routes, many=True).data
    return JsonResponse({"routes": data}, status=200)


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated])
def upsert_email_route(request):
    """Create or update an email routing entry for the caller's org."""
    try:
        payload = json.loads(request.body or "{}")
    except Exception as e:
        Backend.error(f"Invalid JSON in upsert_email_route: {e}")
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    user_info = get_user_org_info(request.propelauth_user)
    org_id = user_info["org_id"]

    resolved_team, error = resolve_and_enforce_team(request)
    if error:
        return error

    serializer = EmailRoutingSerializer(data=payload, context={"org_id": org_id, "team_id": getattr(resolved_team, "id", None)})
    if not serializer.is_valid():
        return JsonResponse(serializer.errors, status=400)

    email = serializer.validated_data.get("email")
    domain = serializer.validated_data.get("domain")
    defaults = {
        "org_id": org_id,
        "team_id": getattr(resolved_team, "id", None),
        "agent_template": serializer.validated_data.get("agent_template"),
        "agent": serializer.validated_data.get("agent"),
        "from_address": serializer.validated_data.get("from_address", ""),
        "from_name": serializer.validated_data.get("from_name", ""),
    }

    try:
        existing = EmailRouting.objects.get(email=email, domain=domain)
        for k, v in defaults.items():
            setattr(existing, k, v)
        existing.save()
        route = existing
    except EmailRouting.DoesNotExist:
        route = EmailRouting.objects.create(email=email, domain=domain, **defaults)
    data = EmailRoutingSerializer(route).data
    return JsonResponse(data, status=200)


@api_view(["DELETE"])
@permission_classes([auth.IsUserAuthenticated])
def delete_email_route(request, route_id: str):
    """Delete an email routing entry."""
    user_info = get_user_org_info(request.propelauth_user)
    org_id = user_info["org_id"]

    resolved_team, error = resolve_and_enforce_team(request)
    if error:
        return error

    # Build query scoped to org and team
    qs = EmailRouting.objects.filter(id=route_id, org_id=org_id)
    if resolved_team:
        # Team context: can delete team-specific or org-wide routes
        qs = qs.filter(Q(team_id=resolved_team.id) | Q(team_id__isnull=True))
    else:
        # No team context: can only delete org-wide routes
        qs = qs.filter(team_id__isnull=True)

    route = qs.first()
    if not route:
        return JsonResponse({"error": "Route not found"}, status=404)

    route.delete()
    return JsonResponse({"success": True}, status=200)
