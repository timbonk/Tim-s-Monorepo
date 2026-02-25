import json
import time
import traceback

from django.core.validators import URLValidator
from django.core.exceptions import ValidationError
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from auth.utils import auth, get_user_org_info
from accounts.permissions import HasValidTeamAccess
from logger import Backend
from services.github_service import trigger_git_export_if_enabled
from workspace.models import Workspace

from .models import LLMActionVersion, LLMActionTemplate, Status, default_input_schema
from .serializers import (
    LLMActionDraftSerializer,
    LLMActionTemplateAttachSerializer,
    LLMActionTemplateListSerializer,
    LLMActionTemplateSerializer,
    LLMActionVersionSerializer,
)
from .utils import test_action_backend
from agents.models import AgentAction
from django.db import transaction, IntegrityError
from django.db.models import Prefetch

# ---------------------------------------------------------------------------
# Helper Functions
# ---------------------------------------------------------------------------

def get_template_with_team_access(template_id, org_id, request):
    """
    Retrieve an LLMActionTemplate with team access enforcement.

    Returns: (template, error_response)
    - If successful: (template_object, None)
    - If error: (None, Response object with error)
    """
    resolved_team = getattr(request, 'resolved_team', None)
    base_qs = LLMActionTemplate.objects.filter(id=template_id, org_id=org_id)

    if not resolved_team:
        return None, Response({"error": "team_id is required"}, status=400)

    tpl = base_qs.filter(team_id=str(resolved_team.id)).first()

    if not tpl:
        return None, Response({"error": "template not found or access denied"}, status=404)

    return tpl, None


# ---------------------------------------------------------------------------
# Template Endpoints
# ---------------------------------------------------------------------------

