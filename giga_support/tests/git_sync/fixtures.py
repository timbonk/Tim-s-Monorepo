"""
Test data factories for git sync import tests.

These factories create dict structures that match the expected format for
importing into the Django database via import_service functions.
"""

import uuid
from typing import Any, Dict, List, Optional

from tests.git_sync.fixture_defaults import FIXTURE_DEFAULTS


# =============================================================================
# Factory Functions
# =============================================================================

def make_agent_data(
    template_id: str,
    *,
    org_id: str = FIXTURE_DEFAULTS.ORG_ID,
    team_id: str = FIXTURE_DEFAULTS.TEAM_ID,
    name: str = FIXTURE_DEFAULTS.AGENT_NAME,
    git_name: str = FIXTURE_DEFAULTS.AGENT_GIT_NAME,
    description: str = FIXTURE_DEFAULTS.AGENT_DESCRIPTION,
    agent_type: str = FIXTURE_DEFAULTS.AGENT_TYPE,
    llm_model: str = FIXTURE_DEFAULTS.LLM_MODEL,
    initialization_code: str = "",
    preprocessing_code: str = "",
    postprocessing_code: str = "",
    post_conversation_code: str = "",
    code_blocks: Optional[List[Dict]] = None,
    policies: Optional[Dict] = None,
    shared_policies: Optional[List[Dict]] = None,
    shared_code: Optional[List[Dict]] = None,
    actions: Optional[List[Dict]] = None,
    **extra_fields,
) -> Dict[str, Any]:
    """
    Create agent data dict for import testing.

    Args:
        template_id: Agent template ID (required)
        org_id: Organization ID
        team_id: Team ID
        name: Agent name
        git_name: Git-safe identifier (kebab-case)
        description: Agent description
        agent_type: One of CHAT, VOICE, REASONING, MULTI_MODAL
        llm_model: LLM model identifier
        initialization_code: Python code for initialization
        preprocessing_code: Python code for preprocessing
        postprocessing_code: Python code for postprocessing
        post_conversation_code: Python code for post-conversation
        code_blocks: List of executable code block dicts
        policies: Dict with rules, brand, overrides, supporting_docs, scenarios, etc.
        shared_policies: List of shared policy attachment dicts
        shared_code: List of shared code attachment dicts
        actions: List of action attachment dicts
        **extra_fields: Additional fields to include (e.g., rag_config, guardrails)

    Returns:
        Dict ready for import_agent_data()
    """
    data = {
        # Required fields
        "agent_template_id": template_id,
        "name": name,
        "git_name": git_name,
        "agent_type": agent_type,
        "llm": {"model": llm_model},
        # Optional metadata
        "description": description,
        # Code content
        "initialization_code": initialization_code,
        "preprocessing_code": preprocessing_code,
        "postprocessing_code": postprocessing_code,
        "post_conversation_code": post_conversation_code,
        "code_blocks": code_blocks or [],
        # Policies
        "policies": policies or {},
        # Attachments
        "shared_policies": shared_policies or [],
        "shared_code": shared_code or [],
        "actions": actions or [],
    }
    # Add any extra fields
    data.update(extra_fields)
    return data


def make_shared_code_data(
    template_id: str = "",
    *,
    name: str = FIXTURE_DEFAULTS.CODE_NAME,
    git_name: str = FIXTURE_DEFAULTS.CODE_GIT_NAME,
    description: str = FIXTURE_DEFAULTS.CODE_DESCRIPTION,
    kind: str = FIXTURE_DEFAULTS.CODE_KIND,
    code: str = FIXTURE_DEFAULTS.CODE_CONTENT,
    input_schema: Optional[Dict] = None,
    commit_message: str = "Initial version",
) -> Dict[str, Any]:
    """
    Create shared code data dict for import testing.

    Args:
        template_id: Shared code template ID (optional, resolved by git_name)
        name: Display name
        git_name: Git-safe identifier (kebab-case)
        description: Description text
        kind: Code kind (e.g., "executable")
        code: Python code content
        input_schema: JSON schema for inputs
        commit_message: Version commit message

    Returns:
        Dict ready for SharedCodeImporter.import_resource()
    """
    data = {
        "name": name,
        "git_name": git_name,
        "description": description,
        "kind": kind,
        "version": 0.1,
        "code": code,
        "input_schema": input_schema or FIXTURE_DEFAULTS.CODE_INPUT_SCHEMA.copy(),
        "commit_message": commit_message,
    }
    if template_id:
        data["template_id"] = template_id
    return data


