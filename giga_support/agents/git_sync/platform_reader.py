"""
Data collection service for Git export - returns structured data without filesystem operations.

This service fetches all agent and shared resource data needed for export,
returning it as structured dictionaries. The actual filesystem operations
(YAML/JSON file creation) happen in the jobs/git_sync service.
"""

import traceback
from collections import defaultdict
from typing import Any, Callable, Dict, List, Optional, Sequence

from django.db.models import OuterRef, Prefetch, Q, Subquery

from django.forms.models import model_to_dict
from django.utils.timezone import now

from accounts.models import Team
from actions.models import LLMActionVersion, LLMActionTemplate
from agents.models import (
    Agent,
    AgentAction,
    AgentPolicy,
    AgentSharedCodeAttachment,
    AgentSharedPolicyAttachment,
    AgentTemplate,
    SharedCodeTemplate,
    SharedCodeVersion,
    SharedPolicyTemplate,
    SharedPolicyVersion,
    TestCase,
    TestCaseTemplate,
    VoiceConfig,
)
from workspace.models import Workspace
from agents.defaults import DEFAULT_VOICE_SCHEMA
from agents.git_sync.constants import AGENT_EXTENDED_CONFIG_FIELDS, VOICE_CONFIG_EXCLUDE_FIELDS
from agents.types.base_types import AgentType
from logger import Backend


