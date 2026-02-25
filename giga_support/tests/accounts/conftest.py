"""Shared fixtures and helpers for accounts tests."""

import pytest
from accounts.models import MemoryConfig, Memory


# --- Fixtures ---

@pytest.fixture
def clean_memory_state(org_id):
    """Clean up all memory configs and memories for the org before each test."""
    MemoryConfig.objects.filter(org_id=org_id).delete()
    Memory.objects.all().delete()
    yield
    # Cleanup after test as well
    MemoryConfig.objects.filter(org_id=org_id).delete()
    Memory.objects.all().delete()


# --- Helper Functions ---

def create_memory_config(
    org_id: str,
    agent_id: str = None,
    agent_template_id: str = None,
    enabled: bool = True,
    memory_config: dict = None,
):
    """
    Create a memory config with optional custom schema.
    
    Args:
        org_id: Organization ID
        agent_id: Optional agent ID (None for org-level config)
        agent_template_id: Optional agent template ID for grouping versions
        enabled: Whether memory is enabled (default True)
        memory_config: Optional JSON schema for memory validation
    """
    kwargs = {
        "org_id": org_id,
        "agent_id": agent_id,
        "agent_template_id": agent_template_id,
        "enabled": enabled,
    }
    if memory_config:
        kwargs["memory_config"] = memory_config
    return MemoryConfig.objects.create(**kwargs)


def create_org_memory_config(org_id: str, enabled: bool = False, memory_config: dict = None):
    """Create an org-level memory config (agent_id=None)."""
    return create_memory_config(org_id, agent_id=None, enabled=enabled, memory_config=memory_config)


def create_agent_memory_config(
    org_id: str,
    agent_id: str,
    agent_template_id: str = None,
    enabled: bool = True,
    memory_config: dict = None,
):
    """Create an agent-specific memory config."""
    return create_memory_config(
        org_id,
        agent_id=agent_id,
        agent_template_id=agent_template_id,
        enabled=enabled,
        memory_config=memory_config,
    )


def create_memory(end_user_id: str, memory_config: MemoryConfig, memory_data: dict = None):
    """Create a memory object."""
    return Memory.objects.create(
        end_user_id=end_user_id,
        memory_config=memory_config,
        memory_data=memory_data or {},
    )
