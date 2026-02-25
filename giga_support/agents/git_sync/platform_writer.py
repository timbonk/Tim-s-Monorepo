"""
Import service for git sync - creates Django models from structured JSON data.

This module receives JSON data from the jobs importer and creates/updates
database records. No filesystem operations are performed here.
"""

import hashlib
import inspect
import json
import traceback
import uuid
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID
from shared.utils.git_utils import to_git_name


from django.db import transaction
from django.utils import timezone

from pydantic import ValidationError as PydanticValidationError

from shared.utils.git_utils import GIT_NAME_PATTERN
from shared.schemas import ModelConfig
from actions.models import LLMActionVersion, LLMActionTemplate
from constants import ACTION_ID_PREFIX
from agents.models import (
    Agent,
    AgentAction,
    AgentPolicy,
    AgentSharedCodeAttachment,
    AgentSharedPolicyAttachment,
    AgentTemplate,
    SharedCodeKind,
    SharedCodeTemplate,
    SharedCodeVersion,
    PublishStatus,
    SharedPolicyTemplate,
    SharedPolicyVersion,
    TestCase,
    TestCaseTemplate,
    VoiceConfig,
)
from core.models.mixins import VersionedEntityMixin
from workspace.models import Workspace
from agents.git_sync.constants import (
    AGENT_EXTENDED_CONFIG_FIELDS,
    GitSyncUser,
    IDPrefixes,
    ImportStatus,
    ResourceType,
    WarningType,
    configs_equal,
)
from agents.git_sync.exceptions import GitImportError, ValidationError
from agents.git_sync.importers import SharedCodeImporter
from agents.serializers import LLMActionSerializer
from agents.types.base_types import AgentType, PolicyUpdateRequest
from auth.utils import auth
from clients.jobs import jobs_client
from logger import Backend


def _import_items(
    items: List[Dict[str, Any]],
    import_func,
    item_type: str,
    id_field: str,
    created_key: str,
    not_created_key: str,
    summary: Dict[str, Any],
    org_id: str,
    team_id: Optional[str] = None,
    tracking_list_key: Optional[str] = None,
    track_new_ids: Optional[Dict[str, Any]] = None,
    details_key: Optional[str] = None,
) -> None:
    """
    Generic helper to import a list of items with error handling.

    Args:
        items: List of item data dicts to import
        import_func: Function to call for each item. Should accept (item_data, org_id)
                     or (item_data, org_id, team_id) and return (result, was_created)
        item_type: Type name for error reporting (e.g., "action", "shared_policy")
        id_field: Field name to extract item ID from data for error reporting
        created_key: Summary dict key to increment when item is created/updated
        not_created_key: Summary dict key to increment when item is unchanged
        summary: Summary dict to update with counts and errors
        org_id: Organization ID
        team_id: Team ID (optional, passed to import_func if provided)
        tracking_list_key: Optional summary dict key to append created item IDs to
        track_new_ids: Optional dict to track newly generated template IDs
        details_key: Optional key in summary["details"] to append item details to
    """
    # Check function signature once before the loop (optimization)
    sig = inspect.signature(import_func)
    accepts_track_new_ids = 'track_new_ids' in sig.parameters

    for item_data in items:
        try:
            if team_id is not None:
                if accepts_track_new_ids:
                    result, was_created = import_func(item_data, org_id, team_id, track_new_ids=track_new_ids)
                else:
                    result, was_created = import_func(item_data, org_id, team_id)
            else:
                result, was_created = import_func(item_data, org_id)

            # ImportStatus.UNCHANGED means no changes, everything else means modified
            if was_created != ImportStatus.UNCHANGED:
                summary[created_key] += 1
                if tracking_list_key:
                    summary[tracking_list_key].append(str(result.id))
            else:
                summary[not_created_key] += 1

            # Collect warnings from agent import if any
            if hasattr(result, '_import_warnings'):
                summary["warnings"].extend(result._import_warnings)
                delattr(result, '_import_warnings')  # Clean up temporary attribute

            # Track detailed info for UI display
            if details_key and "details" in summary:
                detail = _build_item_detail(item_type, item_data, result, was_created)
                if detail:
                    summary["details"][details_key].append(detail)

        except Exception as e:
            item_id = item_data.get(id_field)
            item_name = item_data.get("name", item_id)
            Backend.warning(
                f"Failed to import {item_type} {item_id}: {str(e)}, "
                f"traceback: {traceback.format_exc()}"
            )
            summary["errors"].append({
                "type": item_type,
                "id": item_id,
                "name": item_name,
                "error": str(e),
            })


def _build_item_detail(
    item_type: str,
    item_data: Dict[str, Any],
    result: Any,
    status: ImportStatus,
) -> Optional[Dict[str, Any]]:
    """
    Build a detail dict for UI display based on item type.

    Returns dict with name, IDs, and status for each item type.
    """
    if item_type == ResourceType.AGENT:
        # result is an Agent instance
        template = getattr(result, 'agent_template', None)
        return {
            "name": item_data.get("name", ""),
            "template_id": str(template.id) if template else item_data.get("agent_template_id", ""),
            "agent_id": str(result.id),
            "version": result.version if hasattr(result, 'version') else None,
            "status": status.value,
            "is_new_template": status == ImportStatus.NEW_TEMPLATE,
        }
    elif item_type == ResourceType.SHARED_POLICY:
        # result is a SharedPolicyVersion instance
        template = getattr(result, 'template', None)
        return {
            "name": item_data.get("name", ""),
            "template_id": str(template.id) if template else item_data.get("template_id", ""),
            "version_id": str(result.id),
            "version": result.version if hasattr(result, 'version') else None,
            "policy_type": item_data.get("policy_type", ""),
            "status": status.value,
        }
    elif item_type == ResourceType.SHARED_CODE:
        # result is a SharedCodeVersion instance
        template = getattr(result, 'template', None)
        return {
            "name": item_data.get("name", ""),
            "template_id": str(template.id) if template else item_data.get("template_id", ""),
            "version_id": str(result.id),
            "version": float(result.version) if hasattr(result, 'version') else None,
            "kind": item_data.get("kind", ""),
            "status": status.value,
        }
    elif item_type == ResourceType.ACTION:
        # result is an LLMActionVersion instance
        return {
            "name": item_data.get("name", ""),
            "id": str(result.id),
            "method": item_data.get("method", ""),
            "status": status.value,
        }
    elif item_type == ResourceType.TEST_CASE:
        # result is a TestCase instance
        # Assignments are on TestCaseTemplate, not TestCase
        return {
            "name": item_data.get("name", ""),
            "id": str(result.id),
            "template_id": str(result.test_case_template_id),
            "assignments_count": result.test_case_template.assignments.count(),
            "status": status.value,
        }

    return None