def get_team_export_data(
    team_id: str,
) -> Dict[str, Any]:
    """
    Collect all data needed for team export without filesystem operations.

    Returns structured data that can be converted to YAML/JSON files by the caller.
    """
    Backend.info(f"Collecting export data for team {team_id}")

    # Get org_id from team
    try:
        team = Team.objects.get(id=team_id)
        org_id = team.org_id
    except Team.DoesNotExist:
        raise ValueError(f"Team {team_id} not found")

    result = {
        "team_id": team_id,
        "org_id": org_id,
        "exported_at": now().isoformat(),
        "agents": [],
        "shared_policies": [],
        "shared_code": [],
        "actions": [],
        "test_cases": [],
        "errors": [],
    }

    latest_agent_id_subq = (
        Agent.objects.filter(agent_template=OuterRef("pk"))
        .exclude(version__isnull=True)
        .order_by("-version")
        .values("pk")[:1]
    )
    templates = (
        AgentTemplate.objects.filter(team_id=team_id, org_id=org_id)
        .select_related("live_version")
        .annotate(latest_agent_id=Subquery(latest_agent_id_subq))
    )

    # Collect agents if any exist (but don't early-return - shared resources are independent)
    template_to_agent_id: Dict[str, str] = {}
    agent_ids: List[str] = []
    agents_by_id: Dict[str, Agent] = {}
    voice_configs_by_id: Dict[str, VoiceConfig] = {}
    shared_policy_atts_by_agent: Dict[str, List[AgentSharedPolicyAttachment]] = defaultdict(list)
    shared_code_atts_by_agent: Dict[str, List[AgentSharedCodeAttachment]] = defaultdict(list)
    action_atts_by_agent: Dict[str, List[AgentAction]] = defaultdict(list)

    # Collect all actions for the team — export only latest published versions (not drafts)
    exported_action_ids = set()
    try:
        default_workspace = Workspace.objects.filter(team_id=team_id, is_default=True).first()
        if not default_workspace:
            Backend.warning(f"No default workspace found for team {team_id}, skipping action export")
        else:
            action_templates = LLMActionTemplate.objects.filter(
                team_id=team_id, org_id=org_id
            ).prefetch_related(
                Prefetch('versions', queryset=LLMActionVersion.objects.filter(workspace=default_workspace))
            )
            for template in action_templates:
                # Include ALL version IDs for this template in exported set
                # (agents may reference older versions, but the reference should still export)
                # Use .all() to leverage the prefetch cache; filtering in Python avoids extra queries
                all_versions = list(template.versions.all())
                for ver in all_versions:
                    exported_action_ids.add(ver.id)

                # Get latest committed version from prefetch cache (filter in Python, not DB)
                committed_versions = [v for v in all_versions if v.version is not None]
                if not committed_versions:
                    continue  # Skip draft-only templates — drafts never exported
                latest_version = max(committed_versions, key=lambda v: v.version)
                result["actions"].append({
                    "id": latest_version.id,
                    "git_name": template.git_name,
                    "name": template.name,
                    "description": template.description,
                    "method": latest_version.method or "",
                    "url": latest_version.url or "",
                    "headers": latest_version.headers or [],
                    "input_schema": latest_version.input_schema or {},
                })

            Backend.info(f"Collected {len(result['actions'])} actions for team {team_id}")
    except Exception as e:
        Backend.warning(f"Failed to collect team actions: {str(e)}, traceback: {traceback.format_exc()}")
        result["errors"].append({
            "agent_id": None,
            "template_id": None,
            "template_name": "team_actions",
            "error": str(e),
        })
        # Clear both to maintain consistency - if action collection fails, export no actions
        # rather than a partial set with orphaned definitions that no agents reference
        result["actions"] = []
        exported_action_ids = set()

    if not templates.exists():
        Backend.info(f"No agent templates found for team {team_id}")
    else:
        Backend.info(f"Found {templates.count()} agent templates for team {team_id}")

        for template in templates:
            chosen_agent_id = getattr(template, "latest_agent_id", None)
            if chosen_agent_id:
                chosen_agent_id = str(chosen_agent_id)
                template_to_agent_id[str(template.id)] = chosen_agent_id
                agent_ids.append(chosen_agent_id)

        if not agent_ids:
            Backend.info(f"No agent versions found for team {team_id}")

    # Load agent data only if we have agents
    if agent_ids:
        agents = (
            Agent.objects.filter(id__in=agent_ids)
            .select_related("policies", "post_conversation_code_version__template")
        )
        agents_by_id = {str(a.id): a for a in agents}

        voice_config_ids = [a.voice_config_id for a in agents if a.voice_config_id]
        voice_configs_by_id = (
            VoiceConfig.objects.filter(id__in=voice_config_ids).in_bulk()
            if voice_config_ids
            else {}
        )

        for att in AgentSharedPolicyAttachment.objects.select_related(
            "template", "pinned_version"
        ).filter(agent_id__in=agent_ids):
            shared_policy_atts_by_agent[str(att.agent_id)].append(att)

        for att in AgentSharedCodeAttachment.objects.select_related(
            "template", "version"
        ).filter(agent_id__in=agent_ids):
            shared_code_atts_by_agent[str(att.agent_id)].append(att)

        for aa in AgentAction.objects.select_related("action__template").filter(agent_id__in=agent_ids):
            action_atts_by_agent[str(aa.agent_id)].append(aa)

        for template in templates:
            chosen_agent_id = template_to_agent_id.get(str(template.id))
            agent = agents_by_id.get(chosen_agent_id) if chosen_agent_id else None
            if not agent:
                Backend.warning(f"No agent versions found for template {template.id}")
                continue

            try:
                agent_data = _collect_agent_data(
                    agent=agent,
                    template=template,
                    org_id=org_id,
                    team_id=team_id,
                    voice_configs_by_id=voice_configs_by_id,
                    shared_policy_attachments=shared_policy_atts_by_agent.get(str(agent.id), []),
                    shared_code_attachments=shared_code_atts_by_agent.get(str(agent.id), []),
                    action_attachments=action_atts_by_agent.get(str(agent.id), []),
                    exported_action_ids=exported_action_ids,
                )
                result["agents"].append(agent_data)
                Backend.info(f"Collected data for agent {agent.id} ({template.name})")

            except Exception as e:
                error_msg = f"Failed to collect agent {agent.id}: {str(e)}"
                Backend.warning(f"{error_msg}, traceback: {traceback.format_exc()}")
                result["errors"].append({
                    "agent_id": agent.id,
                    "template_id": template.id,
                    "template_name": template.name,
                    "error": str(e),
                })

    try:
        shared_policies = _collect_shared_policies(team_id, org_id)
        result["shared_policies"] = shared_policies["policies"]
        for error in shared_policies.get("errors", []):
            result["errors"].append({
                "agent_id": None,
                "template_id": error["template_id"],
                "template_name": f"shared_policy:{error['name']}",
                "error": error["error"],
            })
    except Exception as e:
        Backend.warning(f"Failed to collect shared policies: {str(e)}, traceback: {traceback.format_exc()}")
        result["errors"].append({
            "agent_id": None,
            "template_id": None,
            "template_name": "shared_policies",
            "error": str(e),
        })

    try:
        shared_code = _collect_shared_code(team_id, org_id)
        result["shared_code"] = shared_code["code_blocks"]
        for error in shared_code.get("errors", []):
            result["errors"].append({
                "agent_id": None,
                "template_id": error["template_id"],
                "template_name": f"shared_code:{error['name']}",
                "error": error["error"],
            })
    except Exception as e:
        Backend.warning(f"Failed to collect shared code: {str(e)}, traceback: {traceback.format_exc()}")
        result["errors"].append({
            "agent_id": None,
            "template_id": None,
            "template_name": "shared_code",
            "error": str(e),
        })

    try:
        test_cases = _collect_test_cases(team_id)
        result["test_cases"] = test_cases["test_cases"]
        for error in test_cases.get("errors", []):
            result["errors"].append({
                "agent_id": None,
                "template_id": None,
                "template_name": f"test_case:{error['name']}",
                "error": error["error"],
            })
    except Exception as e:
        Backend.warning(f"Failed to collect test cases: {str(e)}, traceback: {traceback.format_exc()}")
        result["errors"].append({
            "agent_id": None,
            "template_id": None,
            "template_name": "test_cases",
            "error": str(e),
        })

    Backend.info(
        f"Export data collection complete: {len(result['agents'])} agents, "
        f"{len(result['shared_policies'])} shared policies, "
        f"{len(result['shared_code'])} shared code, "
        f"{len(result['actions'])} actions, "
        f"{len(result['test_cases'])} test cases, "
        f"{len(result['errors'])} errors"
    )

    return result


