import traceback

from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.db import IntegrityError
from django.db.models import Prefetch
from django.http import JsonResponse
import json
from clients.jobs import jobs_client

from auth.utils import auth
from accounts.permissions import HasValidTeamAccess, require_service_auth
from logger import Backend
from services.github_service import trigger_git_export_if_enabled

from agents.models import Agent
from agents.models import (
    SharedPolicyTemplate,
    SharedPolicyVersion,
    AgentSharedPolicyAttachment,
)
from agents.models.experiments import ExperimentGroup
from agents.types import ExperimentStatus
from agents.serializers import (
    SharedPolicyTemplateSerializer,
    SharedPolicyVersionSerializer,
    AgentAttachmentResolvedSerializer,
)
from auth.utils import get_user_org_info
from auth.types import AuthRole
from agents.utils import normalize_id
from shared.utils.git_utils import to_git_name, is_valid_git_name
from agents.policy.policy_defaults.scenario import DEFAULT_SCENARIO
from agents.types.policy_types import PolicyType
from workspace.models import Workspace


# ---------------------------------------------------------------------------
# Helper Functions - DRY principles for repeated team access patterns
# ---------------------------------------------------------------------------

def get_template_with_team_access(template_id, org_id, request):
    """
    Retrieve a SharedPolicyTemplate with team access enforcement.

    Returns: (template, error_response)
    - If successful: (template_object, None)
    - If error: (None, Response object with error)
    """
    resolved_team = getattr(request, 'resolved_team', None)
    base_qs = SharedPolicyTemplate.objects.filter(id=template_id, org_id=org_id)

    if not resolved_team:
        return None, Response({"error": "team_id is required"}, status=400)

    tpl = base_qs.filter(team_id=str(resolved_team.id)).first()

    if not tpl:
        return None, Response({"error": "template not found or access denied"}, status=404)

    return tpl, None


def validate_agent_team_access(agent, user_org_id, request):
    """
    Validate user has access to agent's team.

    Returns: error_response or None
    - If error: Response object with error
    - If success: None
    """
    if agent.agent_template.org_id != user_org_id:
        return Response({"error": "Access denied for agent's org"}, status=403)

    resolved_team = getattr(request, 'resolved_team', None)
    if not resolved_team:
        return Response({"error": "team_id is required"}, status=400)

    if str(agent.agent_template.team_id) != str(resolved_team.id):
        return Response({"error": "Access denied for requested team"}, status=403)

    return None


# ---------------------------------------------------------------------------
# Shared Policy Templates (list/create/update/detail/versions/publish)
# ---------------------------------------------------------------------------

