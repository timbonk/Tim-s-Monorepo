"""Tests for accounts.views.fetch_memories endpoint.

Validates memory config creation and memory object creation behavior.
"""

import pytest
from django.test import RequestFactory
from accounts.views import fetch_memories
from accounts.models import MemoryConfig, Memory
from constants import JOBS_AUTH_HEADERS
import json

# Import shared helpers from conftest
from tests.accounts.conftest import (
    create_org_memory_config,
    create_agent_memory_config,
    create_memory,
)


# --- Endpoint Helper ---

def call_fetch_memories(end_user_id: str, org_id: str, agent_id: str = None):
    """Helper to create request and call fetch_memories endpoint."""
    factory = RequestFactory()
    request_body = {
        "end_user_id": end_user_id,
        "org_id": org_id,
    }
    if agent_id:
        request_body["agent_id"] = agent_id
    
    request = factory.post(
        "/accounts/fetch_memories",
        data=json.dumps(request_body),
        content_type="application/json",
        HTTP_AUTHORIZATION=JOBS_AUTH_HEADERS["Authorization"],
    )
    return fetch_memories(request)


# --- Tests ---

@pytest.mark.django_db
def test_creates_org_memory_config_when_missing_and_agent_disabled(org_id, clean_memory_state):
    """
    Test that fetch_memories creates an org-level memory config when:
    - Memory config is missing for the org
    - Agent is disabled (enabled=False by default)
    """
    end_user_id = "test_user_123"
    
    response = call_fetch_memories(end_user_id, org_id)
    
    assert response.status_code == 200
    
    memory_config = MemoryConfig.objects.filter(org_id=org_id, agent_id=None).first()
    assert memory_config is not None, "Memory config should be created for org_id"
    assert memory_config.org_id == org_id
    assert memory_config.agent_id is None
    assert memory_config.enabled is False, "Memory config should be disabled by default"
    
    memory = Memory.objects.filter(end_user_id=end_user_id, memory_config=memory_config).first()
    assert memory is None, "No memory object should be created when memory config is disabled"


@pytest.mark.django_db
def test_existing_memory_returns_none_when_config_disabled(org_id, clean_memory_state):
    """
    Test that fetch_memories returns None for existing memory when config is disabled.
    
    This ensures consistent behavior between:
    - New user with disabled config -> returns None
    - Existing user with disabled config -> also returns None
    """
    end_user_id = "test_user_existing_disabled"
    
    # Create an ENABLED config and memory first
    memory_config = create_org_memory_config(org_id, enabled=True)
    existing_memory = create_memory(end_user_id, memory_config, {"preferred_name": "Test"})
    
    # Verify memory exists
    assert Memory.objects.filter(id=existing_memory.id).exists()
    
    # Now DISABLE the config
    memory_config.enabled = False
    memory_config.save()
    
    # Fetch memory - should return None since config is disabled
    response = call_fetch_memories(end_user_id, org_id)
    
    assert response.status_code == 200
    response_data = json.loads(response.content)
    
    # Memory should be None in response (disabled config)
    assert response_data.get("memory") is None, \
        "Memory should be None when config is disabled, even for existing users"


@pytest.mark.django_db
def test_creates_memory_when_org_config_exists_and_enabled(org_id, clean_memory_state):
    """
    Test that fetch_memories creates a memory object when:
    - Org-level memory config exists and is enabled
    """
    memory_config = create_org_memory_config(org_id, enabled=True)
    end_user_id = "test_user_456"
    
    response = call_fetch_memories(end_user_id, org_id)
    
    assert response.status_code == 200
    
    memory = Memory.objects.filter(end_user_id=end_user_id, memory_config=memory_config).first()
    assert memory is not None, "Memory object should be created when config is enabled"
    assert memory.end_user_id == end_user_id
    assert memory.memory_config == memory_config
    assert memory.memory_data == {}, "Memory should have empty dict as base schema"


@pytest.mark.django_db
def test_agent_memory_config_migrates_org_level_memory_data(org_id, clean_memory_state):
    """
    Test that when an agent-specific memory config exists with a compatible schema,
    existing org-level memory data is migrated to the new agent-specific memory.
    """
    org_memory_config = create_org_memory_config(org_id, enabled=True)
    end_user_id = "test_user_migration"
    org_memory_data = {"preferred_language": "es", "preferred_name": "Carlos"}
    create_memory(end_user_id, org_memory_config, org_memory_data)
    
    agent_id = "test_agent_123"
    agent_memory_config = create_agent_memory_config(org_id, agent_id, enabled=True)
    
    response = call_fetch_memories(end_user_id, org_id, agent_id)
    
    assert response.status_code == 200
    
    agent_memory = Memory.objects.filter(end_user_id=end_user_id, memory_config=agent_memory_config).first()
    assert agent_memory is not None, "Agent-specific memory should be created"
    assert agent_memory.memory_data.get("preferred_language") == "es"
    assert agent_memory.memory_data.get("preferred_name") == "Carlos"