def _resolve_agent_template_id(
    agent_data: Dict[str, Any],
    org_id: str,
    team_id: str,
    track_new_ids: Optional[Dict[str, Any]],
) -> str:
    """
    Resolve agent_template_id using one of three strategies:
    1. Lookup existing template by git_name
    2. Generate new prefixed UUID

    Args:
        agent_data: Agent configuration dict
        org_id: Organization ID
        team_id: Team ID
        track_new_ids: Optional dict to track newly generated IDs

    Returns:
        Resolved template_id string
    """
    name = agent_data["name"]
    git_name = (agent_data.get("git_name") or "").strip()
    if not git_name:
        raise ValidationError("git_name is required for agent import")
    if not GIT_NAME_PATTERN.fullmatch(git_name):
        raise ValidationError("git_name must be lowercase kebab-case (letters, numbers, hyphens)")

    existing = AgentTemplate.objects.filter(
        git_name=git_name, org_id=org_id, team_id=team_id
    ).first()
    if existing:
        template_id = str(existing.id)
        Backend.info(f"Found existing agent template by git_name: {git_name} -> {template_id}")
        return template_id

    template_id = f"{IDPrefixes.AGENT_TEMPLATE}{uuid.uuid4()}"
    Backend.info(f"Generated new agent_template_id for agent: {name} ({git_name}) -> {template_id}")

    if track_new_ids is not None and "agents" in track_new_ids:
        track_new_ids["agents"].append({
            "name": name,
            "git_name": git_name,
            "template_id": template_id,
        })

    return template_id


def _validate_and_extract_agent_params(agent_data: Dict[str, Any]) -> Tuple[str, AgentType, Dict[str, Any]]:
    """
    Validate and extract required agent parameters.

    Args:
        agent_data: Agent configuration dict

    Returns:
        Tuple of (name, agent_type, llm_model_config)
        llm_model_config is a dict in ModelConfig format: {"model": "...", "reasoning_effort": "..." | None}

    Raises:
        ValidationError: If required fields are missing or invalid
    """
    name = agent_data.get("name")
    if not name:
        raise ValidationError("Agent name is required")

    agent_type_str = agent_data.get("agent_type")
    if not agent_type_str:
        raise ValidationError("Agent type is required")
    try:
        agent_type = AgentType(agent_type_str)
    except ValueError as e:
        raise ValidationError(f"Invalid agent_type '{agent_type_str}': must be one of {[t.value for t in AgentType]}") from e

    # Extract llm_model_config from nested 'llm' dict or top-level 'llm_model'
    # Always expects ModelConfig format: {"model": "...", "reasoning_effort": "..." | null}
    llm_config = agent_data.get("llm", {})
    
    # Check if llm is a dict with fields of ModelConfig
    if isinstance(llm_config, dict) and "model" in llm_config:
        try:
            llm_model_config = ModelConfig(**llm_config).model_dump()
        except PydanticValidationError as e:
            raise ValidationError(f"Invalid llm format: {e}. Expected ModelConfig format: {{'model': '...', 'reasoning_effort': '...'}}") from e
    else:
        # Check top-level llm_model field (should be ModelConfig format)
        llm_model_config = agent_data.get("llm_model")
        if llm_model_config is None:
            raise ValidationError("LLM model is required (llm.model or llm_model field in ModelConfig format)")
        if not isinstance(llm_model_config, dict):
            raise ValidationError("llm_model must be in ModelConfig format: {'model': '...', 'reasoning_effort': '...'}")
        # Validate llm_model with ModelConfig to ensure it's properly formatted
        try:
            llm_model_config = ModelConfig(**llm_model_config).model_dump()
        except PydanticValidationError as e:
            raise ValidationError(f"Invalid llm_model format: {e}. Expected ModelConfig format: {{'model': '...', 'reasoning_effort': '...'}}") from e

    return name, agent_type, llm_model_config


def _get_or_create_agent_template(
    template_id: str,
    name: str,
    git_name: str,
    agent_data: Dict[str, Any],
    agent_type: AgentType,
    org_id: str,
    team_id: str,
) -> Tuple[AgentTemplate, bool]:
    """
    Get or create AgentTemplate.

    Returns:
        Tuple of (template, was_created)

    Raises:
        ValidationError: If template exists but belongs to different org (security)
    """
    template, created = AgentTemplate.objects.get_or_create(
        id=template_id,
        defaults={
            "name": name,
            "git_name": git_name,
            "description": agent_data.get("description") or "",
            "org_id": org_id,
            "team_id": team_id,
            "agent_type": agent_type.value,
            "user_id": GitSyncUser.ID,
        }
    )

    if not created:
        # SECURITY: Verify template belongs to same org AND team
        if str(template.org_id) != str(org_id):
            raise ValidationError(
                f"Template {template_id} belongs to org {template.org_id}, "
                f"cannot import into org {org_id}. Template IDs must be globally unique."
            )

        if str(template.team_id) != str(team_id):
            raise ValidationError(
                f"Template {template_id} belongs to team {template.team_id}, "
                f"cannot import into team {team_id}. Template IDs must be unique per team."
            )

        # Update mutable fields
        template.name = name
        if not template.git_name:
            template.git_name = git_name
        template.description = agent_data.get("description") or ""
        template.save()

    return template, created