@api_view(["GET"])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def shared_policy_templates_list(request):
    user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if 'error' in user_info:
        return Response({"error": user_info['error']}, status=404)
    org_id = user_info['org_id']

    resolved_team = getattr(request, 'resolved_team', None)
    if not resolved_team:
        return Response({"error": "team_id is required"}, status=400)

    # Filter templates to the active team
    qs = SharedPolicyTemplate.objects.filter(
        org_id=org_id,
        team_id=str(resolved_team.id)
    ).order_by('name')

    qs = qs.prefetch_related(
        Prefetch(
            'agent_attachments',
            queryset=AgentSharedPolicyAttachment.objects.select_related(
                'agent__agent_template__team', 'pinned_version'
            ).prefetch_related(
                Prefetch(
                    'agent__experiment_variants',
                    queryset=ExperimentGroup.objects.filter(
                        experiment__status=ExperimentStatus.RUNNING
                    ),
                    to_attr='running_experiment_groups'
                )
            ).only(
                'id', 'agent_id', 'template_id', 'pinned_version_id',
                'agent__id', 'agent__version', 'agent__agent_template_id',
                'agent__agent_template__id', 'agent__agent_template__name',
                'agent__agent_template__live_version_id', 'agent__agent_template__team_id',
                'pinned_version__id', 'pinned_version__version',
            )
        ),
        Prefetch(
            'versions',
            queryset=SharedPolicyVersion.objects.committed().filter(computed__isnull=False).order_by('-version'),
            to_attr='computed_versions_list'
        )
    )

    # Serialize templates
    data = SharedPolicyTemplateSerializer(qs, many=True).data

    # Build a lookup dict for latest versions (first item in ordered list)
    # This avoids any additional queries in the loop
    template_latest_versions = {}
    for template in qs:
        computed_versions = getattr(template, 'computed_versions_list', [])
        template_latest_versions[template.id] = computed_versions[0] if computed_versions else None

    # Add attached agents information for each template
    for template, template_data in zip(qs, data):
        attached_agents = []
        latest_version = template_latest_versions.get(template.id)

        for attachment in template.agent_attachments.all():
            agent = attachment.agent
            agent_template = agent.agent_template

            # Filter to only show agents from the active team
            if str(agent_template.team_id) != str(resolved_team.id):
                continue

            # Determine if using latest version
            # Logic: No pinned version means always using latest (auto-updates)
            #        Pinned version = latest means explicitly pinned to latest
            #        Pinned version != latest means outdated
            if attachment.pinned_version:
                is_using_latest = latest_version is not None and attachment.pinned_version.id == latest_version.id
            else:
                # No pinned version = automatically uses latest
                is_using_latest = True

            # Check if agent is part of a running experiment (prefetched)
            is_in_experiment = len(getattr(agent, 'running_experiment_groups', [])) > 0

            agent_info = {
                'agent_id': agent.id,
                'agent_name': agent_template.name,
                'agent_version': str(agent.version),
                'template_id': agent_template.id,
                'is_draft': agent.is_draft,
                'is_live': agent_template.live_version_id == agent.id if agent_template.live_version_id else False,
                'is_in_experiment': is_in_experiment,
                'pinned_version_id': attachment.pinned_version.id if attachment.pinned_version else None,
                'pinned_version_number': attachment.pinned_version.version if attachment.pinned_version else None,
                'is_using_latest': is_using_latest,
                'attachment_id': attachment.id,
            }
            attached_agents.append(agent_info)

        template_data['attached_agents'] = attached_agents
        template_data['attached_agents_count'] = len(attached_agents)

    return Response(data, status=200)


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def shared_policy_template_create(request):
    payload = request.data or {}
    user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if 'error' in user_info:
        return Response({"error": user_info['error']}, status=404)
    if not user_info.get('is_write_access', False):
        Backend.error("Invalid role")
        return Response({"error": "Invalid"}, status=400)
    org_id = user_info['org_id']
    user_id = user_info['user_id']
    name = (payload.get('name') or '').strip()
    if not name:
        return Response({"error": "name is required"}, status=400)
    description = payload.get('description') or ''
    runtime_condition_expr = (payload.get('runtime_condition_expr') or '').strip()
    # Optional future-proofing: accept section_type but only allow SCENARIO for now
    section_type = (payload.get('section_type') or PolicyType.SCENARIO).upper()
    if section_type != PolicyType.SCENARIO:
        return Response({"error": "Only SCENARIO section_type is supported at this time"}, status=400)
    blocks_draft = payload.get('blocks_draft') or {}
    # If client didn't provide blocks, seed with default scenario template for better UX
    try:
        if not isinstance(blocks_draft, dict) or not blocks_draft.get('blocks'):
            blocks_draft = DEFAULT_SCENARIO.model_dump(mode="json")
    except Exception:
        blocks_draft = DEFAULT_SCENARIO.model_dump(mode="json")
    # Team is required - no org-scope templates
    resolved_team = getattr(request, 'resolved_team', None)
    if not resolved_team:
        return Response({"error": "team_id is required"}, status=400)
    team_obj = resolved_team

    # Name uniqueness within team
    if SharedPolicyTemplate.objects.filter(org_id=org_id, team=team_obj, name=name).exists():
        return Response({"error": "Name already used by another template in this team"}, status=400)

    git_name = (payload.get('git_name') or '').strip()
    if git_name:
        git_name = git_name.lower()
        if not is_valid_git_name(git_name):
            return Response({"error": "git_name must be lowercase kebab-case (letters, numbers, hyphens)"}, status=400)
    else:
        git_name = to_git_name(name)
        if not git_name:
            return Response({"error": "name must include at least one alphanumeric character"}, status=400)

    if SharedPolicyTemplate.objects.filter(org_id=org_id, team=team_obj, git_name=git_name).exists():
        return Response({"error": "git_name already used by another template in this team"}, status=400)

    workspace = Workspace.objects.filter(team=team_obj, is_default=True).first()
    if not workspace:
        return Response({"error": f"No default workspace found for team {team_obj.id}. Cannot create shared policy."}, status=400)
        
    try:
        tpl = SharedPolicyTemplate.objects.create(
            org_id=org_id,
            team=team_obj,
            policy_type=section_type,
            name=name,
            git_name=git_name,
            description=description,
            blocks_draft=blocks_draft,  # Rollback safety: still populate deprecated column
            created_by_id=user_id,
        )

        SharedPolicyVersion.objects.create_draft(
            template=tpl,
            workspace=workspace,
            blocks_snapshot=blocks_draft,
            runtime_condition_expr=runtime_condition_expr,
        )

        return Response(SharedPolicyTemplateSerializer(tpl).data, status=201)
    except Exception as e:
        Backend.error(f"create shared scenario failed: {e}\n{traceback.format_exc()}")
        return Response({"error": str(e)}, status=500)


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def shared_policy_template_update(request):
    payload = request.data or {}
    template_id = payload.get('template_id')
    if not template_id:
        return Response({"error": "template_id is required"}, status=400)

    user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if 'error' in user_info:
        return Response({"error": user_info['error']}, status=404)
    if not user_info.get('is_write_access', False):
        return Response({"error": "Invalid permissions"}, status=400)

    org_id = user_info['org_id']

    # Get template with team access enforcement
    tpl, error_response = get_template_with_team_access(template_id, org_id, request)
    if error_response:
        return error_response
    original_name = tpl.name
    original_git_name = tpl.git_name

    # Team changes - team must always be set (no org-scope)
    team_id = payload.get('team_id', 'NOCHANGE')
    if team_id != 'NOCHANGE':
        if not team_id:
            return Response({"error": "team_id is required (cannot set to null)"}, status=400)
        resolved_team = getattr(request, 'resolved_team', None)
        if not resolved_team or str(resolved_team.id) != str(team_id):
            return Response({"error": "Access denied for requested team"}, status=403)
        tpl.team = resolved_team

    new_name = None
    if 'name' in payload:
        new_name = (payload.get('name') or '').strip()
        tpl.name = new_name
    new_git_name = None
    if 'git_name' in payload:
        new_git_name = (payload.get('git_name') or '').strip().lower()
        if not new_git_name:
            return Response({"error": "git_name cannot be empty"}, status=400)
        if not is_valid_git_name(new_git_name):
            return Response({"error": "git_name must be lowercase kebab-case (letters, numbers, hyphens)"}, status=400)
        tpl.git_name = new_git_name
    if 'description' in payload:
        tpl.description = payload.get('description') or ''
    draft = None
    draft_update_fields: list[str] = []
    if 'blocks_draft' in payload or 'runtime_condition_expr' in payload:
        update_targets = [field for field in ['blocks_draft', 'runtime_condition_expr'] if field in payload]
        update_targets_str = ", ".join(update_targets)

        # Resolve draft row now, but persist only after uniqueness validation passes.
        workspace = Workspace.objects.filter(team=tpl.team, is_default=True).first()
        if not workspace:
            return Response(
                {"error": f"No default workspace for team {tpl.team_id}. Cannot update {update_targets_str}."},
                status=400,
            )

        draft = SharedPolicyVersion.objects.get_draft(tpl, workspace)
        if not draft:
            return Response(
                {"error": f"No draft version row found for template {tpl.id}. Cannot update {update_targets_str}."},
                status=400,
            )

        if 'blocks_draft' in payload:
            draft.blocks_snapshot = payload.get('blocks_draft') or {}
            draft_update_fields.append('blocks_snapshot')
        if 'runtime_condition_expr' in payload:
            draft.runtime_condition_expr = (payload.get('runtime_condition_expr') or '').strip()
            draft_update_fields.append('runtime_condition_expr')
        if draft_update_fields:
            draft.content_hash = draft.compute_content_hash()
            draft_update_fields.extend(['content_hash', 'updated_at'])
    # Optional future-proofing: accept section_type but only allow SCENARIO for now
    if 'section_type' in payload:
        section_type = (payload.get('section_type') or PolicyType.SCENARIO).upper()
        if section_type != PolicyType.SCENARIO:
            return Response({"error": "Only SCENARIO section_type is supported at this time"}, status=400)
        tpl.policy_type = section_type

    # Validate name uniqueness within team
    if new_name is not None or team_id != 'NOCHANGE':
        if SharedPolicyTemplate.objects.filter(org_id=org_id, team=tpl.team, name=tpl.name).exclude(id=tpl.id).exists():
            return Response({"error": "Name already used by another template in this team"}, status=400)
    # Validate git_name uniqueness within team
    if new_git_name is not None or team_id != 'NOCHANGE':
        if SharedPolicyTemplate.objects.filter(org_id=org_id, team=tpl.team, git_name=tpl.git_name).exclude(id=tpl.id).exists():
            return Response({"error": "git_name already used by another template in this team"}, status=400)

    if draft and draft_update_fields:
        draft.save(update_fields=draft_update_fields)

    tpl.save()
    if tpl.team and (tpl.name != original_name or tpl.git_name != original_git_name):
        commit_message = f"Update shared policy {tpl.name}"
        if original_name and tpl.name != original_name:
            commit_message = f"Rename shared policy {original_name} to {tpl.name}"
        trigger_git_export_if_enabled(
            team=tpl.team,
            commit_message=commit_message,
        )
    return Response(SharedPolicyTemplateSerializer(tpl).data, status=200)


