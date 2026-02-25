from typing import Dict, Any, Optional

import uuid
from django.core.exceptions import ValidationError
from django.db.models import Q, Case, When, Value, IntegerField
from django.db import transaction

from constants import CUSTOM_FIELD_ID_PREFIX, MAX_CUSTOM_FIELD_BACKFILL
from logger import Backend
from .models import CustomFieldDefinition, CustomFieldAttachment
from agents.models import Agent, AgentTemplate
from clients.elastic import elastic_client
from clients.jobs import jobs_client
from services.types import TicketMedium
from qa.services.qa_dashboard_service import create_or_update_rubric_cf_chart, delete_rubric_cf_chart
from .types import CustomFieldType
from accounts.models import Team


def _is_rubric_chart_scope(cf_def: CustomFieldDefinition, attachment: CustomFieldAttachment) -> bool:
    """Check if CF/attachment is rubric-compatible at TEAM scope (ignores enabled status)."""
    is_rubric_compatible = (
        cf_def.used_in_rubrics
        and cf_def.field_type in (CustomFieldType.SELECTOR.value, CustomFieldType.BOOLEAN.value, CustomFieldType.NUMBER.value)
    )
    # TEAM scope: team is set, template and agent are null
    is_team_scope = attachment.team_id is not None and attachment.agent_template_id is None and attachment.agent_id is None
    return is_rubric_compatible and is_team_scope


def should_manage_rubric_charts(cf_def: CustomFieldDefinition, attachment: CustomFieldAttachment) -> bool:
    """Check if attachment should trigger QA chart creation (includes enabled check)."""
    return bool(attachment.enabled) and _is_rubric_chart_scope(cf_def, attachment)


# ------------------------------------------------------------
# Helper functions for building attachment scope filters
# ------------------------------------------------------------

def build_attachment_scope_filters(
    org_id: str,
    custom_field_id: str,
    *,
    agent_id: Optional[str] = None,
    agent_template_id: Optional[str] = None,
    team_id: Optional[str] = None
) -> Dict[str, Any]:
    """Build Django ORM filter kwargs for a specific attachment scope.

    Scope precedence: AGENT > TEMPLATE > TEAM
    Returns filters that uniquely identify an attachment at the specified scope level.

    Note: ORG scope (all null) is no longer supported.

    Args:
        org_id: Organization ID (required)
        custom_field_id: Custom field definition ID (required)
        agent_id: Agent ID for AGENT scope (optional)
        agent_template_id: Agent template ID for TEMPLATE scope (optional)
        team_id: Team ID for TEAM scope (required if no agent_id or agent_template_id)

    Returns:
        Dict of filter kwargs for CustomFieldAttachment.objects.filter(**kwargs)

    Raises:
        ValueError: If no scope identifier is provided (ORG scope not allowed)
    """
    filters = {
        'org_id': org_id,
        'custom_field_id': custom_field_id,
    }

    # Precedence: agent_id -> agent_template_id -> team_id
    # Each scope requires nullifying lower-precedence foreign keys to ensure uniqueness
    if agent_id:
        # AGENT scope: agent set, template/team must be null
        filters.update({
            'agent_id': str(agent_id),
            'agent_template__isnull': True,
            'team__isnull': True
        })
    elif agent_template_id:
        # TEMPLATE scope: template set, agent/team must be null
        filters.update({
            'agent_template_id': str(agent_template_id),
            'agent__isnull': True,
            'team__isnull': True
        })
    elif team_id:
        # TEAM scope: team set, template/agent must be null
        filters.update({
            'team_id': str(team_id),
            'agent_template__isnull': True,
            'agent__isnull': True
        })
    else:
        # ORG scope no longer allowed
        raise ValueError("team_id is required when not specifying agent_id or agent_template_id (ORG scope not allowed)")

    return filters


