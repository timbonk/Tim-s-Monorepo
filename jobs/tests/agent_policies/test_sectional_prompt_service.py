"""Tests for SectionalPromptService static_prompt functionality.

These tests verify that when DPI is enabled (enabled=True),
the service uses static prompts (no LLM rewriting) and concatenates policies directly.
"""

from unittest.mock import AsyncMock, patch

import pytest

from agent_policies.policy_models import (
    AgentPolicyType,
    AgentType,
    BlockNote,
    BlockNoteMarkdown,
    BlockNoteMarkdownType,
    LLMActionModel,
)
from agent_policies.prompts.voice_response_guidelines import VOICE_RESPONSE_SEPARATOR
from agent_policies.sectional_prompt_service import SectionalPromptService


@pytest.fixture
def sample_block_note():
    """Create a sample BlockNote for testing."""
    blocks = [
        BlockNoteMarkdown(
            type=BlockNoteMarkdownType.PARAGRAPH,
            content="This is a test policy section.",
        )
    ]
    return BlockNote(name="test_section", blocks=blocks)


@pytest.fixture
def sample_policy(sample_block_note):
    """Create a sample AgentPolicyType for testing."""
    return AgentPolicyType(
        id="test_policy",
        scenarios=[],
        supporting_docs=[],
        rules=sample_block_note,
        brand=sample_block_note,
        overrides=sample_block_note,
    )


@pytest.fixture
def sample_agent_actions():
    """Create sample agent actions for testing."""
    return [
        LLMActionModel(
            id="test_action_id",
            name="test_action",
            description="Test action",
            org_id="test_org",
            user_id="test_user",
            method="GET",
        ),
    ]