@api_view(["GET"])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def shared_policy_template_versions(request):
    user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if 'error' in user_info:
        return Response({"error": user_info['error']}, status=404)

    template_id = request.query_params.get('template_id') if hasattr(request, 'query_params') else None
    if not template_id:
        return Response({"error": "template_id is required"}, status=400)

    org_id = user_info['org_id']

    # Get template with team access enforcement
    tpl, error_response = get_template_with_team_access(template_id, org_id, request)
    if error_response:
        return error_response

    versions = tpl.versions.committed().order_by('-version')
    return Response(SharedPolicyVersionSerializer(versions, many=True).data, status=200)


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def shared_policy_template_publish(request):
    user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if 'error' in user_info:
        return Response({"error": user_info['error']}, status=404)
    if not user_info.get('is_write_access', False):
        return Response({"error": "Invalid permissions"}, status=400)

    # Get template_id from either body or query params
    template_id = (request.data or {}).get('template_id')
    if not template_id and hasattr(request, 'query_params'):
        template_id = request.query_params.get('template_id')
    if not template_id:
        return Response({"error": "template_id is required"}, status=400)

    org_id = user_info['org_id']

    # Get template with team access enforcement
    tpl, error_response = get_template_with_team_access(template_id, org_id, request)
    if error_response:
        return error_response

    try:
        # Read blocks from draft row (version=NULL) — the canonical source
        workspace = Workspace.objects.filter(team=tpl.team, is_default=True).first()
        if not workspace:
            return Response(
                {"error": f"No default workspace found for team {tpl.team_id}. Cannot publish shared policy."},
                status=400
            )
        try:
            ver = SharedPolicyVersion.objects.publish(tpl, workspace)
        except ValueError:
            return Response(
                {"error": "No draft found. Create or update the policy draft before publishing."},
                status=400
            )

        # Enqueue job to compute version.computed
        try:
            jobs_client.publish_shared_policy(
                template_id=str(tpl.id),
                version_id=str(ver.id),
                org_id=org_id,
                policy_type=tpl.policy_type,
                blocks_snapshot=ver.blocks_snapshot,
                runtime_condition_expr=ver.runtime_condition_expr or "",
            )
        except Exception as job_exc:
            Backend.error(f"Failed to enqueue compute job for version {ver.id}: {job_exc}")
            # Non-blocking; return version even if job fails to queue

        # Auto-push to git if enabled for this team
        if tpl.team:
            trigger_git_export_if_enabled(
                team=tpl.team,
                commit_message=f"Publish shared policy {tpl.name} v{ver.version}",
            )

        return Response(SharedPolicyVersionSerializer(ver).data, status=201)
    except IntegrityError:
        return Response({"error": "Something went wrong, please try again."}, status=409)
    except Exception as e:
        Backend.error(f"publish shared scenario failed: {e}\n{traceback.format_exc()}")
        return Response({"error": str(e)}, status=500)


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def shared_policy_template_delete(request):
    """Delete a shared scenario template and cascade versions + attachments."""
    user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if 'error' in user_info:
        return Response({"error": user_info['error']}, status=404)
    if not user_info.get('is_write_access', False):
        return Response({"error": "Invalid permissions"}, status=400)

    # Get template_id from either body or query params
    template_id = (request.data or {}).get('template_id')
    if not template_id and hasattr(request, 'query_params'):
        template_id = request.query_params.get('template_id')
    if not template_id:
        return Response({"error": "template_id is required"}, status=400)

    org_id = user_info['org_id']

    # Get template with team access enforcement
    tpl, error_response = get_template_with_team_access(template_id, org_id, request)
    if error_response:
        return error_response

    # Prevent delete if there are agent attachments
    attached_count = AgentSharedPolicyAttachment.objects.filter(template=tpl, org_id=org_id).count()
    if attached_count > 0:
        return Response({
            "error": f"Cannot delete template while attached to {attached_count} agent(s). Detach from all agents first."
        }, status=400)

    name = tpl.name
    tpl.delete()  # cascades versions + attachments (when no attachments remain)

    return Response({"success": True, "deleted_template_id": str(template_id), "name": name}, status=200)