def make_shared_policy_data(
    template_id: Optional[str] = None,
    *,
    name: str = FIXTURE_DEFAULTS.POLICY_NAME,
    git_name: str = FIXTURE_DEFAULTS.POLICY_GIT_NAME,
    description: str = FIXTURE_DEFAULTS.POLICY_DESCRIPTION,
    policy_type: str = FIXTURE_DEFAULTS.POLICY_TYPE,
    blocks_snapshot: Optional[Dict] = None,
) -> Dict[str, Any]:
    """
    Create shared policy data dict for import testing.

    Args:
        template_id: Policy template UUID (auto-generated if not provided)
        name: Display name
        git_name: Git-safe identifier (kebab-case)
        description: Description text
        policy_type: One of SCENARIO, RULES, etc.
        blocks_snapshot: Policy block data

    Returns:
        Dict ready for import_shared_policy_data()
    """
    return {
        "template_id": template_id or str(uuid.uuid4()),
        "name": name,
        "git_name": git_name,
        "description": description,
        "policy_type": policy_type,
        "version": 1.0,
        "blocks_snapshot": blocks_snapshot or FIXTURE_DEFAULTS.BLOCKS_SNAPSHOT.copy(),
    }


def make_action_data(
    *,
    name: str = FIXTURE_DEFAULTS.ACTION_NAME,
    description: str = FIXTURE_DEFAULTS.ACTION_DESCRIPTION,
    method: str = FIXTURE_DEFAULTS.ACTION_METHOD,
    url: str = FIXTURE_DEFAULTS.ACTION_URL,
    headers: Optional[List[Dict]] = None,
    input_schema: Optional[Dict] = None,
) -> Dict[str, Any]:
    """
    Create action data dict for import testing.

    Actions are identified by name only (not ID). The ID is auto-generated
    during import.

    Args:
        name: Display name (used as identifier)
        description: Description text
        method: HTTP method (GET, POST, etc.)
        url: API endpoint URL
        headers: List of header dicts
        input_schema: JSON schema for inputs

    Returns:
        Dict ready for import_action_data()
    """
    return {
        "name": name,
        "description": description,
        "method": method,
        "url": url,
        "headers": headers or [h.copy() for h in FIXTURE_DEFAULTS.ACTION_HEADERS],
        "input_schema": input_schema or FIXTURE_DEFAULTS.ACTION_INPUT_SCHEMA.copy(),
    }


def make_test_case_data(
    *,
    name: str = "Test Customer Greeting",
    git_name: str = "",
    description: str = "Tests that the agent properly greets customers",
    user_scenario_guide: str = "Pretend to be a customer seeking help with an order",
    when_to_fail: Optional[List[str]] = None,
    max_steps: int = 20,
    simulations_per_run: int = 3,
    tags: Optional[List[str]] = None,
    metadata: Optional[Dict] = None,
    sample_conversation: Optional[List[Dict]] = None,
) -> Dict[str, Any]:
    """
    Create test case data dict for import testing.

    Note: Assignments are managed in UI only, not synced via git.

    Args:
        name: Test case name
        git_name: Git-friendly identifier (used for lookup, auto-generated if empty)
        description: What this test validates
        user_scenario_guide: Instructions for the simulated user
        when_to_fail: List of failure conditions
        max_steps: Maximum conversation turns
        simulations_per_run: Number of simulations per test run
        tags: List of tags for categorization
        metadata: Additional metadata
        sample_conversation: Example conversation messages

    Returns:
        Dict ready for import_test_case_data()
    """
    return {
        "name": name,
        "git_name": git_name,
        "description": description,
        "user_scenario_guide": user_scenario_guide,
        "when_to_fail": when_to_fail or [],
        "max_steps": max_steps,
        "simulations_per_run": simulations_per_run,
        "tags": tags or ["regression"],
        "metadata": metadata or {},
        "sample_conversation": sample_conversation or [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi! How can I help you today?"},
        ],
    }


def make_import_data(
    *,
    agents: Optional[List[Dict]] = None,
    shared_policies: Optional[List[Dict]] = None,
    shared_code: Optional[List[Dict]] = None,
    actions: Optional[List[Dict]] = None,
    test_cases: Optional[List[Dict]] = None,
) -> Dict[str, Any]:
    """
    Create full import data structure.

    Args:
        agents: List of agent data dicts
        shared_policies: List of shared policy data dicts
        shared_code: List of shared code data dicts
        actions: List of action data dicts
        test_cases: List of test case data dicts

    Returns:
        Dict ready for import_team_data()
    """
    return {
        "agents": agents or [],
        "shared_policies": shared_policies or [],
        "shared_code": shared_code or [],
        "actions": actions or [],
        "test_cases": test_cases or [],
    }