def _build_agent_kwargs(
    template: AgentTemplate,
    agent_data: Dict[str, Any],
    llm_model_config: Dict[str, Any],
    new_version: int | None,
    workspace,
) -> Dict[str, Any]:
    """Build kwargs dict for Agent.objects.create()."""
    agent_kwargs = {
        "agent_template": template,
        "workspace": workspace,
        "version": new_version,
        "llm_model": llm_model_config,
        "initialization_code": agent_data.get("initialization_code", ""),
        "preprocessing_code": agent_data.get("preprocessing_code", ""),
        "postprocessing_code": agent_data.get("postprocessing_code", ""),
        "post_conversation_code": agent_data.get("post_conversation_code", ""),
        "executable_code_blocks": agent_data.get("code_blocks", []),
        "boosted_words": agent_data.get("boosted_words") or [],
        "commit_message": agent_data.get("commit_message") or "",
    }

    variable_store = agent_data.get("variable_store_schema")
    if variable_store is not None:
        agent_kwargs["variable_store_schema"] = variable_store

    for field in AGENT_EXTENDED_CONFIG_FIELDS:
        value = agent_data.get(field)
        if value is not None:
            agent_kwargs[field] = value

    return agent_kwargs


def _setup_new_template(
    template: AgentTemplate,
    agent: Agent,
    agent_kwargs: Dict[str, Any],
    agent_data: Dict[str, Any],
) -> None:
    """
    Setup a newly created template: set live_version, create draft, copy data.

    Args:
        template: Newly created AgentTemplate
        agent: The first agent version
        agent_kwargs: Kwargs used to create the agent
        agent_data: Original agent configuration dict
    """
    # Set live_version to this first version
    template.live_version = agent
    template.save()
    Backend.info(f"Set live_version for new template: {template.id} -> {agent.id}")

    # Create a draft version (NULL) for new templates so they're editable
    Backend.info(f"Creating draft version for new template {template.id}")
    draft_kwargs = agent_kwargs.copy()
    draft_kwargs["version"] = None
    draft_kwargs["commit_message"] = ""  # Drafts don't have commit messages
    draft_agent = Agent.objects.create(**draft_kwargs)
    Backend.info(f"Created draft agent: {draft_agent.id}")

    # Copy policies to draft
    if agent.policies:
        draft_policy = draft_agent.policies
        draft_policy.rules = agent.policies.rules
        draft_policy.brand = agent.policies.brand
        draft_policy.overrides = agent.policies.overrides
        draft_policy.supporting_docs = agent.policies.supporting_docs
        draft_policy.scenarios = agent.policies.scenarios
        draft_policy.save()

    # Copy voice config to draft (draft auto-creates voice_config, so just update it)
    if hasattr(agent, 'voice_config') and agent.voice_config:
        draft_voice_config = draft_agent.voice_config
        if draft_voice_config:
            for field in agent.voice_config._meta.fields:
                if field.name not in ('id', 'agent'):
                    setattr(draft_voice_config, field.name, getattr(agent.voice_config, field.name))
            draft_voice_config.save()

    # Copy attachments to draft
    _update_agent_attachments(draft_agent, agent_data)


def _update_agent_policies(agent: Agent, agent_data: Dict[str, Any]) -> None:
    """Update agent policies from agent_data."""
    policies = agent_data.get("policies", {})
    if policies:
        policy = agent.policies
        # Use `or {}` pattern to handle both missing keys AND None values
        policy.rules = policies.get("rules") or {}
        policy.brand = policies.get("brand") or {}
        policy.overrides = policies.get("overrides") or {}
        policy.supporting_docs = policies.get("supporting_docs") or []
        policy.scenarios = policies.get("scenarios") or []
        policy.save()


def _update_voice_config(agent: Agent, agent_data: Dict[str, Any]) -> None:
    """Update or create voice config from agent_data."""
    voice_config_data = agent_data.get("voice_config")
    if voice_config_data:
        config_fields = {
            k: v for k, v in voice_config_data.items()
            if k not in ('id', 'agent', 'agent_id')
        }
        voice_config, _ = VoiceConfig.objects.get_or_create(agent=agent)
        for key, value in config_fields.items():
            setattr(voice_config, key, value)
        voice_config.save()

        # Set reverse relationship (Agent.voice_config -> VoiceConfig)
        # Without this, agent.voice_config_id remains NULL and exports lose the config
        if agent.voice_config_id != voice_config.id:
            agent.voice_config = voice_config
            agent.save(update_fields=['voice_config'])