@api_view(["GET"])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def shared_policies_list_for_agent(request):
    """Return current attachments for an agent (with resolved version details)."""
    user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if 'error' in user_info:
        return Response({"error": user_info['error']}, status=404)

    agent_id = request.query_params.get('agent_id')
    if not agent_id:
        return Response({"error": "agent_id is required"}, status=400)

    try:
        agent = Agent.objects.get(id=agent_id)
    except Agent.DoesNotExist:
        return Response({"error": "agent not found"}, status=404)

    user_org_id = user_info['org_id']

    # Validate agent team access
    error_response = validate_agent_team_access(agent, user_org_id, request)
    if error_response:
        return error_response

    attachments = AgentSharedPolicyAttachment.objects.filter(
        agent=agent, org_id=agent.agent_template.org_id
    ).select_related('template', 'pinned_version')

    payloads = []
    for att in attachments:
        # Resolve version (pinned or latest committed — exclude drafts)
        ver = att.pinned_version if att.pinned_version_id else att.template.versions.committed().order_by('-version').first()
        if not ver:
            continue
        payloads.append({
            'template_id': str(att.template.id),
            'template_name': att.template.name,
            'pinned_version_id': str(att.pinned_version.id) if att.pinned_version_id else None,
            'resolved_version': ver,
        })

    # Use serializer to shape response; excludes computed to avoid leaking system prompt
    serializer = AgentAttachmentResolvedSerializer(payloads, many=True)
    return Response(serializer.data, status=200)


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def shared_policies_attach(request):
    """Attach a shared policy (scenario) to an agent (optionally pin to a version).

    Note: This endpoint only creates/updates the AgentSharedPolicyAttachment.
    It does NOT modify the agent's system_prompt_config. The SPC will be
    updated during the agent rebuild job.
    """
    payload = request.data or {}
    agent_id = payload.get('agent_id')
    template_id = payload.get('template_id')
    version_id = payload.get('version_id')  # required

    if not agent_id or not template_id:
        return Response({"error": "agent_id and template_id are required"}, status=400)
    if not version_id:
        return Response({"error": "version_id is required to attach a published version"}, status=400)

    try:
        agent = Agent.objects.get(id=agent_id)
    except Agent.DoesNotExist:
        return Response({"error": "agent not found"}, status=404)

    user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if 'error' in user_info:
        return Response({"error": user_info['error']}, status=404)
    if not user_info.get('is_write_access', False):
        return Response({"error": "Invalid permissions"}, status=400)

    user_org_id = user_info['org_id']
    user_id = user_info['user_id']
    org_id = agent.agent_template.org_id

    # Validate agent team access
    error_response = validate_agent_team_access(agent, user_org_id, request)
    if error_response:
        return error_response

    # Get template with team access enforcement (org-scoped always accessible, team-scoped requires team context)
    tpl, error_response = get_template_with_team_access(template_id, org_id, request)
    if error_response:
        return error_response
    if not tpl:
        return Response({"error": "template not found or access denied"}, status=404)

    # Resolve version
    ver = SharedPolicyVersion.objects.filter(id=version_id, template=tpl).first()
    if not ver:
        return Response({"error": "version not found for template"}, status=404)

    # Reject draft versions (version=NULL) — only committed versions can be attached
    if ver.version is None:
        return Response({"error": "Cannot attach a draft version. Publish the policy first."}, status=400)

    # Collision check with local scenarios by normalized id
    normalized = normalize_id(tpl.name)
    local_names = [((s or {}).get('name') or '') for s in (agent.policies.scenarios or [])]
    local_ids = {normalize_id(n) for n in local_names}
    if normalized in local_ids:
        return Response({"error": f"A local scenario with id '{normalized}' already exists. Rename the local scenario or the shared template."}, status=400)

    # Prevent duplicate attachment collisions by normalized id across different templates
    existing_attached_names = [
        normalize_id(a.template.name)
        for a in AgentSharedPolicyAttachment.objects.filter(agent=agent, org_id=org_id).select_related('template')
        if a.template_id != tpl.id
    ]
    tpl_norm = normalize_id(tpl.name)
    if tpl_norm in set(existing_attached_names):
        return Response({
            "error": f"A shared scenario with id '{tpl_norm}' is already attached to this agent. Rename the template or detach the existing one first."
        }, status=400)

    # Upsert attachment - user_id is already validated above
    created_by_id = user_id

    att, created = AgentSharedPolicyAttachment.objects.get_or_create(
        agent=agent,
        org_id=org_id,
        template=tpl,
        defaults={'pinned_version': ver, 'created_by_id': created_by_id},
    )
    if not created:
        # Update to new version
        att.pinned_version = ver
        att.save(update_fields=['pinned_version'])

    return Response({
        "success": True,
        "attachment_id": str(att.id),
        "agent_id": str(agent.id),
        "template_id": str(tpl.id),
        "pinned_version_id": str(att.pinned_version.id) if att.pinned_version_id else None,
    }, status=200)


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def shared_policies_detach(request):
    payload = request.data or {}
    agent_id = payload.get('agent_id')
    template_id = payload.get('template_id')
    if not agent_id or not template_id:
        return Response({"error": "agent_id and template_id are required"}, status=400)

    try:
        agent = Agent.objects.get(id=agent_id)
    except Agent.DoesNotExist:
        return Response({"error": "agent not found"}, status=404)

    user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if 'error' in user_info:
        return Response({"error": user_info['error']}, status=404)
    if not user_info.get('is_write_access', False):
        return Response({"error": "Invalid permissions"}, status=400)

    user_org_id = user_info['org_id']
    org_id = agent.agent_template.org_id

    # Validate agent team access
    error_response = validate_agent_team_access(agent, user_org_id, request)
    if error_response:
        return error_response

    # Get template with team access enforcement (same logic as other endpoints)
    tpl, error_response = get_template_with_team_access(template_id, org_id, request)
    if error_response:
        return error_response
    if not tpl:
        return Response({"error": "template not found or access denied"}, status=404)

    deleted = AgentSharedPolicyAttachment.objects.filter(
        agent=agent, org_id=org_id, template=tpl
    ).delete()

    return Response({
        "success": True,
        "deleted": deleted[0] > 0,
        "agent_id": str(agent.id),
        "template_id": str(tpl.id),
    }, status=200)