@api_view(['GET'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def template_list(request):
    """List all action templates for the team with draft + version metadata."""
    user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if user_org_info.get('error'):
        return Response({"error": "User not found"}, status=401)

    org_id = user_org_info['org_id']

    resolved_team = getattr(request, 'resolved_team', None)
    if not resolved_team:
        return Response({"error": "team_id is required"}, status=400)

    workspace = Workspace.objects.filter(team=resolved_team, is_default=True).first()
    if not workspace:
        return Response({"error": "No default workspace found for this team"}, status=400)

    qs = LLMActionTemplate.objects.filter(
        org_id=org_id,
        team_id=str(resolved_team.id),
    ).prefetch_related(
        Prefetch('versions', queryset=LLMActionVersion.objects.filter(workspace=workspace)),
    ).order_by('name')

    return Response(
        LLMActionTemplateListSerializer(qs, many=True).data,
        status=200
    )


@api_view(['GET'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def template_attach_list(request):
    """List templates for the attach-actions modal (includes url in version summary)."""
    user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if user_org_info.get('error'):
        return Response({"error": "User not found"}, status=401)

    org_id = user_org_info['org_id']

    resolved_team = getattr(request, 'resolved_team', None)
    if not resolved_team:
        return Response({"error": "team_id is required"}, status=400)

    workspace = Workspace.objects.filter(team=resolved_team, is_default=True).first()
    if not workspace:
        return Response({"error": "No default workspace found for this team"}, status=400)

    qs = LLMActionTemplate.objects.filter(
        org_id=org_id,
        team_id=str(resolved_team.id),
    ).prefetch_related(
        Prefetch('versions', queryset=LLMActionVersion.objects.filter(workspace=workspace)),
    ).order_by('name')

    return Response(
        LLMActionTemplateAttachSerializer(qs, many=True).data,
        status=200
    )


@api_view(['GET'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def template_detail(request):
    """Retrieve a single action template with full draft + latest version data."""
    user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if user_org_info.get('error'):
        return Response({"error": "User not found"}, status=401)

    template_id = request.query_params.get('template_id')
    if not template_id:
        return Response({"error": "template_id is required"}, status=400)

    org_id = user_org_info['org_id']

    tpl, error_response = get_template_with_team_access(template_id, org_id, request)
    if error_response:
        return error_response

    workspace = Workspace.objects.filter(team=tpl.team, is_default=True).first()
    if not workspace:
        return Response({"error": "No default workspace found for this team"}, status=400)

    tpl = LLMActionTemplate.objects.filter(id=tpl.id).prefetch_related(
        Prefetch('versions', queryset=LLMActionVersion.objects.filter(workspace=workspace)),
    ).first()

    return Response(LLMActionTemplateSerializer(tpl).data, status=200)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def template_create(request):
    """Create a new action template with an initial draft version."""
    user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if user_org_info.get('error'):
        return Response({"error": "User not found"}, status=401)

    if not user_org_info.get('is_write_access', False):
        Backend.error("Invalid role")
        return Response({"error": "Invalid"}, status=400)

    org_id = user_org_info['org_id']
    user_id = user_org_info['user_id']
    payload = request.data or {}

    name = (payload.get('name') or '').strip()
    if not name:
        return Response({"error": "name is required"}, status=400)

    description = payload.get('description') or ''

    resolved_team = getattr(request, 'resolved_team', None)
    if not resolved_team:
        return Response({"error": "team_id is required"}, status=400)

    # Name uniqueness within team
    if LLMActionTemplate.objects.filter(org_id=org_id, team=resolved_team, name=name).exists():
        return Response({"error": "Name already used by another action template in this team"}, status=400)

    workspace = Workspace.objects.filter(team=resolved_team, is_default=True).first()
    if not workspace:
        return Response(
            {"error": f"No default workspace found for team {resolved_team.id}. Cannot create action."},
            status=400,
        )

    # Build full content payload with defaults for create
    content_data = {
        'method': payload.get('method', 'GET'),
        'url': payload.get('url') or '',
        'headers': payload.get('headers') or [],
        'input_schema': payload.get('input_schema') or default_input_schema(),
        'tested_fields': payload.get('tested_fields') or [],
    }
    content_serializer = LLMActionDraftSerializer(data=content_data)
    if not content_serializer.is_valid():
        return Response({"error": content_serializer.errors}, status=400)

    validated = content_serializer.validated_data

    try:
        with transaction.atomic():
            tpl = LLMActionTemplate.objects.create(
                org_id=org_id,
                team=resolved_team,
                name=name,
                description=description,
                user_id=user_id,
            )

            draft_fields = {
                **validated,
                'tested': False,
                # Deprecated fields for backward compat
                'name': name,
                'description': description,
                'org_id': org_id,
                'user_id': user_id,
                'status': Status.DRAFT.value,
                'team': resolved_team,
            }

            LLMActionVersion.objects.create_draft(
                template=tpl,
                workspace=workspace,
                **draft_fields,
            )

        # Prefetch versions scoped to workspace so the serializer sees only this workspace's data
        tpl = LLMActionTemplate.objects.filter(id=tpl.id).prefetch_related(
            Prefetch('versions', queryset=LLMActionVersion.objects.filter(workspace=workspace)),
        ).first()

        return Response(LLMActionTemplateSerializer(tpl).data, status=201)
    except IntegrityError:
        return Response({"error": "Name already used by another action template in this team"}, status=400)
    except ValidationError:
        return Response({"error": "Name conflicts with an existing action (identical slug). Please choose a more distinct name."}, status=400)
    except Exception as e:
        Backend.error(f"create action template failed: {e}\n{traceback.format_exc()}")
        return Response({"error": str(e)}, status=500)



@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def template_update(request):
    """Update template metadata and/or draft version content."""
    payload = request.data or {}
    template_id = payload.get('template_id')
    if not template_id:
        return Response({"error": "template_id is required"}, status=400)

    user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if user_org_info.get('error'):
        return Response({"error": "User not found"}, status=401)

    if not user_org_info.get('is_write_access', False):
        Backend.error("Invalid role")
        return Response({"error": "Invalid"}, status=400)

    org_id = user_org_info['org_id']

    tpl, error_response = get_template_with_team_access(template_id, org_id, request)
    if error_response:
        return error_response

    # --- Validate everything before writing anything ---

    # Validate template-level fields
    new_name = None
    if 'name' in payload:
        new_name = (payload.get('name') or '').strip()
        if not new_name:
            return Response({"error": "name cannot be empty"}, status=400)
        if LLMActionTemplate.objects.filter(
            org_id=org_id, team=tpl.team, name=new_name
        ).exclude(id=tpl.id).exists():
            return Response({"error": "Name already used by another action template in this team"}, status=400)

    new_description = payload.get('description') if 'description' in payload else None

    # Validate draft content fields (only those present in payload)
    raw_content = {}
    for field in ('method', 'url', 'headers', 'input_schema', 'tested_fields'):
        if field in payload:
            raw_content[field] = payload[field]

    content_fields = None
    if raw_content:
        content_serializer = LLMActionDraftSerializer(data=raw_content)
        if not content_serializer.is_valid():
            return Response({"error": content_serializer.errors}, status=400)
        content_fields = content_serializer.validated_data

    workspace = Workspace.objects.filter(team=tpl.team, is_default=True).first()
    if not workspace:
        return Response(
            {"error": f"No default workspace found for team {tpl.team_id}. Cannot update action draft."},
            status=400,
        )

    draft = LLMActionVersion.objects.get_draft(tpl, workspace)
    if not draft:
        return Response({"error": "No draft found for this template."}, status=404)

    # --- All validation passed — now write ---

    try:
        with transaction.atomic():
            update_fields = ['updated_at']
            if new_name is not None:
                tpl.name = new_name
                update_fields.append('name')
            if new_description is not None:
                tpl.description = new_description or ''
                update_fields.append('description')
            tpl.save(update_fields=update_fields)

            # Sync deprecated fields on the draft whenever template metadata changes,
            # even if no content fields were updated in this request.
            metadata_changed = new_name is not None or new_description is not None

            if content_fields:
                # If input_schema changed, reset tested
                if 'input_schema' in content_fields:
                    old_schema = draft.input_schema or {}
                    new_schema = content_fields.get('input_schema') or {}
                    if old_schema != new_schema:
                        content_fields['tested'] = False
                        content_fields['tested_fields'] = []

                # Deprecated fields sync
                content_fields['name'] = tpl.name
                content_fields['description'] = tpl.description

                LLMActionVersion.objects.update_draft(tpl, workspace, **content_fields)
            elif metadata_changed:
                LLMActionVersion.objects.update_draft(tpl, workspace, name=tpl.name, description=tpl.description)

        # Prefetch versions scoped to workspace so the serializer sees only this workspace's data
        tpl = LLMActionTemplate.objects.filter(id=tpl.id).prefetch_related(
            Prefetch('versions', queryset=LLMActionVersion.objects.filter(workspace=workspace)),
        ).first()

        return Response(LLMActionTemplateSerializer(tpl).data, status=200)
    except IntegrityError:
        return Response({"error": "Name already used by another action template in this team"}, status=400)
    except ValidationError:
        return Response({"error": "Name conflicts with an existing action (identical slug). Please choose a more distinct name."}, status=400)
    except Exception as e:
        Backend.error(f"update action template failed: {e}\n{traceback.format_exc()}")
        return Response({"error": str(e)}, status=500)


@api_view(['GET'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def template_versions(request):
    """List committed versions for a template (desc order)."""
    user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if user_org_info.get('error'):
        return Response({"error": "User not found"}, status=401)

    template_id = request.query_params.get('template_id') if hasattr(request, 'query_params') else None
    if not template_id:
        return Response({"error": "template_id is required"}, status=400)

    org_id = user_org_info['org_id']

    tpl, error_response = get_template_with_team_access(template_id, org_id, request)
    if error_response:
        return error_response

    workspace = Workspace.objects.filter(team=tpl.team, is_default=True).first()
    if not workspace:
        return Response(
            {"error": f"No default workspace found for team {tpl.team_id}."},
            status=400,
        )

    versions = tpl.versions.filter(workspace=workspace, version__isnull=False).order_by('-version')
    return Response(LLMActionVersionSerializer(versions, many=True).data, status=200)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def template_publish(request):
    """Publish draft as a new immutable version. Validates URL + tested."""
    user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if user_org_info.get('error'):
        return Response({"error": "User not found"}, status=401)

    if not user_org_info.get('is_write_access', False):
        Backend.error("Invalid role")
        return Response({"error": "Invalid"}, status=400)

    template_id = (request.data or {}).get('template_id')
    if not template_id and hasattr(request, 'query_params'):
        template_id = request.query_params.get('template_id')
    if not template_id:
        return Response({"error": "template_id is required"}, status=400)

    org_id = user_org_info['org_id']

    tpl, error_response = get_template_with_team_access(template_id, org_id, request)
    if error_response:
        return error_response

    workspace = Workspace.objects.filter(team=tpl.team, is_default=True).first()
    if not workspace:
        return Response(
            {"error": f"No default workspace found for team {tpl.team_id}. Cannot publish action."},
            status=400,
        )

    draft = LLMActionVersion.objects.get_draft(tpl, workspace)
    if not draft:
        return Response(
            {"error": "No draft found. Create or update the action draft before publishing."},
            status=400,
        )

    # Validate before publishing
    if not draft.url:
        return Response({"error": "URL is required before publishing"}, status=422)

    try:
        validator = URLValidator()
        validator(draft.url)
    except ValidationError:
        return Response({"error": "Invalid URL format"}, status=422)

    if not draft.tested:
        return Response({"error": "Action must be tested at least once before publishing"}, status=422)

    try:
        ver = LLMActionVersion.objects.publish(tpl, workspace)

        # Auto-push to git if enabled
        if tpl.team:
            trigger_git_export_if_enabled(
                team=tpl.team,
                commit_message=f"Publish action {tpl.name} v{ver.version}",
            )

        return Response(LLMActionVersionSerializer(ver).data, status=201)
    except IntegrityError:
        return Response(
            {"error": "A version was already published concurrently. Please refresh and try again."},
            status=409,
        )
    except Exception as e:
        Backend.error(f"publish action failed: {e}\n{traceback.format_exc()}")
        return Response({"error": str(e)}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def template_delete(request):
    """Delete an action template and cascade all versions."""
    user_org_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if user_org_info.get('error'):
        return Response({"error": "User not found"}, status=401)

    if not user_org_info.get('is_write_access', False):
        Backend.error("Invalid role")
        return Response({"error": "Invalid"}, status=400)

    template_id = (request.data or {}).get('template_id')
    if not template_id and hasattr(request, 'query_params'):
        template_id = request.query_params.get('template_id')
    if not template_id:
        return Response({"error": "template_id is required"}, status=400)

    org_id = user_org_info['org_id']

    tpl, error_response = get_template_with_team_access(template_id, org_id, request)
    if error_response:
        return error_response

    # Block deletion if any version is attached to agents
    version_ids = tpl.versions.values_list('id', flat=True)
    attached_count = AgentAction.objects.filter(action_id__in=version_ids).count()
    if attached_count > 0:
        return Response(
            {"error": f"Cannot delete: {attached_count} agent(s) are using this action. Detach them first."},
            status=400,
        )

    name = tpl.name
    deleted_id = str(tpl.id)
    tpl.delete()

    # Trigger git export to reflect deletion
    resolved_team = getattr(request, 'resolved_team', None)
    if resolved_team:
        trigger_git_export_if_enabled(
            team=resolved_team,
            commit_message=f"Delete action {name}",
        )

    return Response({"success": True, "deleted_template_id": deleted_id, "name": name}, status=200)


# ---------------------------------------------------------------------------
# Test Action Endpoint (updated for template-based flow)
# ---------------------------------------------------------------------------

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def test_action(request):
    try:
        start_time = time.time()

        user_org_info = get_user_org_info(request.propelauth_user)
        if user_org_info.get('error'):
            return Response({
                "status_code": 401,
                "error": "User not found",
                "data": None,
                "duration": round((time.time() - start_time) * 1000, 2)
            }, status=401)

        if not user_org_info.get('is_write_access', False):
            Backend.error("Invalid role")
            return Response({
                "status_code": 400,
                "error": "Unable to test",
                "data": None,
                "duration": round((time.time() - start_time) * 1000, 2)
            }, status=400)

        try:
            body = json.loads(request.body)
            input_values = body['input_values']
            template_id = body.get('template_id')
        except (json.JSONDecodeError, KeyError) as e:
            return Response({
                "status_code": 400,
                "error": f"Invalid request body: {str(e)}",
                "data": None,
                "duration": round((time.time() - start_time) * 1000, 2)
            }, status=400)

        if not template_id:
            return Response({
                "status_code": 400,
                "error": "template_id is required",
                "data": None,
                "duration": round((time.time() - start_time) * 1000, 2)
            }, status=400)

        org_id = user_org_info['org_id']
        user_id = user_org_info['user_id']

        tpl, error_response = get_template_with_team_access(template_id, org_id, request)
        if error_response:
            return Response({
                "status_code": error_response.status_code,
                "error": error_response.data.get("error", "Template not found"),
                "data": None,
                "duration": round((time.time() - start_time) * 1000, 2)
            }, status=error_response.status_code)

        workspace = Workspace.objects.filter(team=tpl.team, is_default=True).first()
        draft = LLMActionVersion.objects.get_draft(tpl, workspace) if workspace else None
        if not draft:
            return Response({
                "status_code": 404,
                "error": "No draft found for this template",
                "data": None,
                "duration": round((time.time() - start_time) * 1000, 2)
            }, status=404)

        action_data = {
            'id': draft.id,
            'method': draft.method,
            'url': draft.url,
            'headers': draft.headers,
            'input_schema': draft.input_schema,
            'org_id': org_id,
            'user_id': user_id,
            'team_id': str(tpl.team_id) if tpl.team_id else None,
        }

        response_data, status_code = test_action_backend(action_data, input_values)

        duration = round((time.time() - start_time) * 1000, 2)

        if response_data is None or status_code is None:
            return Response({
                "status_code": 500,
                "error": "Failed to get response from the API",
                "data": None,
                "duration": duration
            }, status=500)

        if isinstance(response_data, dict) and "error" in response_data:
            return Response({
                "status_code": status_code,
                "error": response_data["error"],
                "details": response_data.get("details"),
                "data": None,
                "duration": duration
            }, status=status_code)

        if not (200 <= status_code < 300):
            return Response({
                "status_code": status_code,
                "data": response_data,
                "duration": duration,
                "error": "API returned an error response"
            }, status=200)

        # Mark draft as tested only after a successful test
        try:
            draft.tested = True
            draft.save(update_fields=['tested', 'updated_at'])
        except Exception as e:
            Backend.warning(f"Error updating action test status: {str(e)}")

        return Response({
            "status_code": status_code,
            "data": response_data,
            "duration": duration,
            "error": None
        }, status=200)

    except Exception as e:
        duration = round((time.time() - start_time) * 1000, 2)
        Backend.error(f"Error: {str(e)}, traceback: {traceback.format_exc()}")
        return Response({
            "status_code": 500,
            "error": str(e),
            "data": None,
            "duration": duration
        }, status=500)