@pytest.mark.django_db
def test_agent_memory_config_incompatible_schema_prevents_migration(org_id, clean_memory_state):
    """
    Test that when an agent-specific memory config has an incompatible schema,
    org-level memory data is NOT migrated (empty dict used instead).
    """
    org_memory_config = create_org_memory_config(org_id, enabled=True)
    end_user_id = "test_user_incompatible"
    org_memory_data = {"preferred_language": "es", "preferred_name": "Carlos"}
    create_memory(end_user_id, org_memory_config, org_memory_data)
    
    incompatible_schema = {
        "type": "object",
        "properties": {
            "customer_tier": {
                "type": "string",
                "enum": ["bronze", "silver", "gold", "platinum"],
                "description": "Customer loyalty tier",
            },
            "account_number": {
                "type": "string",
                "description": "Customer account number",
            },
        },
        "required": ["customer_tier"],
    }
    
    agent_id = "test_agent_incompatible"
    agent_memory_config = create_agent_memory_config(
        org_id, agent_id, enabled=True, memory_config=incompatible_schema
    )
    
    response = call_fetch_memories(end_user_id, org_id, agent_id)
    
    assert response.status_code == 200
    
    agent_memory = Memory.objects.filter(end_user_id=end_user_id, memory_config=agent_memory_config).first()
    assert agent_memory is not None, "Agent-specific memory should be created"
    assert agent_memory.memory_data == {}, "Memory data should be empty when schema is incompatible"


@pytest.mark.django_db
def test_agent_memory_config_disjoint_schema_loses_org_data(org_id, clean_memory_state):
    """
    Test that when agent-specific schema has completely different OPTIONAL fields,
    validation succeeds but org-level data is lost (fields don't match schema).
    
    This is the edge case where:
    - org_level_memory and org_level_memory.memory_data condition is TRUE
    - Pydantic validation SUCCEEDS (no required fields)
    - But the resulting memory_data has agent schema's structure with defaults,
      NOT the org-level data (which had different keys)
    """
    org_memory_config = create_org_memory_config(org_id, enabled=True)
    end_user_id = "test_user_disjoint"
    org_memory_data = {"preferred_language": "es", "preferred_name": "Carlos"}
    create_memory(end_user_id, org_memory_config, org_memory_data)
    
    # Schema with ONLY OPTIONAL fields that are completely different from org-level data
    disjoint_schema = {
        "type": "object",
        "properties": {
            "customer_tier": {
                "type": "string",
                "enum": ["bronze", "silver", "gold", "platinum"],
                "description": "Customer loyalty tier",
            },
            "account_number": {
                "type": "string",
                "description": "Customer account number",
            },
        },
        # No required fields - validation will succeed
    }
    
    agent_id = "test_agent_disjoint"
    agent_memory_config = create_agent_memory_config(
        org_id, agent_id, enabled=True, memory_config=disjoint_schema
    )
    
    response = call_fetch_memories(end_user_id, org_id, agent_id)
    
    assert response.status_code == 200
    
    agent_memory = Memory.objects.filter(end_user_id=end_user_id, memory_config=agent_memory_config).first()
    assert agent_memory is not None, "Agent-specific memory should be created"
    
    # Validation succeeds but org data is NOT present (different schema keys)
    # The result will be the base schema structure with defaults/nulls
    assert "preferred_language" not in agent_memory.memory_data, \
        "Org-level keys should NOT be in agent memory (not in agent schema)"
    assert "preferred_name" not in agent_memory.memory_data, \
        "Org-level keys should NOT be in agent memory (not in agent schema)"
    
    # The agent schema keys may be present with None/default values
    # This demonstrates the "silent data loss" scenario


@pytest.mark.django_db
def test_agent_memory_config_migrates_latest_template_memory(org_id, clean_memory_state):
    """
    Test that when an agent-specific memory config exists with agent_template_id,
    the latest memory from the same template is used for migration (not org-level).
    
    This simulates the scenario where:
    - Agent v1 has memory with data
    - Agent v2 (same template) is published
    - When fetching memory for v2, it should inherit data from v1
    """
    template_id = "template_memory_test_123"
    end_user_id = "test_user_template_migration"
    
    # Create memory config for agent v1 with template_id
    agent_v1_id = "agent_v1_123"
    agent_v1_config = create_agent_memory_config(
        org_id,
        agent_id=agent_v1_id,
        agent_template_id=template_id,
        enabled=True,
    )
    
    # Create memory for agent v1 with specific data
    v1_memory_data = {"preferred_language": "fr", "preferred_name": "Jean"}
    create_memory(end_user_id, agent_v1_config, v1_memory_data)
    
    # Also create org-level memory with different data (should NOT be used)
    org_memory_config = create_org_memory_config(org_id, enabled=True)
    org_memory_data = {"preferred_language": "de", "preferred_name": "Hans"}
    create_memory(end_user_id, org_memory_config, org_memory_data)
    
    # Create memory config for agent v2 with SAME template_id
    agent_v2_id = "agent_v2_456"
    agent_v2_config = create_agent_memory_config(
        org_id,
        agent_id=agent_v2_id,
        agent_template_id=template_id,
        enabled=True,
    )
    
    # Fetch memory for agent v2 - should migrate from v1 (same template), NOT from org
    response = call_fetch_memories(end_user_id, org_id, agent_v2_id)
    
    assert response.status_code == 200
    
    # Verify agent v2's memory has data from v1 (same template)
    agent_v2_memory = Memory.objects.filter(
        end_user_id=end_user_id,
        memory_config=agent_v2_config
    ).first()
    
    assert agent_v2_memory is not None, "Agent v2 memory should be created"
    assert agent_v2_memory.memory_data.get("preferred_language") == "fr", \
        "Should have v1's language (fr), not org's (de)"
    assert agent_v2_memory.memory_data.get("preferred_name") == "Jean", \
        "Should have v1's name (Jean), not org's (Hans)"