@api_view(["POST"])
@permission_classes([require_service_auth({'jobs'})])
def shared_policy_version_update_computed(request):
    """
    Jobs-only endpoint to persist computed metadata for a shared policy version.

    Expected payload:
    {
        "version_id": str,
        "org_id": str,
        "computed": dict  # e.g., ScenarioSection for SCENARIO
    }
    """
    try:
        payload = json.loads(request.body or '{}')
    except Exception:
        return JsonResponse({"error": "Invalid JSON"}, status=400)
    
    version_id = payload.get('version_id')
    org_id = payload.get('org_id')
    computed = payload.get('computed')
    
    if not version_id or not org_id or computed is None:
        return JsonResponse({"error": "version_id, org_id, and computed are required"}, status=400)
    
    try:
        # Validate version exists and belongs to org
        version = SharedPolicyVersion.objects.select_related('template').filter(
            id=version_id, template__org_id=org_id
        ).first()
        if not version:
            return JsonResponse({"error": "version not found or access denied"}, status=404)

        # Reject draft versions (version=NULL)
        if version.version is None:
            return JsonResponse({"error": "Cannot update computed on a draft version"}, status=400)

        # Update computed field
        version.computed = computed
        version.save(update_fields=['computed'])
        
        Backend.info(f"Set computed for version {version_id} in org {org_id}")
        return JsonResponse({"success": True, "version_id": str(version_id)}, status=200)
        
    except Exception as e:
        Backend.error(f"Failed to set version computed: {e}\n{traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=500)


@api_view(["POST"])
@permission_classes([auth.IsUserAuthenticated])
def shared_policy_version_edit(request):
    """
    GigaML-only endpoint to update internal metadata for a published version.
    
    Expected payload:
    {
        "version_id": str,
        "summary": str (optional),
        "scenario_prompt": str (optional),
        "runtime_condition_expr": str (optional)
    }
    """
    user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if 'error' in user_info:
        return Response({"error": user_info['error']}, status=404)
    
    # Check if user is GigaML employee (INTERNAL_OWNER role)
    role = user_info.get('role')
    if role != AuthRole.INTERNAL_OWNER:
        return Response({"error": "Internal feature - Giga employees only"}, status=403)
    
    payload = request.data or {}
    version_id = payload.get('version_id')
    summary = payload.get('summary')
    scenario_prompt = payload.get('scenario_prompt')
    runtime_condition_expr = payload.get('runtime_condition_expr')
    
    if not version_id:
        return Response({"error": "version_id is required"}, status=400)
    
    if summary is None and scenario_prompt is None and runtime_condition_expr is None:
        return Response(
            {"error": "At least one of summary, scenario_prompt, or runtime_condition_expr must be provided"},
            status=400,
        )
    
    try:
        # Fetch version with template relationship
        version = SharedPolicyVersion.objects.select_related('template').filter(id=version_id).first()
        if not version:
            return Response({"error": "version not found"}, status=404)
        
        # Verify version belongs to user's org
        if version.template.org_id != user_info['org_id']:
            return Response({"error": "Access denied"}, status=403)
        
        # Ensure computed field exists and has scenario_section
        if not version.computed:
            version.computed = {}
        if 'scenario_section' not in version.computed:
            version.computed['scenario_section'] = {}
        
        # Update fields if provided
        update_fields: list[str] = []
        if summary is not None:
            version.computed['scenario_section']['summary'] = summary
            update_fields.append('computed')
        if scenario_prompt is not None:
            version.computed['scenario_section']['scenario_prompt'] = scenario_prompt
            if 'computed' not in update_fields:
                update_fields.append('computed')
        if runtime_condition_expr is not None:
            normalized_expr = (runtime_condition_expr or '').strip()
            version.runtime_condition_expr = normalized_expr
            version.computed['scenario_section']['runtime_condition_expr'] = normalized_expr
            version.content_hash = version.compute_content_hash()
            update_fields.extend(['runtime_condition_expr', 'computed', 'content_hash'])
        
        # Save the version
        if update_fields:
            version.save(update_fields=sorted(set(update_fields + ['updated_at'])))
        
        Backend.info(f"Updated internal metadata for version {version_id} by user {user_info['user_id']}")
        return Response({"success": True, "version_id": str(version_id)}, status=200)
        
    except Exception as e:
        Backend.error(f"Failed to update version internal metadata: {e}\n{traceback.format_exc()}")
        return Response({"error": str(e)}, status=500)