def _collect_agent_data(
    agent: Agent,
    template: AgentTemplate,
    org_id: str,
    team_id: str,
    voice_configs_by_id: Optional[Dict[str, VoiceConfig]] = None,
    shared_policy_attachments: Optional[Sequence[AgentSharedPolicyAttachment]] = None,
    shared_code_attachments: Optional[Sequence[AgentSharedCodeAttachment]] = None,
    action_attachments: Optional[Sequence[AgentAction]] = None,
    exported_action_ids: Optional[set] = None,
) -> Dict[str, Any]:
    """Collect all data for a single agent."""
    try:
        policy = agent.policies
        policy_data = {
            "rules": policy.rules or {},
            "brand": policy.brand or {},
            "overrides": policy.overrides or {},
            "supporting_docs": policy.supporting_docs or [],
            "scenarios": policy.scenarios or [],
        }
    except AgentPolicy.DoesNotExist:
        policy_data = {
            "rules": {},
            "brand": {},
            "overrides": {},
            "supporting_docs": [],
            "scenarios": [],
        }

    voice_config_data = None
    if agent.voice_config_id:
        vc = None
        if voice_configs_by_id is not None:
            vc = voice_configs_by_id.get(agent.voice_config_id)
        else:
            vc = VoiceConfig.objects.filter(id=agent.voice_config_id).first()
        if vc:
            voice_config_data = {
                k: v for k, v in model_to_dict(vc).items()
                if k not in VOICE_CONFIG_EXCLUDE_FIELDS
            }

    shared_policies = []
    policy_atts = (
        shared_policy_attachments
        if shared_policy_attachments is not None
        else AgentSharedPolicyAttachment.objects.select_related(
            "template", "pinned_version"
        ).filter(agent=agent)
    )
    for att in policy_atts:
        shared_policies.append({
            "git_name": att.template.git_name,
            # Export version number (int), not version_id (UUID)
            "version": att.pinned_version.version if att.pinned_version else None,
        })

    shared_code = []
    code_atts = (
        shared_code_attachments
        if shared_code_attachments is not None
        else AgentSharedCodeAttachment.objects.select_related(
            "template", "version"
        ).filter(agent=agent)
    )
    for att in code_atts:
        shared_code.append({"name": att.template.name, "git_name": att.template.git_name})

    # Post-conversation shared code ref is a direct FK on Agent, not an attachment.
    # Include it in shared_code so agent.py gets agent.use(name)

    if agent.post_conversation_code_version_id:
        ref = agent.post_conversation_code_version
        shared_code.append({"name": ref.template.name, "git_name": ref.template.git_name})

    # Collect action references for this agent (which actions + is_available_to_llm)
    # Full action definitions are collected at team level, not per-agent
    # Only include actions that are exported (belong to the current team)
    action_refs = []
    action_atts = (
        action_attachments
        if action_attachments is not None
        else AgentAction.objects.select_related("action__template").filter(agent=agent)
    )
    for aa in action_atts:
        # Only include actions that are in the exported actions set
        if exported_action_ids is None or aa.action.id in exported_action_ids:
            # Use template-level name/description (authoritative after renames)
            # rather than the deprecated version-row fields which go stale.
            tpl = aa.action.template
            action_refs.append({
                "name": tpl.name,
                "git_name": tpl.git_name,
                "description": tpl.description,
                "is_available_to_llm": aa.is_available_to_llm,
            })

    code_blocks = list(agent.executable_code_blocks or [])

    agent_data = {
        "agent_id": str(agent.id),
        "agent_template_id": str(template.id),
        "git_name": template.git_name,
        # team_id excluded - comes from request context for security
        "org_id": str(org_id),
        "name": template.name,
        "description": template.description,
        "agent_type": AgentType(template.agent_type).value,
        "version": agent.version,  # Will be None for drafts, int for committed
        "is_draft": agent.is_draft,
        "is_live": agent.id == getattr(template.live_version, 'id', None),
        "llm_model": agent.llm_model,
        "initialization_code": agent.initialization_code or "",
        "preprocessing_code": agent.preprocessing_code or "",
        "postprocessing_code": agent.postprocessing_code or "",
        "post_conversation_code": agent.post_conversation_code or "",
        "code_blocks": code_blocks,
        "policies": policy_data,
        "variable_store_schema": agent.variable_store_schema,
        "boosted_words": list(agent.boosted_words) if agent.boosted_words else [],
        "commit_message": agent.commit_message or "",
        "voice_config": voice_config_data,
        "shared_policies": shared_policies,
        "shared_code": shared_code,
        "actions": action_refs,
    }

    for field in AGENT_EXTENDED_CONFIG_FIELDS:
        agent_data[field] = getattr(agent, field)

    # Ensure voice agents have to_number/from_number in initialization_schema
    if AgentType(template.agent_type) in (AgentType.VOICE, AgentType.MULTI_MODAL):
        init_schema = agent_data.get("initialization_schema") or {"type": "object", "properties": {}}
        props = init_schema.get("properties") or {}
        init_schema["properties"] = props
        for name, definition in DEFAULT_VOICE_SCHEMA.get("properties", {}).items():
            props.setdefault(name, definition)
        agent_data["initialization_schema"] = init_schema

    return agent_data