@pytest.mark.django_db
def test_disabled_agent_memory_config_does_not_fallback_to_org(org_id, clean_memory_state):
    """
    Test that when an agent-specific memory config exists but is DISABLED,
    fetch_memories returns None and does NOT fall back to org-level memory.
    
    This ensures that agent-level config takes priority over org-level config,
    even when agent config is disabled.
    """
    end_user_id = "test_user_disabled_agent"
    
    # Create ENABLED org-level config with memory data
    org_memory_config = create_org_memory_config(org_id, enabled=True)
    org_memory_data = {"preferred_language": "en", "preferred_name": "OrgUser"}
    create_memory(end_user_id, org_memory_config, org_memory_data)
    
    # Create DISABLED agent-specific config
    agent_id = "agent_disabled_test"
    create_agent_memory_config(org_id, agent_id, enabled=False)
    
    # Fetch memory for this agent
    response = call_fetch_memories(end_user_id, org_id, agent_id)
    
    assert response.status_code == 200
    response_data = json.loads(response.content)
    
    # Memory should be None - agent config takes priority, and it's disabled
    # Should NOT fall back to org-level memory
    assert response_data.get("memory") is None, \
        "Disabled agent config should return None, not fall back to org memory"
    assert response_data.get("memory_config") is None, \
        "Disabled agent config should return no memory_config"


@pytest.mark.django_db
def test_duplicated_agent_with_new_template_uses_org_memory(org_id, clean_memory_state):
    """
    Test that when an agent is duplicated (creating a NEW agent_template_id),
    since there's no existing memory for the new template, it falls back to org-level memory.
    
    This simulates the agent duplication scenario where:
    - Original agent has memory with data (template_A)
    - Agent is duplicated, creating a new template (template_B)
    - When fetching memory for duplicated agent, it should use org-level data
      (since no memory exists for template_B)
    """
    end_user_id = "test_user_duplicate"
    
    # Create original agent with template_A and memory
    original_template_id = "template_original_A"
    original_agent_id = "original_agent_123"
    original_agent_config = create_agent_memory_config(
        org_id,
        agent_id=original_agent_id,
        agent_template_id=original_template_id,
        enabled=True,
    )
    
    # Create memory for original agent (use valid enum values)
    original_memory_data = {"preferred_language": "ja", "preferred_name": "Yuki"}
    create_memory(end_user_id, original_agent_config, original_memory_data)
    
    # Create org-level memory with different data (use valid enum value pt-BR)
    org_memory_config = create_org_memory_config(org_id, enabled=True)
    org_memory_data = {"preferred_language": "pt-BR", "preferred_name": "Maria"}
    create_memory(end_user_id, org_memory_config, org_memory_data)
    
    # Simulate agent duplication: create new agent with NEW template_id
    duplicated_template_id = "template_duplicated_B"  # Different template!
    duplicated_agent_id = "duplicated_agent_456"
    duplicated_agent_config = create_agent_memory_config(
        org_id,
        agent_id=duplicated_agent_id,
        agent_template_id=duplicated_template_id,
        enabled=True,
    )
    
    # Fetch memory for duplicated agent
    # Should use org-level memory since no memory exists for template_B
    response = call_fetch_memories(end_user_id, org_id, duplicated_agent_id)
    
    assert response.status_code == 200
    
    # Verify duplicated agent's memory has data from ORG (not original agent)
    duplicated_memory = Memory.objects.filter(
        end_user_id=end_user_id,
        memory_config=duplicated_agent_config
    ).first()
    
    assert duplicated_memory is not None, "Duplicated agent memory should be created"
    assert duplicated_memory.memory_data.get("preferred_language") == "pt-BR", \
        "Should have org's language (pt-BR), not original's (ja)"
    assert duplicated_memory.memory_data.get("preferred_name") == "Maria", \
        "Should have org's name (Maria), not original's (Yuki)"