def import_team_data(
    import_data: Dict[str, Any],
    org_id: str,
    team_id: str,
) -> Dict[str, Any]:
    """
    Import team data from structured JSON.

    Args:
        import_data: Dict with agents, shared_policies, shared_code, actions
        org_id: Organization ID
        team_id: Team ID

    Returns:
        Summary dict with counts and any errors
    """
    Backend.info(f"Importing team data for org={org_id}, team={team_id}")

    summary = {
        "agents_created": 0,
        "agents_skipped": 0,
        "created_agent_ids": [],
        "shared_policies_created": 0,
        "shared_policies_skipped": 0,
        "created_policy_version_ids": [],
        "shared_code_created": 0,
        "shared_code_skipped": 0,
        "actions_created": 0,
        "actions_unchanged": 0,
        "test_cases_created": 0,
        "test_cases_skipped": 0,
        "attachments_updated": False,
        "errors": [],
        "warnings": [],  # Non-critical failures (missing attachments, etc.)
        "newly_generated_ids": {
            "agents": [],  # [{"name": "...", "template_id": "..."}]
            "shared_policies": [],  # [{"name": "...", "template_id": "..."}]
            "shared_code": [],  # [{"name": "...", "template_id": "..."}]
            "actions": [],  # [{"name": "...", "id": "..."}]
            "test_cases": [],  # [{"name": "...", "id": "..."}]
        },
        # Detailed info for UI display
        "details": {
            "agents": [],  # [{"name": "...", "template_id": "...", "agent_id": "...", "status": "created"|"unchanged"}]
            "shared_policies": [],  # [{"name": "...", "template_id": "...", "version_id": "...", "status": "..."}]
            "shared_code": [],  # [{"name": "...", "template_id": "...", "version_id": "...", "status": "..."}]
            "actions": [],  # [{"name": "...", "id": "...", "status": "created"|"updated"}]
            "test_cases": [],  # [{"name": "...", "id": "...", "status": "created"|"updated"|"unchanged"}]
        },
    }

    _import_items(
        items=import_data.get("actions", []),
        import_func=import_action_data,
        item_type=ResourceType.ACTION,
        id_field="id",
        created_key="actions_created",
        not_created_key="actions_unchanged",
        summary=summary,
        org_id=org_id,
        team_id=team_id,
        details_key="actions",
        track_new_ids=summary["newly_generated_ids"],
    )

    _import_items(
        items=import_data.get("shared_policies", []),
        import_func=import_shared_policy_data,
        item_type=ResourceType.SHARED_POLICY,
        id_field="template_id",
        created_key="shared_policies_created",
        not_created_key="shared_policies_skipped",
        summary=summary,
        org_id=org_id,
        team_id=team_id,
        tracking_list_key="created_policy_version_ids",
        track_new_ids=summary["newly_generated_ids"],
        details_key="shared_policies",
    )

    _import_items(
        items=import_data.get("shared_code", []),
        import_func=import_shared_code_data,
        item_type=ResourceType.SHARED_CODE,
        # TODO: Switch to id_field="git_name" once git_name is guaranteed in all import data.
        id_field="name",
        created_key="shared_code_created",
        not_created_key="shared_code_skipped",
        summary=summary,
        org_id=org_id,
        team_id=team_id,
        track_new_ids=summary["newly_generated_ids"],
        details_key="shared_code",
    )

    _import_items(
        items=import_data.get("agents", []),
        import_func=import_agent_data,
        item_type=ResourceType.AGENT,
        id_field="agent_template_id",
        created_key="agents_created",
        not_created_key="agents_skipped",
        summary=summary,
        org_id=org_id,
        team_id=team_id,
        tracking_list_key="created_agent_ids",
        track_new_ids=summary["newly_generated_ids"],
        details_key="agents",
    )

    _import_items(
        items=import_data.get("test_cases", []),
        import_func=import_test_case_data,
        item_type=ResourceType.TEST_CASE,
        id_field="id",
        created_key="test_cases_created",
        not_created_key="test_cases_skipped",
        summary=summary,
        org_id=org_id,
        team_id=team_id,
        track_new_ids=summary["newly_generated_ids"],
        details_key="test_cases",
    )

    # Track if attachments were updated (agent attachments synced with git)
    # Attachments are re-synced for all processed agents (both created and unchanged),
    # so we flag as "updated" whenever any agents were processed
    if summary["agents_created"] > 0 or summary["agents_skipped"] > 0:
        summary["attachments_updated"] = True

    Backend.info(
        f"Import complete: "
        f"agents({summary['agents_created']} created, {summary['agents_skipped']} unchanged), "
        f"policies({summary['shared_policies_created']} created, {summary['shared_policies_skipped']} unchanged), "
        f"code({summary['shared_code_created']} created, {summary['shared_code_skipped']} unchanged), "
        f"actions({summary['actions_created']} created, {summary['actions_unchanged']} unchanged), "
        f"test_cases({summary['test_cases_created']} created, {summary['test_cases_skipped']} unchanged)"
    )

    # Trigger recomputation for newly created items
    # Note: Hash-based change detection above ensures we only recompute when actually changed
    recomputation_results = {"agents_queued": 0, "policies_queued": 0, "job_ids": []}

    # Trigger shared policy recomputation
    for version_id in summary["created_policy_version_ids"]:
        try:
            version = SharedPolicyVersion.objects.select_related('template').get(id=version_id)
            result = jobs_client.publish_shared_policy(
                template_id=str(version.template_id),
                version_id=str(version.id),
                org_id=org_id,
                policy_type=version.template.policy_type,
                blocks_snapshot=version.blocks_snapshot,
                runtime_condition_expr=version.runtime_condition_expr or "",
            )
            recomputation_results["policies_queued"] += 1
            if result.get("job_id"):
                recomputation_results["job_ids"].append(result["job_id"])
        except Exception as e:
            Backend.warning(f"Failed to queue policy recomputation for {version_id}: {str(e)}, traceback: {traceback.format_exc()}")

    # Trigger agent prompt regeneration
    for agent_id in summary["created_agent_ids"]:
        try:
            agent = Agent.objects.select_related('agent_template', 'policies').get(id=agent_id)

            # Get org name
            org_name = "Organization"
            try:
                org_info = auth.fetch_org(org_id)
                org_name = org_info.get("name", org_name)
            except Exception:
                pass

            # Build policy update request using to_pydantic() for proper type conversion
            policy = agent.policies.to_pydantic()
            actions = LLMActionVersion.objects.filter(id__in=AgentAction.objects.filter(agent=agent).values_list('action_id', flat=True))
            actions_list = [LLMActionSerializer(a).data for a in actions]

            executable_code_blocks = [
                {
                    "name": b.get("name") or "",
                    "code": b.get("code") or "",
                    "description": b.get("description") or "",
                    "input_schema": b.get("input_schema") or {},
                    "is_active": b.get("is_active", True),
                }
                for b in (agent.executable_code_blocks or []) if isinstance(b, dict)
            ]

            # MULTI_MODAL agents use VOICE for policy generation (same as AgentService.update_agent)
            effective_agent_type = agent.agent_template.agent_type
            if effective_agent_type == AgentType.MULTI_MODAL:
                effective_agent_type = AgentType.VOICE

            request = PolicyUpdateRequest(
                old_policy=policy,
                new_policy=policy,
                current_system_prompt=agent.system_prompt or "",
                agent_id=str(agent.id),
                org_id=org_id,
                org_name=org_name,
                agent_type=effective_agent_type,
                variable_store_schema=agent.variable_store_schema or {},
                actions=actions_list,
                executable_code_blocks=executable_code_blocks,
                transfer_reasons=agent.human_transfer_config.get("transfer_reasons") if agent.human_transfer_config else None,
                sectional_config_enabled=True,
            )

            result = jobs_client.update_policy(request)
            recomputation_results["agents_queued"] += 1
            if result.get("job_id"):
                recomputation_results["job_ids"].append(result["job_id"])
        except Exception as e:
            Backend.warning(f"Failed to queue agent recomputation for {agent_id}: {str(e)}, traceback: {traceback.format_exc()}")

    summary["recomputation"] = recomputation_results
    return summary