def build_team_visibility_query(team_id: Optional[str]) -> Q:
    """Build Django Q object for team-scoped attachment visibility.

    Returns attachments visible to a team across all scope levels:
    - TEAM-level: explicitly scoped to this team
    - TEMPLATE-level: templates belonging to this team (via agent_template__team_id join)
    - AGENT-level: agents whose templates belong to this team (via agent__agent_template__team_id join)

    Note: ORG scope (all null) is no longer supported.

    Uses Django relationship traversal for efficient single-query filtering instead of
    pre-fetching template/agent IDs in separate queries.

    Args:
        team_id: Team ID to filter by (required).

    Returns:
        Django Q object for filtering CustomFieldAttachment queryset

    Raises:
        ValueError: If team_id is not provided
    """
    if not team_id:
        raise ValueError("team_id is required")

    return (
        # TEAM scope: attachments explicitly scoped to this team
        (Q(team_id=team_id) & Q(agent_template__isnull=True) & Q(agent__isnull=True)) |
        # TEMPLATE scope: attachments for templates that belong to this team (via FK join)
        (Q(agent_template__isnull=False) & Q(agent_template__team_id=team_id)) |
        # AGENT scope: attachments for agents whose templates belong to this team (via double FK join)
        (Q(agent__isnull=False) & Q(agent__agent_template__team_id=team_id))
    )