class TestGenerateSystemPromptConfig:
    """Tests for generate_system_prompt_config public method."""

    @pytest.mark.asyncio
    async def test_enabled_skips_llm_rewriting_for_base_prompt(self, sample_policy, sample_agent_actions):
        """When enabled=True, base prompt should contain original policy content without LLM rewriting."""
        with patch("agent_policies.sectional_prompt_service.LiteLLMClient") as mock_client:
            # Mock summary generation (still uses LLM even when enabled=True)
            mock_client.get_gemini_thinking_regular_response = AsyncMock(return_value="Test summary")
            
            result = await SectionalPromptService.generate_system_prompt_config(
                policy=sample_policy,
                agent_actions=sample_agent_actions,
                enabled=True,
            )
            
            assert result.enabled is True
            # Base prompt should contain original policy content (not LLM rewritten)
            assert "test_section" in result.base_prompt or "Test policy section" in result.base_prompt
            # Verify LLM was NOT called for base prompt (only for summaries if scenarios exist)
            # Since we have no scenarios, LLM should not be called at all
            assert mock_client.get_gemini_thinking_regular_response.call_count == 0

    @pytest.mark.asyncio
    async def test_disabled_uses_llm_rewriting_for_base_prompt(self, sample_policy, sample_agent_actions):
        """When enabled=False, base prompt should be LLM rewritten."""
        with patch("agent_policies.sectional_prompt_service.LiteLLMClient") as mock_client:
            mock_client.get_gemini_thinking_regular_response = AsyncMock(return_value="LLM rewritten base prompt")
            
            result = await SectionalPromptService.generate_system_prompt_config(
                policy=sample_policy,
                agent_actions=sample_agent_actions,
                enabled=False,
            )
            
            assert result.enabled is False
            # Verify LLM was called for base prompt
            assert mock_client.get_gemini_thinking_regular_response.call_count >= 1
            # Result should contain LLM rewritten content
            assert "LLM rewritten base prompt" in result.base_prompt

    @pytest.mark.asyncio
    async def test_enabled_skips_llm_rewriting_for_scenarios(self, sample_policy, sample_agent_actions):
        """When enabled=True, scenarios should be formatted directly without LLM rewriting."""
        # Add a scenario to the policy
        scenario = BlockNote(
            name="Refund Scenario",
            blocks=[
                BlockNoteMarkdown(
                    type=BlockNoteMarkdownType.PARAGRAPH,
                    content="Handle refund requests carefully.",
                )
            ],
        )
        sample_policy.scenarios = [scenario]
        
        with patch("agent_policies.sectional_prompt_service.LiteLLMClient") as mock_client:
            # Mock summary generation (still uses LLM)
            mock_client.get_gemini_thinking_regular_response = AsyncMock(return_value="Handle refunds")
            
            result = await SectionalPromptService.generate_system_prompt_config(
                policy=sample_policy,
                agent_actions=sample_agent_actions,
                enabled=True,
            )
            
            assert len(result.scenarios) == 1
            scenario_result = result.scenarios[0]
            assert scenario_result.name == "Refund Scenario"
            # Scenario prompt should be directly formatted (no LLM rewriting)
            assert scenario_result.scenario_prompt == f"# Scenario: Refund Scenario\n\n{scenario.markdown}"
            # Summary should still be generated (uses LLM - only 1 call for summary)
            assert mock_client.get_gemini_thinking_regular_response.call_count == 1
            assert "refund" in scenario_result.summary.lower()

    @pytest.mark.asyncio
    async def test_disabled_uses_llm_rewriting_for_scenarios(self, sample_policy, sample_agent_actions):
        """When enabled=False, scenarios should be LLM rewritten."""
        # Add a scenario to the policy
        scenario = BlockNote(
            name="Refund Scenario",
            blocks=[
                BlockNoteMarkdown(
                    type=BlockNoteMarkdownType.PARAGRAPH,
                    content="Handle refund requests carefully.",
                )
            ],
        )
        sample_policy.scenarios = [scenario]
        
        with patch("agent_policies.sectional_prompt_service.LiteLLMClient") as mock_client:
            # Mock LLM calls based on pipeline metadata (concurrent execution safe)
            def llm_response_by_pipeline(messages, **kwargs):
                metadata = kwargs.get("metadata", {})
                pipeline = metadata.get("pipeline", "")
                
                if pipeline == "sectional_base_prompt_build":
                    return "LLM rewritten base prompt"
                elif pipeline == "scenario_summary_build":
                    return "Handle refunds"
                elif pipeline == "scenario_chunk_format":
                    return "# Scenario: Refund Scenario\n\nLLM rewritten scenario"
                return "fallback"
            
            mock_client.get_gemini_thinking_regular_response = AsyncMock(side_effect=llm_response_by_pipeline)
            
            result = await SectionalPromptService.generate_system_prompt_config(
                policy=sample_policy,
                agent_actions=sample_agent_actions,
                enabled=False,
            )
            
            assert len(result.scenarios) == 1
            scenario_result = result.scenarios[0]
            # Verify LLM was called 3 times: base prompt + summary + scenario formatting
            assert mock_client.get_gemini_thinking_regular_response.call_count == 3
            # Result should contain LLM rewritten scenario
            assert "LLM rewritten scenario" in scenario_result.scenario_prompt

    @pytest.mark.asyncio
    async def test_voice_guidelines_appended_when_enabled(self, sample_policy, sample_agent_actions):
        """When enabled=True and agent_type is VOICE, voice guidelines should be appended."""
        org_name = "TestOrg"
        
        with patch("agent_policies.sectional_prompt_service.LiteLLMClient") as mock_client:
            mock_client.get_gemini_thinking_regular_response = AsyncMock(return_value="Test summary")
            
            result = await SectionalPromptService.generate_system_prompt_config(
                policy=sample_policy,
                agent_actions=sample_agent_actions,
                agent_type=AgentType.VOICE,
                org_name=org_name,
                enabled=True,
            )
            
            # Voice guidelines should be appended to base prompt
            assert VOICE_RESPONSE_SEPARATOR in result.base_prompt
            assert org_name in result.base_prompt

    @pytest.mark.asyncio
    async def test_voice_guidelines_appended_when_disabled(self, sample_policy, sample_agent_actions):
        """When enabled=False and agent_type is VOICE, voice guidelines should still be appended after LLM."""
        org_name = "TestOrg"
        
        with patch("agent_policies.sectional_prompt_service.LiteLLMClient") as mock_client:
            mock_client.get_gemini_thinking_regular_response = AsyncMock(return_value="LLM rewritten base prompt")
            
            result = await SectionalPromptService.generate_system_prompt_config(
                policy=sample_policy,
                agent_actions=sample_agent_actions,
                agent_type=AgentType.VOICE,
                org_name=org_name,
                enabled=False,
            )
            
            # Voice guidelines should be appended after LLM rewriting
            assert VOICE_RESPONSE_SEPARATOR in result.base_prompt
            assert org_name in result.base_prompt
            assert "LLM rewritten base prompt" in result.base_prompt