def _resolve_shared_policy(
    ref: Any,
    org_id: str,
    team_id: str,
) -> Optional[Tuple[str, Optional[str]]]:
    """
    Resolve a shared policy reference to (template_id, version).

    Supports multiple formats:
    - Dict with git_name: {"git_name": "policy-slug", "version": 2}
    - Simple string: "policy-slug"

    Returns:
        (template_id, version) tuple where version is a number (or None for latest)
    """
    if isinstance(ref, dict):
        git_name = ref.get("git_name")
        version = ref.get("version")
    else:
        git_name = str(ref)
        version = None

    # Handle "latest" as None
    if version and str(version).lower() == "latest":
        version = None

    if git_name:
        git_name = git_name.strip()
        if not GIT_NAME_PATTERN.fullmatch(git_name):
            Backend.warning(f"Invalid shared policy git_name '{git_name}', skipping attachment")
            return None

        template = SharedPolicyTemplate.objects.filter(
            git_name=git_name, org_id=org_id, team_id=team_id
        ).first()

        if template:
            return str(template.id), str(version) if version else None

    return None


def _resolve_shared_code(
    ref: Any,
    org_id: str,
    team_id: str,
) -> Optional[SharedCodeTemplate]:
    """
    Resolve a shared code reference to a template.

    Supports:
    - Dict with git_name: {"git_name": "code-slug"}
    - Dict with name (backward compat): {"name": "Code Name"}
    - Simple string: treated as git_name

    Returns:
        SharedCodeTemplate or None if not found
    """
    if isinstance(ref, dict):
        git_name = ref.get("git_name")
        name = ref.get("name")
    else:
        git_name = to_git_name(str(ref))
        name = str(ref)

    # Resolve by git_name first (stable identifier)
    if git_name:
        template = SharedCodeTemplate.objects.resolve_by_git_name(
            git_name=git_name, team_id=team_id
        )
        if template:
            return template

    # Fall back to name lookup for backward compatibility with old exports
    if name:
        return SharedCodeTemplate.objects.filter(
            name=name, org_id=org_id, team_id=team_id
        ).first()

    return None


def _resolve_action_by_name(
    action_name: str, org_id: str, team_id: str, workspace=None, git_name: Optional[str] = None
) -> Optional[LLMActionVersion]:
    """Resolve an action within a team. Returns the latest published version, or None."""
    if not action_name and not git_name:
        return None
    template = _resolve_action_template(action_name, org_id, team_id, git_name=git_name)
    if not template:
        return None
    # Return latest committed version in workspace
    if workspace:
        return LLMActionVersion.objects.latest_version(template, workspace)
    return template.versions.filter(version__isnull=False).order_by('-version').first()


def _resolve_action_template(
    action_name: str, org_id: str, team_id: str, git_name: Optional[str] = None
) -> Optional[LLMActionTemplate]:
    """Resolve an action template by git_name first, falling back to name.

    Args:
        action_name: Display name of the action.
        org_id: Organization ID.
        team_id: Team ID.
        git_name: Explicit git_name if available. If None, derived from action_name.
    """
    from shared.utils.git_utils import to_git_name
    resolved_git_name = git_name or to_git_name(action_name or "")
    if resolved_git_name:
        template = LLMActionTemplate.objects.filter(
            git_name=resolved_git_name, org_id=org_id, team_id=team_id
        ).first()
        if template:
            return template
    # Fall back to name
    if action_name:
        return LLMActionTemplate.objects.filter(name=action_name, org_id=org_id, team_id=team_id).first()
    return None