def create_custom_field(org_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
    name = data.get('name')
    description = data.get('description')
    field_type = data.get('field_type')
    options = data.get('options')
    examples = data.get('examples')
    schema = data.get('schema')
    enabled = data.get('enabled', True)
    used_in_rubrics = bool(data.get('used_in_rubrics', False))
    llm_model_config = data.get('llm_model_config') or {}
    # Accept prompts from frontend directly
    premium_system_prompt: Optional[str] = data.get('premium_system_prompt')
    premium_user_message: Optional[str] = data.get('premium_user_message')
    is_message_level = bool(data.get('is_message_level', False))
    is_computed = bool(data.get('is_computed', False))

    if not all([name, description, field_type]):
        raise ValueError("name, description, and field_type are required")

    # Premium rubric when a custom model is selected OR when message-level is enabled
    def _has_custom_model(model_config: Dict[str, Any]) -> bool:
        model_name = (model_config or {}).get('model')
        return isinstance(model_name, str) and bool(model_name.strip())
    is_premium_flag = (used_in_rubrics and _has_custom_model(llm_model_config)) or is_message_level

    # Prevent duplicate names within the same organization (case-sensitive)
    # Get all custom field IDs that have attachments in this org
    org_field_ids = CustomFieldAttachment.objects.filter(
        org_id=org_id
    ).values_list('custom_field_id', flat=True).distinct()
    
    # Check if any field in this org already has this exact name
    if (
        CustomFieldDefinition.objects
        .filter(name=str(name), id__in=org_field_ids)
        .exists()
    ):
        raise ValidationError("A custom field with this name already exists in your organization")

    team_id = data.get('team_id')
    agent_template_id = data.get('agent_template_id')
    agent_id = data.get('agent_id')

    # Validate that at least one scope identifier is provided (no ORG scope)
    if not any([team_id, agent_template_id, agent_id]):
        raise ValueError(
            "team_id is required when not specifying agent_template_id or agent_id (ORG scope not allowed)"
        )

    cf_id = f"{CUSTOM_FIELD_ID_PREFIX}{uuid.uuid4()}"
    cf_def = CustomFieldDefinition(
        id=cf_id,
        name=name,
        description=description,
        field_type=field_type,
        options=options,
        examples=examples,
        schema=schema,
        is_premium=is_premium_flag,
        used_in_rubrics=used_in_rubrics,
        premium_system_prompt=premium_system_prompt if isinstance(premium_system_prompt, str) else None,
        premium_user_message=premium_user_message if isinstance(premium_user_message, str) else None,
        llm_model_config=llm_model_config if isinstance(llm_model_config, dict) else {},
        is_message_level=is_message_level,
        is_computed=is_computed,
        is_archived=False,
    )

    try:
        cf_def.full_clean()
        cf_def.save()
    except Exception as exc:
        Backend.error(f"Validation error creating custom field definition: {exc}")
        raise

    att_kwargs = {
        'org_id': org_id,
        'custom_field_id': cf_def.id,
        'enabled': bool(enabled),
    }
    # Precedence: agent_id -> agent_template_id -> team_id
    if agent_id:
        att_kwargs['agent_id'] = str(agent_id)
    elif agent_template_id:
        att_kwargs['agent_template_id'] = str(agent_template_id)
    elif team_id:
        att_kwargs['team_id'] = str(team_id)

    try:
        att = CustomFieldAttachment(**att_kwargs)
        att.full_clean()
        att.save()
    except Exception as exc:
        Backend.error(f"Validation error creating attachment for custom field {cf_def.id}: {exc}")
        try:
            cf_def.delete()
        except Exception:
            pass
        raise

    Backend.info("Successfully created new custom field definition and attachment")
    # Create QA dashboard charts for rubric fields at TEAM scope
    try:
        if should_manage_rubric_charts(cf_def, att):
            team_obj = Team.objects.filter(id=att.team_id).first() if att.team_id else None
            for medium in (TicketMedium.VOICE, TicketMedium.CHAT):
                create_or_update_rubric_cf_chart(org_id=org_id, ticket_medium=medium, cf_def=cf_def, team=team_obj)
    except Exception as _:
        pass
    return {"success": True, "id": cf_def.id}


def update_custom_field(org_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
    cf_id = data.get('id')
    if not cf_id:
        raise ValueError("id is required")

    name = data.get('name')
    description = data.get('description')
    field_type = data.get('field_type')
    options = data.get('options')
    examples = data.get('examples')
    schema = data.get('schema')
    enabled = data.get('enabled')
    used_in_rubrics = data.get('used_in_rubrics')
    llm_model_config = data.get('llm_model_config')
    # Accept prompts from frontend directly
    incoming_premium_system_prompt: Optional[str] = data.get('premium_system_prompt')
    incoming_premium_user_message: Optional[str] = data.get('premium_user_message')
    is_message_level = data.get('is_message_level')
    is_computed = data.get('is_computed')

    team_id = data.get('team_id')
    agent_template_id = data.get('agent_template_id')
    agent_id = data.get('agent_id')

    try:
        cf_def = CustomFieldDefinition.objects.get(id=cf_id, is_archived=False)
    except CustomFieldDefinition.DoesNotExist:
        raise ValueError("Custom field definition not found or archived")

    # Multi-tenant guard: requesting org must be associated to this definition
    has_org_association = CustomFieldAttachment.objects.filter(
        custom_field_id=cf_id,
        org_id=org_id,
    ).exists()
    if not has_org_association:
        raise ValueError("Forbidden: custom field is not associated with your organization")

    # Update definition fields if provided
    if name is not None:
        # Prevent duplicate names within the same organization (case-sensitive)
        # Get all custom field IDs that have attachments in this org
        org_field_ids = CustomFieldAttachment.objects.filter(
            org_id=org_id
        ).values_list('custom_field_id', flat=True).distinct()

        # Check if any other field in this org has the exact same name
        if (
            CustomFieldDefinition.objects
            .filter(name=str(name), id__in=org_field_ids)
            .exclude(id=cf_id)
            .exists()
        ):
            raise ValidationError("A custom field with this name already exists in your organization")
        cf_def.name = name

    if description is not None:
        cf_def.description = description

    if field_type is not None:
        cf_def.field_type = field_type
        # Note: type-specific field clearing is handled by model's clean() method
        # which validates field_type consistency with options/examples/schema

    # Update type-specific fields (model validation ensures consistency)
    if options is not None:
        cf_def.options = options
    if examples is not None:
        cf_def.examples = examples
    if schema is not None:
        cf_def.schema = schema
    # Update rubrics fields
    if used_in_rubrics is not None:
        cf_def.used_in_rubrics = bool(used_in_rubrics)
    # Update premium system prompt
    if incoming_premium_system_prompt is not None:
        cf_def.premium_system_prompt = incoming_premium_system_prompt
    # Update premium user prompt
    if incoming_premium_user_message is not None:
        cf_def.premium_user_message = incoming_premium_user_message
    # Update message level
    if is_message_level is not None:
        cf_def.is_message_level = bool(is_message_level)
    # Update computed field flag
    if is_computed is not None:
        cf_def.is_computed = bool(is_computed)
    # Update model config (always persisted; runtime may selectively apply)
    if llm_model_config is not None:
        cf_def.llm_model_config = llm_model_config if isinstance(llm_model_config, dict) else {}

    # Auto-toggle premium for rubric fields based on presence of custom model selection OR message-level
    # Only recalculate if used_in_rubrics, llm_model_config, or is_message_level were actually updated
    if used_in_rubrics is not None or llm_model_config is not None or is_message_level is not None:
        model_config = cf_def.llm_model_config or {}
        model_name = model_config.get('model')
        has_custom_model = isinstance(model_name, str) and bool(model_name.strip())
        cf_def.is_premium = (bool(cf_def.used_in_rubrics) and has_custom_model) or bool(cf_def.is_message_level)

    # Model's full_clean() will validate field_type consistency
    # (e.g., selector requires options, object requires schema, etc.)
    try:
        cf_def.full_clean()
        cf_def.save()
    except Exception as exc:
        Backend.error(f"Validation error updating custom field definition {cf_id}: {exc}")
        raise

    # If this is a definition-only update (no scope identifiers and no enabled flag),
    # do not create or modify any attachment. This avoids unintentionally adding an
    # ORG-level attachment when saving metadata-only changes from the UI.
    if (agent_id is None and agent_template_id is None and team_id is None and enabled is None):
        Backend.info(f"Definition-only update for custom field {cf_id}; skipping attachment upsert")
        return {"success": True}

    # Build scope-specific filters for querying (contains __isnull lookups)
    att_filters = build_attachment_scope_filters(
        org_id=org_id,
        custom_field_id=cf_def.id,
        agent_id=agent_id,
        agent_template_id=agent_template_id,
        team_id=team_id
    )

    # Try to get existing attachment using filters
    try:
        att = CustomFieldAttachment.objects.get(**att_filters)
        # Update enabled status if provided
        if enabled is not None:
            att.enabled = bool(enabled)
            att.full_clean()
            att.save()
    except CustomFieldAttachment.DoesNotExist:
        # Create new attachment with explicit field assignments (no __isnull lookups)
        # Build create kwargs without filter-only keys like agent_template__isnull
        create_kwargs = {
            'org_id': org_id,
            'custom_field_id': cf_def.id,
            'enabled': bool(enabled) if enabled is not None else True,
        }

        # Set scope-specific foreign keys explicitly
        # Precedence: agent_id -> agent_template_id -> team_id
        if agent_id:
            create_kwargs['agent_id'] = str(agent_id)
        elif agent_template_id:
            create_kwargs['agent_template_id'] = str(agent_template_id)
        elif team_id:
            create_kwargs['team_id'] = str(team_id)
        else:
            raise ValueError("team_id is required when not specifying agent_id or agent_template_id (ORG scope not allowed)")

        att = CustomFieldAttachment(**create_kwargs)
        try:
            att.full_clean()
            att.save()
        except Exception as exc:
            Backend.error(f"Validation error creating attachment for custom field {cf_id}: {exc}")
            raise

    Backend.info(f"Successfully updated custom field with id: {cf_id}")

    # Create QA dashboard charts for rubric fields at TEAM scope
    try:
        if should_manage_rubric_charts(cf_def, att):
            team_obj = Team.objects.filter(id=att.team_id).first() if att.team_id else None
            for medium in (TicketMedium.VOICE, TicketMedium.CHAT):
                create_or_update_rubric_cf_chart(org_id=org_id, ticket_medium=medium, cf_def=cf_def, team=team_obj)
    except Exception as _:
        pass

    return {"success": True}


def delete_custom_field_attachment(org_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
    """Delete a custom field attachment at a specific scope.

    Args:
        org_id: Organization ID
        data: Dict containing 'id' (custom_field_id) and optional scope identifiers
              (agent_id, agent_template_id, team_id)

    Returns:
        Success dict

    Raises:
        ValueError: If custom_field_id is missing
        CustomFieldAttachment.DoesNotExist: If attachment not found
    """
    custom_field_id = data.get('id')
    agent_template_id = data.get('agent_template_id')
    team_id = data.get('team_id')
    agent_id = data.get('agent_id')

    if not custom_field_id:
        raise ValueError("id is required")

    # Build scope-specific filters using helper function
    att_filters = build_attachment_scope_filters(
        org_id=org_id,
        custom_field_id=custom_field_id,
        agent_id=agent_id,
        agent_template_id=agent_template_id,
        team_id=team_id
    )

    attachment = CustomFieldAttachment.objects.get(**att_filters)
    cf_def = attachment.custom_field

    # Check before deletion if we need to cleanup QA charts (ignores enabled status)
    should_cleanup = _is_rubric_chart_scope(cf_def, attachment)
    team_obj = Team.objects.filter(id=attachment.team_id).first() if attachment.team_id else None

    attachment.delete()
    Backend.info(f"Successfully deleted custom field attachment for definition: {custom_field_id}")

    # Delete QA charts for rubric ORG/TEAM attachments
    if should_cleanup:
        try:
            for medium in (TicketMedium.VOICE, TicketMedium.CHAT):
                delete_rubric_cf_chart(org_id=org_id, ticket_medium=medium, cf_def_id=cf_def.id, team=team_obj)
        except Exception:
            pass

    return {"success": True}


def delete_custom_field_definition(custom_field_id: str, requesting_org_id: str) -> Dict[str, Any]:
    """Delete an archived custom field definition and its org-specific attachments.

    This function handles multi-tenant deletion safely:
    1. Verifies the field is archived (safety check)
    2. Uses database-level locking to prevent race conditions
    3. Deletes only the requesting org's attachments
    4. Only deletes the definition if NO attachments remain across ALL orgs

    Args:
        custom_field_id: ID of the custom field definition to delete
        requesting_org_id: Organization ID making the deletion request

    Returns:
        Dict with success status and message indicating what was deleted

    Raises:
        ValueError: If field is not archived, not found, or org has no association
        CustomFieldDefinition.DoesNotExist: If definition not found
    """

    if not custom_field_id:
        raise ValueError("custom_field_id is required")
    if not requesting_org_id:
        raise ValueError("requesting_org_id is required")

    # Pre-check: verify field exists and is archived
    try:
        cf_def = CustomFieldDefinition.objects.get(id=custom_field_id)
    except CustomFieldDefinition.DoesNotExist:
        raise ValueError("Custom field definition not found")

    if not cf_def.is_archived:
        raise ValueError("Cannot delete an active custom field. Archive first.")

    # Use atomic transaction with row-level locking to prevent race conditions
    # This ensures no other org can create attachments while we're deleting
    try:
        with transaction.atomic():
            # Lock the custom field definition to prevent concurrent modifications
            cf_def = CustomFieldDefinition.objects.select_for_update().get(
                id=custom_field_id,
                is_archived=True
            )

            # Lock ALL attachments for this field (prevents concurrent attachment creation)
            all_attachments = list(
                CustomFieldAttachment.objects.select_for_update().filter(
                    custom_field_id=custom_field_id
                )
            )

            # Verify requesting org has ownership via at least one attachment
            org_attachments = [
                att for att in all_attachments
                if str(att.org_id) == str(requesting_org_id)
            ]

            if not org_attachments:
                raise ValueError("Custom field not found in your organization")

            # Delete only this org's attachments (multi-tenant safety)
            org_attachment_ids = [att.id for att in org_attachments]
            deleted_count, _ = CustomFieldAttachment.objects.filter(
                id__in=org_attachment_ids
            ).delete()

            # Check if any attachments remain in ANY org
            # Must re-query since we just deleted some attachments
            remaining_count = CustomFieldAttachment.objects.filter(
                custom_field_id=custom_field_id
            ).count()

            if remaining_count == 0:
                # No attachments left across all orgs - safe to delete definition
                cf_def.delete()
                Backend.info(f"Deleted custom field definition {custom_field_id} (last org)")
                return {
                    "success": True,
                    "message": "Custom field definition deleted"
                }
            else:
                # Other orgs still using this definition - keep it
                Backend.info(
                    f"Removed {deleted_count} attachment(s) for org {requesting_org_id}, "
                    f"{remaining_count} attachment(s) remain"
                )
                return {
                    "success": True,
                    "message": f"Removed {deleted_count} attachment(s) for your organization"
                }

    except CustomFieldDefinition.DoesNotExist:
        raise ValueError("Custom field definition not found or not archived")


def archive_custom_field(custom_field_id: str, requesting_org_id: str = None) -> Dict[str, Any]:
    """Archive a custom field definition (soft delete)."""
    if not custom_field_id:
        raise ValueError("custom_field_id is required")
    if not requesting_org_id:
        raise ValueError("requesting_org_id is required")

    try:
        cf_def = CustomFieldDefinition.objects.get(id=custom_field_id, is_archived=False)
    except CustomFieldDefinition.DoesNotExist:
        raise ValueError("Custom field definition not found or already archived")

    # Multi-tenant guard: requesting org must be associated to this definition
    has_org_association = CustomFieldAttachment.objects.filter(
        custom_field_id=custom_field_id,
        org_id=requesting_org_id,
    ).exists()
    if not has_org_association:
        raise ValueError("Forbidden: custom field is not associated with your organization")

    # Check if any active attachments exist
    active_attachments = CustomFieldAttachment.objects.filter(
        custom_field_id=custom_field_id,
        enabled=True
    ).exists()

    if active_attachments:
        raise ValueError("Cannot archive custom field with active attachments. Disable all attachments first.")

    cf_def.is_archived = True
    cf_def.save()

    Backend.info(f"Successfully archived custom field: {custom_field_id}")
    
    return {"success": True, "id": custom_field_id}


def unarchive_custom_field(custom_field_id: str, requesting_org_id: str = None) -> Dict[str, Any]:
    """Unarchive a custom field definition."""
    if not custom_field_id:
        raise ValueError("custom_field_id is required")
    if not requesting_org_id:
        raise ValueError("requesting_org_id is required")

    try:
        cf_def = CustomFieldDefinition.objects.get(id=custom_field_id, is_archived=True)
    except CustomFieldDefinition.DoesNotExist:
        raise ValueError("Custom field definition not found or not archived")

    # Multi-tenant guard: requesting org must be associated to this definition
    has_org_association = CustomFieldAttachment.objects.filter(
        custom_field_id=custom_field_id,
        org_id=requesting_org_id,
    ).exists()
    if not has_org_association:
        raise ValueError("Forbidden: custom field is not associated with your organization")

    cf_def.is_archived = False
    cf_def.save()

    Backend.info(f"Successfully unarchived custom field: {custom_field_id}")
    return {"success": True, "id": custom_field_id}


# ------------------------------------------------------------
# Custom Fields Resolution: Determine which fields apply to a specific agent/template/team
# ------------------------------------------------------------

def resolve_active_fields(
    org_id: str,
    agent_id: Optional[str] = None,
    agent_template_id: Optional[str] = None,
    team_id: Optional[str] = None
) -> list[dict]:
    """Resolve active custom fields for a given scope (AGENT/TEMPLATE/TEAM/ORG).

    Returns custom field definitions respecting scope precedence:
    AGENT > TEMPLATE > TEAM > ORG

    Uses PostgreSQL DISTINCT ON to efficiently select the highest-precedence
    attachment per field in a single query.

    Args:
        org_id: Organization ID (required)
        agent_id: Agent ID for AGENT scope resolution (optional)
        agent_template_id: Template ID for TEMPLATE scope resolution (optional)
        team_id: Team ID for TEAM scope resolution (optional)

    Returns:
        List of custom field definition dicts with keys: id, name, description,
        field_type, options, examples, schema. Sorted by name.

    Example:
        # Get fields for specific agent
        fields = resolve_active_fields(org_id="org_123", agent_id="agent_abc")

        # Get fields for template
        fields = resolve_active_fields(org_id="org_123", agent_template_id="tpl_xyz")

        # Get fields for team
        fields = resolve_active_fields(org_id="org_123", team_id="team_456")

        # Get org-level fields only
        fields = resolve_active_fields(org_id="org_123")
    """
    if not org_id:
        return []

    # If agent_id provided, derive template_id and team_id from agent
    if agent_id:
        try:
            agent = Agent.objects.select_related('agent_template__team').only(
                'id',
                'agent_template_id',
                'agent_template__team_id'
            ).get(id=agent_id)

            if agent.agent_template:
                agent_template_id = str(agent.agent_template_id)
                team_id = str(agent.agent_template.team_id) if agent.agent_template.team_id else None
        except Agent.DoesNotExist:
            return []

    # If template_id provided (and agent_id not), derive team_id from template
    elif agent_template_id:
        try:
            template = AgentTemplate.objects.select_related('team').only(
                'id',
                'team_id'
            ).get(id=agent_template_id)

            if template.team_id:
                team_id = str(template.team_id)
        except AgentTemplate.DoesNotExist:
            return []

    # Build precedence ranking: AGENT=1, TEMPLATE=2, TEAM=3
    precedence = Case(
        When(agent_id=agent_id, then=Value(1)) if agent_id else When(pk=None, then=Value(99)),
        When(agent_template_id=agent_template_id, then=Value(2)) if agent_template_id else When(pk=None, then=Value(99)),
        When(team_id=team_id, then=Value(3)) if team_id else When(pk=None, then=Value(99)),
        default=Value(99),
        output_field=IntegerField()
    )

    # Single query: fetch applicable attachments, rank by precedence, keep best per field
    attachments = (
        CustomFieldAttachment.objects
        .select_related('custom_field')
        .filter(
            org_id=org_id,
            enabled=True,
            custom_field__is_archived=False
        )
        .annotate(precedence_rank=precedence)
        .filter(precedence_rank__lt=99)
        .order_by('custom_field_id', 'precedence_rank')
        .distinct('custom_field_id')
    )

    # Build result list
    result = []
    for att in attachments:
        cf = att.custom_field
        result.append({
            'id': cf.id,
            'name': cf.name,
            'description': cf.description,
            'field_type': cf.field_type,
            'options': cf.options,
            'examples': cf.examples,
            'schema': cf.schema,
            # Include premium config so downstream (Agents/Jobs) can route premium extraction
            'is_premium': cf.is_premium,
            'premium_system_prompt': cf.premium_system_prompt,
            'premium_user_message': cf.premium_user_message,
            'llm_model_config': cf.llm_model_config if cf.llm_model_config else None,
            'is_message_level': cf.is_message_level,
            'is_computed': cf.is_computed,
        })

    result.sort(key=lambda x: x.get('name') or '')
    return result


def backfill_custom_field(
    org_id: str,
    custom_field_id: str,
    ticket_medium: str,
    limit: int = MAX_CUSTOM_FIELD_BACKFILL,
    overwrite: bool = True,
    dry_run: bool = False
) -> Dict[str, Any]:
    f"""Queue a backfill job to re-extract a single custom field for up to {MAX_CUSTOM_FIELD_BACKFILL} tickets.

    This function:
    1. Validates the custom field exists and belongs to the org
    2. Loads the full field definition
    3. Queries ES for ticket IDs (respecting the limit)
    4. Either:
       - (Normal mode) Calls the Jobs service to enqueue the backfill job
       - (Dry run) Extracts values from sample tickets and returns preview

    Args:
        org_id: Organization ID
        custom_field_id: ID of the custom field to backfill
        ticket_medium: Ticket medium ("voice", "chat", or "email")
        limit: Maximum number of tickets to backfill (default {MAX_CUSTOM_FIELD_BACKFILL}, max {MAX_CUSTOM_FIELD_BACKFILL})
        overwrite: Whether to recompute fields that already have values (default True)
        dry_run: If True, extract values from up to 'limit' tickets and return preview without persisting

    Returns:
        Normal mode: Dict with job_id and accepted count
        Dry run mode: Dict with preview list and stats

    Raises:
        ValueError: If validation fails
        CustomFieldDefinition.DoesNotExist: If field not found
    """
    # Validate limit
    if limit <= 0 or limit > MAX_CUSTOM_FIELD_BACKFILL:
        raise ValueError(f"limit must be between 1 and {MAX_CUSTOM_FIELD_BACKFILL}")

    # Validate ticket_medium
    try:
        TicketMedium(ticket_medium)  # Validate by attempting conversion
    except ValueError:
        valid_mediums = [TicketMedium.VOICE.value, TicketMedium.CHAT.value, TicketMedium.EMAIL.value]
        raise ValueError(f"ticket_medium must be one of: {', '.join(valid_mediums)}")

    # Verify custom field exists and belongs to this org
    try:
        cf_def = CustomFieldDefinition.objects.get(id=custom_field_id)
    except CustomFieldDefinition.DoesNotExist:
        raise ValueError("Custom field not found")

    # Multi-tenant guard: requesting org must have an attachment for this field
    has_org_association = CustomFieldAttachment.objects.filter(
        custom_field_id=custom_field_id,
        org_id=org_id,
    ).exists()
    if not has_org_association:
        raise ValueError("Custom field is not associated with your organization")

    # Build custom field definition payload for Jobs
    custom_field_payload = {
        "id": cf_def.id,
        "name": cf_def.name,
        "description": cf_def.description,
        "field_type": cf_def.field_type,
    }

    # Add optional fields if present
    if cf_def.options:
        custom_field_payload["options"] = cf_def.options
    if cf_def.examples:
        custom_field_payload["examples"] = cf_def.examples
    if cf_def.schema:
        custom_field_payload["schema"] = cf_def.schema
    if cf_def.is_premium:
        custom_field_payload["is_premium"] = cf_def.is_premium
    if cf_def.premium_system_prompt:
        custom_field_payload["premium_system_prompt"] = cf_def.premium_system_prompt
    if cf_def.premium_user_message:
        custom_field_payload["premium_user_message"] = cf_def.premium_user_message
    # Include llm_model_config if present
    if cf_def.llm_model_config:
        custom_field_payload["llm_model_config"] = cf_def.llm_model_config
    if cf_def.is_message_level:
        custom_field_payload["is_message_level"] = cf_def.is_message_level

    # Use match_all query to get recent tickets
    filter_query = {"match_all": {}}

    # Build full ES query with sorting and limit
    # Get read index based on ticket medium
    index_name = elastic_client.get_read_index_by_ticket_medium(org_id, ticket_medium)

    # Query ES for ticket IDs
    # Jobs service will fetch full documents, so we only need IDs
    es_query = {
        "size": limit,
        "sort": [{"created_at": {"order": "desc"}}],
        "_source": False,  # Don't fetch _source, we only need _id
        "query": filter_query
    }

    try:
        response = elastic_client.client.search(index=index_name, body=es_query)
        hits = response.get("hits", {}).get("hits", [])
        total_available = response.get("hits", {}).get("total", {}).get("value", 0)

        if not hits:
            if dry_run:
                return {
                    "preview": [],
                    "stats": {
                        "sampled": 0,
                        "successful": 0,
                        "failed": 0,
                        "avg_time_ms": 0,
                        "total_available": 0,
                        "estimated_full_time": "N/A"
                    }
                }
            else:
                return {
                    "job_id": None,
                    "accepted": 0,
                    "message": "No tickets found for the requested selection"
                }

        # Extract ticket IDs and indices
        ticket_ids: list[str] = []
        id_to_index: dict[str, str] = {}
        for hit in hits:
            ticket_id = hit.get("_id")
            hit_index = hit.get("_index")
            if ticket_id:
                ticket_ids.append(ticket_id)
                if hit_index:
                    id_to_index[ticket_id] = hit_index

        # Call Jobs service (will either persist or just return preview based on dry_run)
        job_response = jobs_client.backfill_custom_field(
            org_id=org_id,
            ticket_medium=ticket_medium,
            ticket_ids=ticket_ids,
            custom_field=custom_field_payload,
            overwrite=overwrite,
            id_to_index=id_to_index,
            dry_run=dry_run  # Pass through dry_run flag
        )

        if dry_run:
            # Jobs returns preview data directly
            Backend.info(f"Dry run completed for {len(ticket_ids)} tickets")
            return job_response
        else:
            # Jobs returns job_id
            Backend.info(
                f"Queued custom field backfill job for {len(ticket_ids)} tickets "
                f"(field: {custom_field_id}, medium: {ticket_medium})"
            )
            return {
                "job_id": job_response.get("job_id"),
                "accepted": len(ticket_ids)
            }

    except Exception as e:
        Backend.error(f"Error querying ES for backfill: {str(e)}")
        raise ValueError(f"Failed to query tickets: {str(e)}")