def _collect_versioned_templates(
    templates,
    resource_type: str,
    build_item: Callable[[Any, Optional[Any]], Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Generic helper to collect versioned templates (shared policies or shared code).

    Args:
        templates: QuerySet of templates with prefetched_versions attribute
        resource_type: Type name for logging (e.g., "shared policy", "shared code")
        build_item: Callback to build output dict. Takes (template, version) where
                    version may be None if no published version exists.

    Returns:
        Dict with "items" list and "errors" list
    """
    items = []
    errors = []

    for template in templates:
        prefetched = getattr(template, "prefetched_versions", None) or []
        version = prefetched[0] if prefetched else None

        if not version:
            Backend.info(f"Skipping {resource_type} {template.name} — no committed version to export")
            continue

        try:
            items.append(build_item(template, version))
        except Exception as e:
            errors.append({
                "template_id": str(template.id),
                "name": template.name,
                "error": str(e),
            })

    return {"items": items, "errors": errors}


def _collect_shared_policies(team_id: str, org_id: str) -> Dict[str, Any]:
    """Collect all shared policies for a team."""
    Backend.info(f"Collecting shared policies for team {team_id}")

    # Get the default workspace for the team - exports are always from the default workspace
    default_workspace = Workspace.objects.filter(team_id=team_id, is_default=True).first()

    if not default_workspace:
        Backend.error(f"No default workspace found for team {team_id}, cannot export shared policies")
        return {
            "policies": [],
            "errors": [{"id": None, "name": None, "error": f"No default workspace found for team {team_id}"}]
        }

    # Build version queryset filtered by workspace
    version_qs = SharedPolicyVersion.objects.committed().filter(workspace=default_workspace).order_by("-version")

    templates = SharedPolicyTemplate.objects.filter(team_id=team_id, org_id=org_id).prefetch_related(
        Prefetch(
            "versions",
            queryset=version_qs,
            to_attr="prefetched_versions",
        )
    )

    def build_item(template, version):
        return {
            "template_id": str(template.id),
            "git_name": template.git_name,
            "version_id": str(version.id) if version else None,
            "version": int(version.version) if version else None,
            "policy_type": template.policy_type,
            "name": template.name,
            "description": template.description,
            "created_at": version.created_at.isoformat() if version else None,
            "blocks_snapshot": version.blocks_snapshot if version else {},
            "runtime_condition_expr": (version.runtime_condition_expr if version else "") or "",
        }

    result = _collect_versioned_templates(
        templates=templates,
        resource_type="shared policy",
        build_item=build_item,
    )
    return {"policies": result["items"], "errors": result["errors"]}


def _collect_shared_code(team_id: str, org_id: str) -> Dict[str, Any]:
    """Collect all shared code blocks for a team."""
    Backend.info(f"Collecting shared code for team {team_id}")

    # Get default workspace for committed-only export
    default_workspace = Workspace.objects.filter(team_id=team_id, is_default=True).first()
    if not default_workspace:
        Backend.error(f"No default workspace found for team {team_id}")
        return {"code_blocks": [], "errors": [{"template_id": None, "name": "shared_code", "error": f"No default workspace found for team {team_id}"}]}

    templates = SharedCodeTemplate.objects.filter(
        team_id=team_id,
        org_id=org_id,
        is_active=True,
    ).prefetch_related(
        Prefetch(
            "versions",
            queryset=SharedCodeVersion.objects.committed().filter(workspace=default_workspace).order_by("-version"),
            to_attr="prefetched_versions",
        )
    )

    def build_item(template, version):
        return {
            "template_id": str(template.id),
            "git_name": template.git_name,
            "version_id": str(version.id) if version else None,
            "version": int(version.version) if version else None,
            "kind": template.kind,
            "name": template.name,
            "description": template.description,
            "code": (version.code or "") if version else "",
            "input_schema": (version.input_schema or {}) if version else {},
            "commit_message": version.commit_message if version else None,
            "created_at": version.created_at.isoformat() if version else None,
        }

    result = _collect_versioned_templates(
        templates=templates,
        resource_type="shared code",
        build_item=build_item,
    )
    return {"code_blocks": result["items"], "errors": result["errors"]}


def _collect_test_cases(team_id: str) -> Dict[str, Any]:
    """Collect all test cases for a team for git export.

    Test cases are exported with their core configuration:
    - name, description, user_scenario_guide, etc.
    - when_to_fail, max_steps, simulations_per_run
    - tags, metadata, sample_conversation

    Note: Assignments are managed in UI only, not synced via git.

    With versioning, we export the latest committed version of each template.
    """
    Backend.info(f"Collecting test cases for team {team_id}")

    templates = TestCaseTemplate.objects.filter(team_id=team_id)

    result = {"test_cases": [], "errors": []}

    # If no templates exist, return early (no workspace needed)
    if not templates.exists():
        Backend.info(f"No test case templates found for team {team_id}")
        return result

    # Get default workspace for the team (required for test case export)
    workspace = Workspace.objects.filter(team_id=team_id, is_default=True).first()
    if not workspace:
        Backend.error(f"No default workspace found for team {team_id}, cannot export test cases")
        return {
            "test_cases": [],
            "errors": [{"id": None, "name": None, "error": f"No default workspace found for team {team_id}"}]
        }

    for template in templates:
        try:
            # Get the latest committed version for this template (git = source of truth)
            test_case = TestCase.objects.latest_version(template, workspace)

            if not test_case:
                Backend.warning(f"No committed version found for template {template.id}")
                continue

            # Skip ephemeral regression test cases — they shouldn't be in git
            if (test_case.metadata or {}).get("regression_ephemeral"):
                Backend.info(f"Skipping ephemeral regression test case '{template.name}'")
                continue

            test_case_data = {
                "id": str(template.id),  # Use template ID as stable identifier
                "git_name": template.git_name,
                "name": template.name,
                "description": test_case.description or "",
                "user_scenario_guide": test_case.user_scenario_guide or "",
                "when_to_fail": list(test_case.when_to_fail or []),
                "max_steps": test_case.max_steps or 20,  # Default if somehow None
                "simulations_per_run": test_case.simulations_per_run or 3,  # Default if somehow None
                "tags": list(test_case.tags or []),
                "metadata": test_case.metadata or {},
                "sample_conversation": test_case.sample_conversation or []
            }

            result["test_cases"].append(test_case_data)
            Backend.info(f"Collected test case '{template.name}'")

        except Exception as e:
            result["errors"].append({
                "id": str(template.id),
                "name": template.name,
                "error": str(e),
            })
            Backend.warning(f"Failed to collect test case {template.id}: {str(e)}")

    Backend.info(f"Collected {len(result['test_cases'])} test cases for team {team_id}")
    return result