def _add_attachment_warning(
    warnings: Optional[List[Dict[str, Any]]],
    resource_type: str,
    resource_id: str,
    agent_id: str,
    message: str,
) -> None:
    """Add a warning for a failed attachment if warnings list is provided."""
    if warnings is not None:
        warnings.append({
            "type": WarningType.ATTACHMENT_FAILED.value,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "parent_type": ResourceType.AGENT.value,
            "parent_id": agent_id,
            "message": message,
        })


def _update_agent_attachments(
    agent: Agent,
    agent_data: Dict[str, Any],
    warnings: Optional[List[Dict[str, Any]]] = None,
) -> None:
    """Update agent attachments (shared code, shared policies, actions)."""
    org_id = str(agent.agent_template.org_id)
    team_id = str(agent.agent_template.team_id)
    agent_id = str(agent.id)
    workspace = agent.workspace

    # Resolve default workspace for version lookups (workspace-scoped versioning)
    default_workspace = Workspace.objects.filter(team_id=team_id, is_default=True).first()
    if not default_workspace:
        Backend.error(f"No default workspace found for team {team_id}, skipping attachments")
        return

    AgentSharedPolicyAttachment.objects.filter(agent=agent).delete()
    AgentSharedCodeAttachment.objects.filter(agent=agent).delete()
    AgentAction.objects.filter(agent=agent).delete()
    # Clear post_conversation FK — will be re-set if a post_conversation ref is in the import
    if agent.post_conversation_code_version_id:
        agent.post_conversation_code_version = None
        agent.save(update_fields=['post_conversation_code_version'])

    # Process shared_policies
    for sp_ref in agent_data.get("shared_policies") or []:
        result = _resolve_shared_policy(sp_ref, org_id, team_id)
        if not result:
            git_name = sp_ref.get("git_name") if isinstance(sp_ref, dict) else str(sp_ref)
            Backend.warning(f"Shared policy '{git_name}' not found, skipping")
            _add_attachment_warning(warnings, ResourceType.SHARED_POLICY.value, git_name or "unknown", agent_id, f"Shared policy '{git_name}' not found")
            continue

        template_id, version = result
        template_obj = SharedPolicyTemplate.objects.filter(id=template_id, team_id=team_id).first()
        if not template_obj:
            Backend.info(f"Non-critical error: Shared policy {template_id} not found")
            _add_attachment_warning(warnings, ResourceType.SHARED_POLICY.value, str(template_id), agent_id, f"Shared policy {template_id} not found")
            continue

        # Resolve version (use specified version or latest committed in default workspace)
        version_obj = None
        if version:
            version_obj = SharedPolicyVersion.objects.filter(
                template=template_obj, version=int(version), workspace=default_workspace
            ).first()
            if not version_obj:
                Backend.warning(f"Shared policy version {version} not found, using latest")
        if not version_obj:
            version_obj = SharedPolicyVersion.objects.committed().filter(
                template=template_obj, workspace=default_workspace
            ).order_by("-version").first()

        AgentSharedPolicyAttachment.objects.create(
            agent=agent,
            template_id=template_id,
            pinned_version_id=str(version_obj.id) if version_obj else None,
            org_id=agent.agent_template.org_id,
            created_by_id=GitSyncUser.ID,
        )

    # Process shared_code — always resolve to latest committed version
    processed_templates = set()
    for sc_ref in agent_data.get("shared_code") or []:
        template = _resolve_shared_code(sc_ref, org_id, team_id)
        if not template:
            ref_label = (sc_ref.get("git_name") or sc_ref.get("name")) if isinstance(sc_ref, dict) else str(sc_ref)
            Backend.warning(f"Shared code '{ref_label}' not found, skipping")
            _add_attachment_warning(warnings, ResourceType.SHARED_CODE.value, ref_label or "unknown", agent_id, f"Shared code '{ref_label}' not found")
            continue

        if template.id in processed_templates:
            continue
        processed_templates.add(template.id)

        version_obj = SharedCodeVersion.objects.latest_version(template, default_workspace)

        if not version_obj:
            Backend.warning(f"Shared code '{template.name}' has no versions, skipping")
            _add_attachment_warning(warnings, ResourceType.SHARED_CODE.value, template.name, agent_id, f"Shared code '{template.name}' has no versions")
            continue

        if template.kind == SharedCodeKind.POST_CONVERSATION:
            agent.post_conversation_code_version = version_obj
            agent.save(update_fields=['post_conversation_code_version'])
        else:
            AgentSharedCodeAttachment.objects.create(
                agent=agent,
                template_id=str(template.id),
                version_id=str(version_obj.id),
                org_id=agent.agent_template.org_id,
                created_by_id=GitSyncUser.ID,
            )

    # Process actions (resolved by git_name first, then name)
    for action_ref in agent_data.get("actions") or []:
        if not isinstance(action_ref, dict):
            continue
        action_name = action_ref.get("name") or ""
        action_git_name = action_ref.get("git_name") or ""
        is_available = action_ref.get("is_available_to_llm", True)

        if not action_name and not action_git_name:
            Backend.warning("Action reference has no name or git_name, skipping")
            continue

        action = _resolve_action_by_name(
            action_name,
            org_id,
            team_id,
            workspace,
            git_name=action_git_name,
        )

        if not action:
            ref_label = action_git_name or action_name or "unknown"
            Backend.warning(f"Action '{ref_label}' not found, skipping")
            _add_attachment_warning(
                warnings,
                ResourceType.ACTION.value,
                ref_label,
                agent_id,
                f"Action '{ref_label}' not found",
            )
            continue

        AgentAction.objects.create(agent=agent, action=action, is_available_to_llm=is_available)


