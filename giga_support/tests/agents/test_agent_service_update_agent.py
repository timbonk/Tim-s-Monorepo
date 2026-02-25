"""Tests for AgentService.update_agent.

Validates draft/sandbox updates with template field propagation and guardrails.
"""

import pytest
from unittest.mock import patch
from agents.models import Agent
from agents.services import AgentService
from agents.types.base_types import AgentType


# =============================================================================
# Tests for validate_agent_for_deployment security check skipping (ENG-4739)
# =============================================================================


@pytest.mark.django_db
@patch('agents.services._is_code_block_cached', return_value=(False, None))
@patch('agents.services._verify_code_security_with_llm')
@patch('agents.services._verify_code_structure_with_llm')
def test_validate_agent_for_deployment_skips_security_checks_when_flag_is_true(
    mock_structure_llm,
    mock_security_llm,
    mock_cache,
    make_template,
    make_agent,
    org_id,
):
    """Test that LLM security checks are skipped when skip_llm_security_checks=True."""
    # Setup: create agent with initialization code
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    agent = make_agent(tpl, version=None, initialization_code="print('hello')")

    # Mock validations to return None (pass)
    mock_structure_llm.return_value = None
    mock_security_llm.return_value = None

    # Execute: validate with skip_llm_security_checks=True
    AgentService.validate_agent_for_deployment(agent, skip_llm_security_checks=True)

    # Assert: security LLM was NOT called
    mock_security_llm.assert_not_called()

    # Assert: structure validation WAS called (we don't skip structure checks)
    mock_structure_llm.assert_called()


@pytest.mark.django_db
@patch('agents.services._is_code_block_cached', return_value=(False, None))
@patch('agents.services._verify_code_security_with_llm')
@patch('agents.services._verify_code_structure_with_llm')
def test_validate_agent_for_deployment_runs_security_checks_when_flag_is_false(
    mock_structure_llm,
    mock_security_llm,
    mock_cache,
    make_template,
    make_agent,
    org_id,
):
    """Test that LLM security checks run when skip_llm_security_checks=False (default)."""
    # Setup: create agent with initialization code
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    agent = make_agent(tpl, version=None, initialization_code="print('hello')")

    # Mock both validations to return None (pass)
    mock_structure_llm.return_value = None
    mock_security_llm.return_value = None

    # Execute: validate with skip_llm_security_checks=False (default)
    AgentService.validate_agent_for_deployment(agent, skip_llm_security_checks=False)

    # Assert: security LLM WAS called
    mock_security_llm.assert_called()


@pytest.mark.django_db
def test_validate_agent_for_deployment_still_runs_ast_validation_when_security_skipped(
    make_template,
    make_agent,
    org_id,
):
    """Test that AST syntax validation still runs even when security checks are skipped."""
    from rest_framework.exceptions import ValidationError

    # Setup: create agent with INVALID syntax
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    agent = make_agent(tpl, version=None, initialization_code="def invalid syntax(:")

    # Execute & Assert: should raise ValidationError due to syntax error
    # even though skip_llm_security_checks=True
    with pytest.raises(ValidationError) as exc_info:
        AgentService.validate_agent_for_deployment(agent, skip_llm_security_checks=True)

    # Verify it's a syntax error - check detail which can be dict or list
    error_detail = exc_info.value.detail
    error_str = str(error_detail)
    assert "SyntaxError" in error_str, f"Expected 'SyntaxError' in error detail: {error_detail}"


@pytest.mark.django_db
@patch('clients.jobs.jobs_client.update_policy')
@patch('agents.services.AgentService.validate_agent_for_deployment')
def test_update_agent_passes_sandbox_executor_flag_to_validation(
    mock_validate,
    mock_update_policy,
    make_template,
    make_agent,
    org_id,
):
    """Test that update_agent passes use_sandbox_executor to validate_agent_for_deployment."""
    mock_update_policy.return_value = {"job_id": "job-123"}

    # Setup: create agent with sandbox executor enabled
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    agent = make_agent(tpl, version=None, use_sandbox_executor=True)

    # Prepare minimal update data with is_auto_save=False to trigger validation
    update_data = {
        "is_auto_save": False,
        "policies": {
            "id": str(agent.id),
            "has_policy_changes": False,
            "scenarios": [],
            "supporting_docs": [],
            "rules": {"name": "Rules", "blocks": []},
            "brand": {"name": "Brand", "blocks": []},
            "overrides": {"name": "Overrides", "blocks": []},
        },
    }

    # Execute
    AgentService.update_agent(
        agent_id=str(agent.id),
        org_id=org_id,
        last_edited_by_id="editor123",
        last_edited_by_name="Test Editor",
        data=update_data,
        org_name="Test Org"
    )

    # Assert: validate_agent_for_deployment was called with skip_llm_security_checks=True
    mock_validate.assert_called_once()
    call_kwargs = mock_validate.call_args
    # Check the skip_llm_security_checks argument
    assert call_kwargs[1].get('skip_llm_security_checks') is True


