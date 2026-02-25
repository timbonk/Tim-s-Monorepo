"""Shared code CRUD endpoints (team-scoped)."""
import json
from typing import Any, Dict, List, Tuple

from django.db import transaction
from django.db.models import F, Q
from django.http import JsonResponse
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes

from agents.models import (
    SharedCodeTemplate,
    SharedCodeVersion,
    SharedCodeKind,
    PublishStatus,
)
from workspace.models import Workspace
from auth.utils import auth, get_user_org_info
from accounts.permissions import HasValidTeamAccess
from logger import Backend
from services.github_service import trigger_git_export_if_enabled
from agents.serializers import (
    SharedCodeTemplateSerializer,
    SharedCodeVersionSerializer,
)


def _paginate(queryset, page: int, items_per_page: int) -> Tuple[List[Any], int, int]:
    total = queryset.count()
    if items_per_page <= 0:
        items_per_page = 10
    if page <= 0:
        page = 1
    start = (page - 1) * items_per_page
    end = start + items_per_page
    pages = (total + items_per_page - 1) // items_per_page
    return list(queryset[start:end]), total, pages


@api_view(["POST"])  # Create a new shared code template (team scoped)
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def create_template(request):
    user_info = getattr(request, "user_org_info", None) or get_user_org_info(request.propelauth_user)
    if user_info.get("error"):
        return JsonResponse({"error": "User not found"}, status=401)

    if not user_info.get("is_write_access", False):
        Backend.error("Invalid role for create_template")
        return JsonResponse({"error": "Invalid"}, status=400)

    data: Dict[str, Any] = request.data if hasattr(request, "data") else json.loads(request.body)
    # Ignore any provided team_id to preserve server-side team scoping
    if isinstance(data, dict) and "team_id" in data:
        data = {k: v for k, v in data.items() if k != "team_id"}

    resolved_team = getattr(request, "resolved_team", None)
    if not resolved_team:
        return JsonResponse({"error": "team_id is required"}, status=400)

    workspace = Workspace.objects.filter(team=resolved_team, is_default=True).first()
    if not workspace:
        return JsonResponse({"error": "No default workspace found"}, status=400)

    try:
        serializer = SharedCodeTemplateSerializer(data=data, context={"request": request, "user_info": user_info})
        if not serializer.is_valid():
            return JsonResponse({"error": str(serializer.errors)}, status=400)

        with transaction.atomic():
            template = serializer.save()

            # Create initial empty draft — consistent with shared_policies and test_cases
            SharedCodeVersion.objects.create_draft(
                template=template,
                workspace=workspace,
                code="",
                input_schema={"type": "object", "properties": {}},
                commit_message="",
                status=PublishStatus.DRAFT.value,
                created_by_id=user_info["user_id"],
                created_by_name=user_info.get("user_name") or "",
            )

        return JsonResponse(SharedCodeTemplateSerializer(template).data, status=201)
    except Exception as e:
        Backend.error(f"Error creating shared code template: {e}")
        return JsonResponse({"error": str(e)}, status=500)


@api_view(["POST"])  # Create or update a draft version under a template
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def create_version(request):
    user_info = getattr(request, "user_org_info", None) or get_user_org_info(request.propelauth_user)
    if user_info.get("error"):
        return JsonResponse({"error": "User not found"}, status=401)

    if not user_info.get("is_write_access", False):
        Backend.error("Invalid role for create_version")
        return JsonResponse({"error": "Invalid"}, status=400)

    data: Dict[str, Any] = request.data if hasattr(request, "data") else json.loads(request.body)

    template_id = data.get("template_id")
    if not template_id:
        return JsonResponse({"error": "template_id is required"}, status=400)

    resolved_team = getattr(request, "resolved_team", None)
    if not resolved_team:
        return JsonResponse({"error": "team_id is required"}, status=400)

    try:
        template = SharedCodeTemplate.objects.select_related("team").get(
            id=template_id, org_id=user_info["org_id"]
        )
    except SharedCodeTemplate.DoesNotExist:
        return JsonResponse({"error": "Template not found"}, status=404)

    if str(template.team.id) != str(resolved_team.id):
        return JsonResponse({"error": "Access denied for requested team"}, status=403)

    workspace = Workspace.objects.filter(team=resolved_team, is_default=True).first()
    if not workspace:
        return JsonResponse({"error": "No default workspace found"}, status=400)

    code = data.get("code", "")
    if code is None:
        return JsonResponse({"error": "code cannot be null"}, status=400)
    input_schema = data.get("input_schema")
    commit_message = data.get("commit_message") or ""
    if len(commit_message) > 255:
        return JsonResponse({"error": "commit_message cannot exceed 255 characters"}, status=400)

    # Default input_schema for executable blocks
    if template.kind == SharedCodeKind.EXECUTABLE_BLOCK.value:
        if input_schema == {} or input_schema is None:
            input_schema = {"type": "object", "properties": {}}

    try:
        draft = SharedCodeVersion.objects.get_draft(template, workspace)
        if not draft:
            return JsonResponse({"error": "No draft found for this template"}, status=404)

        draft.code = code
        draft.input_schema = input_schema
        draft.commit_message = commit_message
        draft.content_hash = draft.compute_content_hash()
        draft.save(update_fields=["code", "input_schema", "commit_message", "content_hash", "updated_at"])

        return JsonResponse(SharedCodeVersionSerializer(draft).data, status=201)
    except Exception as e:
        Backend.error(f"Error creating shared code version: {e}")
        return JsonResponse({"error": str(e)}, status=500)


