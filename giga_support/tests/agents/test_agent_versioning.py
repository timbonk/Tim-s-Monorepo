"""Tests for Agent versioning system (integer versions, constraints, validation).

Tests cover new versioning behavior introduced in migration 0190:
- Unique constraints for drafts and committed versions
- Live version validation
- Content hash field coverage
"""

import json
import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError

from agents.types.base_types import AgentType


@pytest.mark.django_db(transaction=True)
def test_agent_unique_constraints(org_id, make_template, make_agent):
    """Verify unique constraints prevent duplicate drafts and versions."""
    from django.db import transaction
    
    template = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    
    # Can create one draft
    draft1 = make_agent(template, version=None)
    assert draft1.version is None
    
    # Cannot create another draft (violates uq_agent_template_workspace_draft)
    with transaction.atomic():
        with pytest.raises(IntegrityError, match="uq_agent_template_workspace_draft"):
            make_agent(template, version=None)
    
    # Can create v1
    v1 = make_agent(template, version=1)
    assert v1.version == 1
    
    # Cannot create another v1 (violates uq_agent_template_workspace_version)
    with transaction.atomic():
        with pytest.raises(IntegrityError, match="uq_agent_template_workspace_version"):
            make_agent(template, version=1)
    
    # Can create v2 (different version number)
    v2 = make_agent(template, version=2)
    assert v2.version == 2


@pytest.mark.django_db
def test_agent_template_live_version_validation(org_id, make_template, make_agent):
    """Verify live_version must be a committed version, not a draft."""
    template = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    draft = make_agent(template, version=None)
    v1 = make_agent(template, version=1)
    v2 = make_agent(template, version=2)
    
    # Can set committed version as live
    template.live_version = v1
    template.clean()  # Should pass
    template.save()
    assert template.live_version.id == v1.id
    
    # Can update to different committed version
    template.live_version = v2
    template.clean()  # Should pass
    template.save()
    assert template.live_version.id == v2.id
    
    # Cannot set draft as live_version
    template.live_version = draft
    with pytest.raises(ValidationError, match="must be a committed version"):
        template.clean()
    
    # Refresh and verify v2 is still live
    template.refresh_from_db()
    assert template.live_version.id == v2.id


@pytest.mark.django_db
def test_agent_get_hashable_content_coverage(org_id, make_template, make_agent):
    """Verify get_hashable_content() includes all semantic fields."""
    template = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    agent = make_agent(template, version=1)
    
    content = agent.get_hashable_content()
    
    # Verify critical field categories are present
    assert 'llm_model' in content
    assert 'voice_config' in content
    assert 'preprocessing_code' in content
    assert 'postprocessing_code' in content
    assert 'initialization_code' in content
    assert 'post_conversation_code' in content
    assert 'executable_code_blocks' in content
    assert 'policies' in content
    assert 'variable_store_schema' in content
    assert 'initialization_schema' in content
    assert 'shared_policies' in content
    assert 'shared_code' in content
    assert 'actions' in content
    
    # Extended config fields (from AGENT_EXTENDED_CONFIG_FIELDS)
    extended_fields = [
        'rag_config', 'identity_config', 'welcome_message_config',
        'inactivity_config', 'repeat_session_config', 'guardrails',
        'client_side_tool_calls', 'min_delay_after_user', 'min_delay_after_agent',
        'initial_speaker', 'human_transfer_config', 'close_ticket_config',
        'output_schema', 'llm_reasoning_schema', 'use_sandbox_executor',
        'session_analysis_config', 'max_tool_calls'
    ]
    
    for field in extended_fields:
        assert field in content, f"Missing field: {field}"
    
    # Verify content is JSON-serializable (required for hashing)
    json.dumps(content, default=str)  # Should not raise
