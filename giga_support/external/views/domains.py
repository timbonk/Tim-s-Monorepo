from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from auth.utils import auth, get_user_org_info
from logger import Backend
from django.db.models import Q

from external.models import Domain, DomainProvider
from external.serializers import DomainSerializer
from services.resend_service import ResendService
from accounts.team_access import resolve_and_enforce_team


def _upsert_domain_from_resend(org_id: str, payload: dict, provider_domain_id: str = None, team_id=None) -> Domain:
    """Create/update a Domain row from a Resend payload, honoring team and soft-delete."""
    domain_id = provider_domain_id or payload.get("id")
    existing = Domain.objects.filter(
        org_id=org_id,
        team_id=team_id,
        provider=DomainProvider.RESEND,
        name=payload.get("name"),
        deleted_at__isnull=True,
    ).first()

    status = payload.get("status", "not_started")
    verified_at = None
    if status == "verified":
        verified_at = getattr(existing, "verified_at", None) or timezone.now()
    else:
        verified_at = None

    defaults = {
        "name": payload.get("name"),
        "region": payload.get("region", "us-east-1"),
        "status": status,
        "records": payload.get("records", []),
        "capabilities": payload.get("capabilities", {}),
        "custom_return_path": payload.get("custom_return_path"),
        "last_synced_at": timezone.now(),
        # Ensure previously soft-deleted domains are restored
        "deleted_at": None,
    }
    defaults["verified_at"] = verified_at

    domain, _ = Domain.objects.update_or_create(
        org_id=org_id,
        team_id=team_id,
        provider=DomainProvider.RESEND,
        name=payload.get("name"),
        defaults={
            **defaults,
            "provider_domain_id": domain_id,
        },
    )
    return domain


_resend_service = ResendService()


def _resolve_team_from_request(request):
    """Resolve team from X-Team-Id header, enforcing access."""
    resolved_team, error_response = resolve_and_enforce_team(request)
    if error_response:
        return None, error_response
    team_id = str(resolved_team.id) if resolved_team else None
    return team_id, None


def _get_domain_with_access_check(org_id: str, domain_id: str, team_id: str = None):
    """Fetch domain and verify access, returning domain or None with error response."""
    try:
        domain = Domain.objects.get(
            org_id=org_id,
            provider=DomainProvider.RESEND,
            id=domain_id,
            deleted_at__isnull=True,
        )
    except Domain.DoesNotExist:
        return None, Response({"error": "Domain not found"}, status=404)

    if domain.team_id and str(domain.team_id) != str(team_id):
        return None, Response({"error": "Domain not found"}, status=404)

    return domain, None


@api_view(["GET"])
@permission_classes([auth.IsUserAuthenticated])
def resend_domains_list(request):
    """List Resend domains (org-wide or team-scoped)."""
    user_info = getattr(request, "user_org_info", None) or get_user_org_info(request.propelauth_user)
    org_id = user_info.get("org_id")
    team_id, error_response = _resolve_team_from_request(request)
    if error_response:
        return error_response

    domains_qs = Domain.objects.filter(
        org_id=org_id, provider=DomainProvider.RESEND, deleted_at__isnull=True
    )
    if team_id:
        domains_qs = domains_qs.filter(Q(team_id=team_id) | Q(team_id__isnull=True))
    else:
        domains_qs = domains_qs.filter(team_id__isnull=True)
    serializer = DomainSerializer(domains_qs.order_by("-created_at"), many=True)
    return Response(serializer.data, status=200)


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated])
def resend_domains_create(request):
    """Create a Resend domain (org-wide or team-scoped)."""
    user_info = getattr(request, "user_org_info", None) or get_user_org_info(request.propelauth_user)
    org_id = user_info.get("org_id")
    team_id, error_response = _resolve_team_from_request(request)
    if error_response:
        return error_response

    data = request.data or {}
    name = data.get("name")
    if not name:
        return Response({"error": "name is required"}, status=400)
    region = data.get("region")
    custom_return_path = data.get("custom_return_path")
    capabilities = data.get("capabilities")
    try:
        payload = _resend_service.create_domain(
            name=name,
            region=region,
            custom_return_path=custom_return_path,
            capabilities=capabilities,
        )
        domain = _upsert_domain_from_resend(
            org_id, payload, provider_domain_id=payload.get("id"), team_id=team_id
        )
        serializer = DomainSerializer(domain)
        return Response(serializer.data, status=201)
    except Exception as e:
        Backend.error(f"[Domains] Create failed for org={org_id}, name={name}, err={e}")
        return Response({"error": f"Failed to create domain: {str(e)}"}, status=500)