@api_view(["POST"])  # Publish draft as committed version
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def publish_version(request):
    user_info = getattr(request, "user_org_info", None) or get_user_org_info(request.propelauth_user)
    if user_info.get("error"):
        return JsonResponse({"error": "User not found"}, status=401)

    if not user_info.get("is_write_access", False):
        Backend.error("Invalid role for publish_version")
        return JsonResponse({"error": "Invalid"}, status=400)

    data: Dict[str, Any] = request.data if hasattr(request, "data") else json.loads(request.body)
    template_id = data.get("template_id")
    if not template_id:
        return JsonResponse({"error": "template_id is required"}, status=400)

    resolved_team = getattr(request, "resolved_team", None)
    if not resolved_team:
        return JsonResponse({"error": "team_id is required"}, status=400)

    try:
        template = SharedCodeTemplate.objects.select_related("team").get(
            id=template_id, org_id=user_info["org_id"]
        )
    except SharedCodeTemplate.DoesNotExist:
        return JsonResponse({"error": "Template not found"}, status=404)

    if str(template.team.id) != str(resolved_team.id):
        return JsonResponse({"error": "Access denied for requested team"}, status=403)

    workspace = Workspace.objects.filter(team=resolved_team, is_default=True).first()
    if not workspace:
        return JsonResponse({"error": "No default workspace found"}, status=400)

    try:
        committed = SharedCodeVersion.objects.publish(template, workspace)

        # Auto-push to git if enabled for this team
        team = template.team
        if team:
            trigger_git_export_if_enabled(
                team=team,
                commit_message=f"Publish shared code {template.name} v{committed.version}",
            )

        return JsonResponse(SharedCodeVersionSerializer(committed).data, status=200)
    except ValueError as e:
        return JsonResponse({"error": str(e)}, status=400)
    except Exception as e:
        Backend.error(f"Error publishing shared code version: {e}")
        return JsonResponse({"error": str(e)}, status=500)


@api_view(["POST"])  # List templates (team scoped by default)
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def list_templates(request):
    user_info = getattr(request, "user_org_info", None) or get_user_org_info(request.propelauth_user)
    if user_info.get("error"):
        return JsonResponse({"error": "User not found"}, status=401)

    data: Dict[str, Any] = request.data if hasattr(request, "data") else json.loads(request.body)

    page = int(data.get("page", 1))
    items_per_page = int(data.get("items_per_page", 10))
    keywords = (data.get("search") or "").strip()
    kind = (data.get("kind") or "").strip().lower() or None
    include_inactive = bool(data.get("include_inactive", False))

    resolved_team = getattr(request, "resolved_team", None)
    if not resolved_team:
        return JsonResponse({"error": "team_id is required"}, status=400)

    qs = SharedCodeTemplate.objects.filter(org_id=user_info["org_id"], team=resolved_team)
    # Default: only active
    if not include_inactive:
        qs = qs.filter(is_active=True)

    if kind:
        qs = qs.filter(kind=kind)

    if keywords:
        qs = qs.filter(Q(name__icontains=keywords) | Q(description__icontains=keywords))

    qs = qs.order_by("name", "created_at")

    items, total, pages = _paginate(qs, page, items_per_page)
    results = SharedCodeTemplateSerializer(items, many=True).data

    return JsonResponse(
        {
            "results": results,
            "pagination": {
                "page": page,
                "items_per_page": items_per_page,
                "total": total,
                "pages": pages,
            },
        },
        status=200,
    )