# TODO: migrate to AgentImporter(ResourceImporter)
def import_agent_data(
    agent_data: Dict[str, Any],
    org_id: str,
    team_id: str,
    create_new_version: bool = True,
    track_new_ids: Optional[Dict[str, Any]] = None,
) -> Tuple[Agent, ImportStatus]:
    """
    Import agent from structured JSON data.

    This function orchestrates the agent import process by delegating to focused
    helper functions for each step: validation, template resolution, change detection,
    and database operations.

    Args:
        agent_data: Dict with agent configuration
        org_id: Organization ID
        team_id: Team ID
        create_new_version: If True, creates new version. If False, uses v1.0
        track_new_ids: Optional dict to track newly generated template IDs

    Returns:
        Tuple of (Agent instance, ImportStatus)

    Raises:
        ValidationError: If required fields are missing or invalid
        GitImportError: If agent creation fails due to database constraints
    """
    # Step 1: Validate inputs and extract required parameters
    name, agent_type, llm_model_config = _validate_and_extract_agent_params(agent_data)
    git_name = (agent_data.get("git_name") or "").strip()
    Backend.info(f"Importing agent: {name} ({git_name or 'missing git_name'})")

    # Step 2: Resolve template ID (from YAML, by name lookup, or generate new)
    template_id = _resolve_agent_template_id(agent_data, org_id, team_id, track_new_ids)

    # Step 3: Create agent within transaction
    # Note: Change detection is now done in jobs layer (ChangeDetector)
    warnings: List[Dict[str, Any]] = []

    try:
        with transaction.atomic():
            # Get or create template
            template, template_created = _get_or_create_agent_template(
                template_id, name, git_name, agent_data, agent_type, org_id, team_id
            )

            workspace = Workspace.objects.filter(team=template.team, is_default=True).first()
            if not workspace:
                raise ValueError(
                    f"No default workspace found for team {template.team_id}. "
                    "The team's default workspace should have been created on Team.save()."
                )

            # Determine version number
            new_version = template.next_available_version(workspace) if create_new_version else 1
            Backend.info(f"Creating new agent for template {template.id}, version {new_version}")

            # Build agent kwargs and create agent
            agent_kwargs = _build_agent_kwargs(template, agent_data, llm_model_config, new_version, workspace)
            agent = Agent.objects.create(**agent_kwargs)
            Backend.info(f"Created agent with new ID: {agent.id}")

            # Update policies and voice config BEFORE creating draft
            # so draft gets correct policy data
            _update_agent_policies(agent, agent_data)
            _update_voice_config(agent, agent_data)

            # Setup new templates (set live_version, create draft)
            # This must come AFTER policy update so draft copies correct policies
            if template_created:
                _setup_new_template(template, agent, agent_kwargs, agent_data)

            # Update attachments (actions, shared code, shared policies)
            # Pass warnings list to collect non-critical failures
            _update_agent_attachments(agent, agent_data, warnings)

            # Log any attachment warnings
            if warnings:
                Backend.info(f"Agent {agent.id} imported with {len(warnings)} attachment warnings")
                for warning in warnings:
                    Backend.info(f"  - {warning['resource_type']} {warning['resource_id']}: {warning['message']}")

                # Store warnings in agent for retrieval by caller
                # This is a temporary attribute that _import_items can access
                agent._import_warnings = warnings

            status = ImportStatus.NEW_TEMPLATE if template_created else ImportStatus.NEW_VERSION
            Backend.info(
                f"Imported agent {agent.id} "
                f"(template: {template.name}, version: {agent.version}, status: {status.value})"
            )

            return agent, status

    except Exception as e:
        # Re-raise validation errors as-is
        if isinstance(e, ValidationError):
            raise

        # Wrap other exceptions in GitImportError for clarity
        Backend.error(f"Failed to import agent '{name}': {str(e)}\n{traceback.format_exc()}")
        raise GitImportError(f"Failed to import agent '{name}': {str(e)}") from e


def import_shared_policy_data(
    policy_data: Dict[str, Any],
    org_id: str,
    team_id: str,
    track_new_ids: Optional[Dict[str, Any]] = None,
) -> Tuple[SharedPolicyVersion, ImportStatus]:
    """Import shared policy from structured JSON data.

    Delegates to SharedPolicyImporter. This wrapper preserves the function
    signature expected by _import_items().
    """
    from agents.git_sync.importers import SharedPolicyImporter

    importer = SharedPolicyImporter(org_id, team_id)
    return importer.import_resource(policy_data, track_new_ids)


def import_shared_code_data(code_data, org_id, team_id, track_new_ids=None):
    """Thin wrapper — delegates to SharedCodeImporter."""
    return SharedCodeImporter(org_id, team_id).import_resource(code_data, track_new_ids)


def import_action_data(
    action_data: Dict[str, Any],
    org_id: str,
    team_id: str,
    track_new_ids: Optional[Dict[str, Any]] = None,
) -> Tuple[LLMActionVersion, ImportStatus]:
    """Thin wrapper for backward compat — delegates to ActionImporter."""
    from agents.git_sync.importers import ActionImporter
    return ActionImporter(org_id, team_id).import_resource(action_data, track_new_ids)