@api_view(["GET"])
@permission_classes([auth.IsUserAuthenticated])
def resend_domain_detail(request, domain_id: str):
    """Fetch a specific domain (team-scoped access enforced when provided)."""
    user_info = getattr(request, "user_org_info", None) or get_user_org_info(request.propelauth_user)
    org_id = user_info.get("org_id")
    team_id, error_response = _resolve_team_from_request(request)
    if error_response:
        return error_response

    domain, error_response = _get_domain_with_access_check(org_id, domain_id, team_id)
    if error_response:
        return error_response

    try:
        payload = _resend_service.get_domain(domain.provider_domain_id or domain_id)
        domain = _upsert_domain_from_resend(
            org_id, payload, provider_domain_id=domain.provider_domain_id, team_id=domain.team_id
        )
    except Exception as e:
        Backend.warning(f"[Domains] Refresh failed for org={org_id}, domain={domain_id}, err={e}")
    serializer = DomainSerializer(domain)
    return Response(serializer.data, status=200)


@api_view(["DELETE"])
@permission_classes([auth.IsUserAuthenticated])
def resend_domain_delete(request, domain_id: str):
    """Delete a specific domain (soft delete locally + best-effort upstream delete)."""
    user_info = getattr(request, "user_org_info", None) or get_user_org_info(request.propelauth_user)
    org_id = user_info.get("org_id")
    team_id, error_response = _resolve_team_from_request(request)
    if error_response:
        return error_response

    domain, error_response = _get_domain_with_access_check(org_id, domain_id, team_id)
    if error_response:
        return error_response

    domain.deleted_at = timezone.now()
    domain.save(update_fields=["deleted_at"])
    warning = None
    try:
        _resend_service.delete_domain(domain.provider_domain_id or domain_id)
    except Exception as e:
        warning = f"Domain soft-deleted locally but failed to delete in Resend: {str(e)}"
        Backend.warning(f"[Domains] Upstream delete failed org={org_id}, domain={domain_id}, err={e}")

    serializer = DomainSerializer(domain)
    resp = {"domain": serializer.data, "deleted": True}
    if warning:
        resp["warning"] = warning
    return Response(resp, status=200)


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated])
def resend_domain_verify(request, domain_id: str):
    """Trigger verification for a domain and refresh its stored state."""
    user_info = getattr(request, "user_org_info", None) or get_user_org_info(request.propelauth_user)
    org_id = user_info.get("org_id")
    team_id, error_response = _resolve_team_from_request(request)
    if error_response:
        return error_response

    domain, error_response = _get_domain_with_access_check(org_id, domain_id, team_id)
    if error_response:
        return error_response

    try:
        _resend_service.verify_domain(domain.provider_domain_id or domain_id)
        payload = _resend_service.get_domain(domain.provider_domain_id or domain_id)
        domain = _upsert_domain_from_resend(
            org_id, payload, provider_domain_id=domain.provider_domain_id, team_id=domain.team_id
        )
        serializer = DomainSerializer(domain)
        return Response(serializer.data, status=200)
    except Exception as e:
        Backend.error(f"[Domains] Verify failed org={org_id}, domain={domain_id}, err={e}")
        return Response({"error": f"Failed to verify domain: {str(e)}"}, status=500)