@api_view(["POST"])  # List versions for a template (team scoped)
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def list_versions(request):
    user_info = getattr(request, "user_org_info", None) or get_user_org_info(request.propelauth_user)
    if user_info.get("error"):
        return JsonResponse({"error": "User not found"}, status=401)

    data: Dict[str, Any] = request.data if hasattr(request, "data") else json.loads(request.body)
    template_id = data.get("template_id")
    if not template_id:
        return JsonResponse({"error": "template_id is required"}, status=400)

    page = int(data.get("page", 1))
    items_per_page = int(data.get("items_per_page", 10))

    try:
        template = SharedCodeTemplate.objects.select_related("team").get(id=template_id, org_id=user_info["org_id"])
    except SharedCodeTemplate.DoesNotExist:
        return JsonResponse({"error": "Template not found"}, status=404)

    resolved_team = getattr(request, "resolved_team", None)
    if not resolved_team:
        return JsonResponse({"error": "team_id is required"}, status=400)
    if str(template.team.id) != str(resolved_team.id):
        return JsonResponse({"error": "Access denied for requested team"}, status=403)

    workspace = Workspace.objects.filter(team=resolved_team, is_default=True).first()
    if not workspace:
        return JsonResponse({"error": "No default workspace found"}, status=400)

    status_filter = data.get("status")
    qs = SharedCodeVersion.objects.filter(template=template, workspace=workspace)
    if status_filter == PublishStatus.PUBLISHED.value:
        qs = qs.filter(version__isnull=False)
    elif status_filter == PublishStatus.DRAFT.value:
        qs = qs.filter(version__isnull=True)
    qs = qs.order_by(F("version").desc(nulls_first=True))

    items, total, pages = _paginate(qs, page, items_per_page)
    results = SharedCodeVersionSerializer(items, many=True).data

    return JsonResponse(
        {
            "results": results,
            "pagination": {
                "page": page,
                "items_per_page": items_per_page,
                "total": total,
                "pages": pages,
            },
        },
        status=200,
    )

@api_view(["POST"])  # Get single template by ID (team scoped)
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def get_template(request):
    user_info = getattr(request, "user_org_info", None) or get_user_org_info(request.propelauth_user)
    if user_info.get("error"):
        return JsonResponse({"error": "User not found"}, status=401)

    data: Dict[str, Any] = request.data if hasattr(request, "data") else json.loads(request.body)
    template_id = data.get("template_id")
    if not template_id:
        return JsonResponse({"error": "template_id is required"}, status=400)

    try:
        template = SharedCodeTemplate.objects.select_related("team").get(
            id=template_id, org_id=user_info["org_id"]
        )
    except SharedCodeTemplate.DoesNotExist:
        return JsonResponse({"error": "Template not found"}, status=404)

    resolved_team = getattr(request, "resolved_team", None)
    if not resolved_team:
        return JsonResponse({"error": "team_id is required"}, status=400)
    if str(template.team.id) != str(resolved_team.id):
        return JsonResponse({"error": "Access denied for requested team"}, status=403)

    return JsonResponse(SharedCodeTemplateSerializer(template).data, status=200)


@api_view(["POST"])  # Update a draft version (code/commit_message/input_schema)
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def update_version(request):
    user_info = getattr(request, "user_org_info", None) or get_user_org_info(request.propelauth_user)
    if user_info.get("error"):
        return JsonResponse({"error": "User not found"}, status=401)

    if not user_info.get("is_write_access", False):
        Backend.error("Invalid role for update_version")
        return JsonResponse({"error": "Invalid"}, status=400)

    data: Dict[str, Any] = request.data if hasattr(request, "data") else json.loads(request.body)
    version_id = data.get("version_id")
    if not version_id:
        return JsonResponse({"error": "version_id is required"}, status=400)

    try:
        version = (
            SharedCodeVersion.objects.select_related("template", "template__team")
            .get(id=version_id, template__org_id=user_info["org_id"])
        )
    except SharedCodeVersion.DoesNotExist:
        return JsonResponse({"error": "Version not found"}, status=404)

    resolved_team = getattr(request, "resolved_team", None)
    if not resolved_team:
        return JsonResponse({"error": "team_id is required"}, status=400)
    if str(version.template.team.id) != str(resolved_team.id):
        return JsonResponse({"error": "Access denied for requested team"}, status=403)

    # Only drafts (version=NULL) can be updated
    if version.version is not None:
        return JsonResponse({"error": "Only draft versions can be updated"}, status=400)

    allowed_fields = {"code", "commit_message", "input_schema"}
    update_payload = {k: v for k, v in (data or {}).items() if k in allowed_fields}
    if not update_payload:
        return JsonResponse({"error": "Nothing to update"}, status=400)

    # Normalize/validate payload
    if "code" in update_payload and update_payload["code"] is None:
        return JsonResponse({"error": "code cannot be null"}, status=400)
    if "commit_message" in update_payload and update_payload["commit_message"] is None:
        update_payload["commit_message"] = ""

    try:
        for field, value in update_payload.items():
            setattr(version, field, value)
        version.content_hash = version.compute_content_hash()
        update_fields = list(update_payload.keys()) + ["content_hash", "updated_at"]
        version.save(update_fields=update_fields)
        return JsonResponse(SharedCodeVersionSerializer(version).data, status=200)
    except Exception as e:
        Backend.error(f"Error updating shared code version: {e}")
        return JsonResponse({"error": str(e)}, status=500)