# TODO: migrate to TestCaseImporter(ResourceImporter)
def import_test_case_data(
    test_case_data: Dict[str, Any],
    org_id: str,
    team_id: str,
    track_new_ids: Optional[Dict[str, Any]] = None,
) -> Tuple[TestCase, ImportStatus]:
    """
    Import test case from structured JSON data.

    Test cases use a versioned model:
    - TestCaseTemplate: Stable identity (name, git_name, team)
    - TestCase: Versioned content (draft or committed versions)

    Git sync imports into the draft version and then publishes a new committed
    version (git is the source of truth).

    Note: Assignments are managed in UI only, not synced via git.
    See shared/schemas/litmus.py for schema.

    Args:
        test_case_data: Dict with test case configuration (TestCase schema)
        org_id: Organization ID
        team_id: Team ID
        track_new_ids: Optional dict to track newly generated IDs

    Returns:
        Tuple of (TestCase instance, ImportStatus)

    Raises:
        ValidationError: If required fields are missing or invalid
    """
    test_case_name = test_case_data.get("name", "")
    test_case_git_name = test_case_data.get("git_name", "")

    if not test_case_name:
        raise ValidationError("Test case name is required")

    # Validate git_name format (prevents path traversal)
    if test_case_git_name and not GIT_NAME_PATTERN.fullmatch(test_case_git_name):
        raise ValidationError(
            f"git_name '{test_case_git_name}' must be lowercase kebab-case (letters, numbers, hyphens)"
        )

    if not test_case_git_name:
        raise ValidationError("git_name is required for test case import")

    # Find existing template by git_name (stable identity)
    existing_template: Optional[TestCaseTemplate] = TestCaseTemplate.objects.filter(
        git_name=test_case_git_name, team_id=team_id
    ).first()

    if existing_template:
        Backend.info(f"Found existing test case template by git_name: {test_case_git_name} -> {existing_template.id}")
    else:
        Backend.info(f"No existing test case template with git_name '{test_case_git_name}', will create new")

    # Get default workspace for the team (required for TestCase)
    default_workspace = Workspace.objects.filter(team_id=team_id, is_default=True).first()
    if not default_workspace:
        raise ValidationError(f"No default workspace found for team {team_id}")

    Backend.info(f"Importing test case: {test_case_name} (git_name={test_case_git_name})")

    with transaction.atomic():
        if existing_template:
            # Get latest committed version for change comparison
            latest_committed = TestCase.objects.latest_version(existing_template, default_workspace)

            if latest_committed is None:
                raise ValueError(
                    f"Data integrity error: TestCaseTemplate '{existing_template.id}' has no committed version. "
                    f"All test cases must have at least one committed version."
                )

            current_data = {
                "name": existing_template.name,
                "git_name": existing_template.git_name or "",
                "description": latest_committed.description or "",
                "user_scenario_guide": latest_committed.user_scenario_guide or "",
                "when_to_fail": list(latest_committed.when_to_fail or []),
                "max_steps": latest_committed.max_steps,
                "simulations_per_run": latest_committed.simulations_per_run,
                "tags": list(latest_committed.tags or []),
                "metadata": latest_committed.metadata or {},
                "sample_conversation": latest_committed.sample_conversation or [],
            }

            import_data = {
                "name": test_case_name,
                "git_name": test_case_git_name,
                "description": test_case_data.get("description", ""),
                "user_scenario_guide": test_case_data.get("user_scenario_guide", ""),
                "when_to_fail": test_case_data.get("when_to_fail", []),
                "max_steps": test_case_data.get("max_steps", 20),
                "simulations_per_run": test_case_data.get("simulations_per_run", 3),
                "tags": test_case_data.get("tags", []),
                "metadata": test_case_data.get("metadata", {}),
                "sample_conversation": test_case_data.get("sample_conversation", []),
            }

            if current_data == import_data:
                Backend.info(f"No changes detected for test case '{test_case_name}', skipping")
                return latest_committed, ImportStatus.UNCHANGED

            if existing_template.name != test_case_name:
                existing_template.name = test_case_name
                existing_template.save(update_fields=['name', 'updated_at'])

            TestCase.objects.update_draft(
                template=existing_template,
                workspace=default_workspace,
                description=test_case_data.get("description", ""),
                user_scenario_guide=test_case_data.get("user_scenario_guide", ""),
                when_to_fail=test_case_data.get("when_to_fail", []),
                max_steps=test_case_data.get("max_steps", 20),
                simulations_per_run=test_case_data.get("simulations_per_run", 3),
                tags=test_case_data.get("tags", []),
                metadata=test_case_data.get("metadata", {}),
                sample_conversation=test_case_data.get("sample_conversation", []),
            )

            committed_version = TestCase.objects.publish(existing_template, default_workspace)

            Backend.info(
                f"Updated test case '{test_case_name}' (template={existing_template.id}, "
                f"committed_version={committed_version.id}, v{committed_version.version})"
            )

            return committed_version, ImportStatus.UPDATED

        else:
            # Create new TestCaseTemplate
            new_template = TestCaseTemplate.objects.create(
                team_id=team_id,
                org_id=org_id,
                name=test_case_name,
                git_name=test_case_git_name,
                created_by_id=GitSyncUser.ID,
            )

            # Create draft TestCase first
            TestCase.objects.create_draft(
                template=new_template,
                workspace=default_workspace,
                description=test_case_data.get("description", ""),
                sample_conversation=test_case_data.get("sample_conversation", []),
                when_to_fail=test_case_data.get("when_to_fail", []),
                max_steps=test_case_data.get("max_steps", 20),
                simulations_per_run=test_case_data.get("simulations_per_run", 3),
                user_scenario_guide=test_case_data.get("user_scenario_guide", ""),
                tags=test_case_data.get("tags", []),
                metadata=test_case_data.get("metadata", {}),
            )

            # Publish draft to create v1 committed version (git is source of truth)
            committed_version = TestCase.objects.publish(new_template, default_workspace)

            # Track newly created test case for git pushback
            if track_new_ids is not None and "test_cases" in track_new_ids:
                track_new_ids["test_cases"].append({
                    "name": test_case_name,
                    "id": str(committed_version.id),
                    "template_id": str(new_template.id),
                    "git_name": new_template.git_name,
                })

            Backend.info(
                f"Created test case '{test_case_name}' (template={new_template.id}, "
                f"committed_version={committed_version.id}, v{committed_version.version})"
            )
            return committed_version, ImportStatus.CREATED