@pytest.mark.django_db
@patch('clients.jobs.jobs_client.update_policy')
@patch('agents.services.AgentService.validate_agent_for_deployment')
def test_update_agent_uses_effective_sandbox_value_from_data(
    mock_validate,
    mock_update_policy,
    make_template,
    make_agent,
    org_id,
):
    """Test that update_agent uses sandbox value from update data, not stale DB value.

    This prevents a security bypass where an attacker could submit malicious code
    along with use_sandbox_executor=False. The validation should use the NEW value
    (False) and run security checks, not the OLD value (True) from the database.
    """
    mock_update_policy.return_value = {"job_id": "job-123"}

    # Setup: create agent with sandbox executor ENABLED in database
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    agent = make_agent(tpl, version=None, use_sandbox_executor=True)

    # Prepare update data that DISABLES sandbox executor
    update_data = {
        "is_auto_save": False,
        "use_sandbox_executor": False,  # Disabling sandbox in the update
        "policies": {
            "id": str(agent.id),
            "has_policy_changes": False,
            "scenarios": [],
            "supporting_docs": [],
            "rules": {"name": "Rules", "blocks": []},
            "brand": {"name": "Brand", "blocks": []},
            "overrides": {"name": "Overrides", "blocks": []},
        },
    }

    # Execute
    AgentService.update_agent(
        agent_id=str(agent.id),
        org_id=org_id,
        last_edited_by_id="editor123",
        last_edited_by_name="Test Editor",
        data=update_data,
        org_name="Test Org"
    )

    # Assert: validate_agent_for_deployment was called with skip_llm_security_checks=False
    # because the update data sets use_sandbox_executor=False
    mock_validate.assert_called_once()
    call_kwargs = mock_validate.call_args
    assert call_kwargs[1].get('skip_llm_security_checks') is False


@pytest.mark.django_db
@patch('clients.jobs.jobs_client.update_policy')
def test_update_agent_draft_with_template_fields(
    mock_update_policy,
    make_template,
    make_agent,
    attach_actions,
    make_action,
    org_id,
    user_id
):
    """Test updating draft agent with template-level fields and comprehensive data."""
    # Mock the policy update job
    mock_update_policy.return_value = {"job_id": "job-123"}
    
    # Setup: Template with draft agent
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    
    # Create draft agent
    draft = make_agent(tpl, version=None)
    
    # Attach initial actions to the draft (these will be replaced by update)
    initial_action_ids = attach_actions(draft, [
        ("old_action_1", True),
        ("old_action_2", False),
        ("old_action_3", True)
    ])
    
    # The update_agent call will create new AgentAction relationships
    team = tpl.team
    new_action_1 = make_action(
        team=team,
        name="check_order",
        description="Check order status",
        org_id=org_id,
        user_id=user_id,
        method="GET",
    )
    new_action_2 = make_action(
        team=team,
        name="cancel_order",
        description="Cancel an order",
        org_id=org_id,
        user_id=user_id,
        method="POST",
    )
    
    # Prepare comprehensive update data
    update_data = {
        # Meta fields (will be stripped)
        "is_auto_save": True,
        "system_prompt": "This will be ignored",
        
        # Agent-level fields
        "min_delay_after_user": 2,
        
        # Policies (must include id and has_policy_changes)
        "policies": {
            "id": str(draft.id),
            "has_policy_changes": False,
            "scenarios": [
                {
                    "name": "Greeting Scenario",
                    "blocks": [
                        {
                            "id": "block1",
                            "type": "paragraph",
                            "content": "When user greets, respond warmly"
                        }
                    ]
                }
            ],
            "supporting_docs": [],
            "rules": {
                "name": "Rules",
                "blocks": []
            },
            "brand": {
                "name": "Brand",
                "blocks": []
            },
            "overrides": {
                "name": "Overrides",
                "blocks": []
            }
        },
        
        # Actions (replace old actions with new ones)
        "actions": [
            {
                "id": str(new_action_1.id),
                "is_available_to_llm": True
            },
            {
                "id": str(new_action_2.id),
                "is_available_to_llm": False
            }
        ],
        
        # Config fields
        "close_ticket_config": {
            "enabled": True,
            "instructions": "Thank you for calling",
            "close_reasons": [
                {
                    "name": "issue_resolved",
                    "description": "Customer issue has been resolved"
                },
                {
                    "name": "customer_satisfied",
                    "description": "Customer is satisfied with the service"
                }
            ]
        },
        "human_transfer_config": {
            "enabled": True,
            "instructions": "Transferring you to a human agent",
            "transfer_reasons": [
                {
                    "name": "technical_issue",
                    "description": "Customer needs technical support",
                    "phone_number": "+15551234567"
                },
                {
                    "name": "billing_question",
                    "description": "Customer has billing inquiry",
                    "phone_number": "+15559876543"
                }
            ],
            "enable_ivr_input": False,
            "transfer_summary_instructions": "Provide summary to agent"
        },
    }
    
    # Execute
    result = AgentService.update_agent(
        agent_id=str(draft.id),
        org_id=org_id,
        last_edited_by_id="editor123",
        last_edited_by_name="Test Editor",
        data=update_data,
        org_name="Test Org"
    )
    
    # Verify result
    assert "id" in result
    
    # Refresh objects
    draft.refresh_from_db()
    tpl.refresh_from_db()
    
    # Assert: Agent fields updated
    assert draft.min_delay_after_user == 2
    
    # Assert: Policies updated
    assert len(draft.policies.scenarios) == 1
    assert draft.policies.scenarios[0]["name"] == "Greeting Scenario"
    
    # Assert: Actions replaced (old actions deleted, new actions attached)
    agent_actions = list(draft.agent_actions.all())
    assert len(agent_actions) == 2
    
    # Verify old actions are gone
    action_map = {aa.action.id: aa.is_available_to_llm for aa in agent_actions}
    assert action_map[new_action_1.id] is True
    assert action_map[new_action_2.id] is False
    
    # Assert: Transfer config updated
    assert draft.human_transfer_config["enabled"] is True
    assert len(draft.human_transfer_config["transfer_reasons"]) == 2
    assert draft.human_transfer_config["transfer_reasons"][0]["name"] == "technical_issue"
    assert draft.human_transfer_config["transfer_reasons"][0]["phone_number"] == "+15551234567"
    
    # Assert: Close ticket config updated
    assert draft.close_ticket_config["enabled"] is True
    assert len(draft.close_ticket_config["close_reasons"]) == 2
    assert draft.close_ticket_config["close_reasons"][0]["name"] == "issue_resolved"
    
    # Assert: User logs updated
    assert draft.last_edited_by_id == "editor123"
    assert draft.last_edited_by_name == "Test Editor"


@pytest.mark.django_db
def test_update_agent_version_level_configs(
    make_template,
    make_agent,
    org_id,
):
    """Test updating version-level configs (boosted_words, recording_config, session_analysis_config).
    
    These configs were moved from AgentTemplate to Agent model to allow per-version configuration.
    """
    # Setup: Template with draft agent (version=None is draft, only drafts/sandboxes can be updated)
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    agent = make_agent(tpl, version=None)
    
    # Store original values
    original_boosted_words = agent.boosted_words
    original_recording_config = agent.recording_config
    original_session_analysis_config = agent.session_analysis_config
    
    # Prepare update data with version-level configs
    update_data = {
        "boosted_words": ["priority", "urgent", "important"],
        "recording_config": {
            "record_audio": True,
            "save_chat_history": True,
            "redact_pii": False
        },
        "session_analysis_config": {
            "sentiment_categories": {
                "very_happy": "Customer is very satisfied",
                "happy": "Customer is satisfied",
                "neutral": "Customer is neutral",
                "unhappy": "Customer is unhappy"
            }
        },
        # Required policies structure (update_agent always validates policies)
        "policies": {
            "id": str(agent.id),
            "has_policy_changes": False,
            "scenarios": [],
            "supporting_docs": [],
            "rules": {"name": "Rules", "blocks": []},
            "brand": {"name": "Brand", "blocks": []},
            "overrides": {"name": "Overrides", "blocks": []},
        },
    }
    
    # Execute
    result = AgentService.update_agent(
        agent_id=str(agent.id),
        org_id=org_id,
        last_edited_by_id="editor123",
        last_edited_by_name="Test Editor",
        data=update_data,
        org_name="Test Org"
    )
    
    # Verify result
    assert "id" in result
    
    # Refresh agent
    agent.refresh_from_db()
    
    # Assert: boosted_words updated
    assert agent.boosted_words == ["priority", "urgent", "important"]
    assert agent.boosted_words != original_boosted_words
    
    # Assert: recording_config updated
    assert agent.recording_config["record_audio"] is True
    assert agent.recording_config["save_chat_history"] is True
    assert agent.recording_config["redact_pii"] is False
    
    # Assert: session_analysis_config updated (merged with defaults)
    assert "sentiment_categories" in agent.session_analysis_config
    assert agent.session_analysis_config["sentiment_categories"]["very_happy"] == "Customer is very satisfied"
    assert agent.session_analysis_config["sentiment_categories"]["happy"] == "Customer is satisfied"
    assert agent.session_analysis_config["sentiment_categories"]["neutral"] == "Customer is neutral"
    assert agent.session_analysis_config["sentiment_categories"]["unhappy"] == "Customer is unhappy"

