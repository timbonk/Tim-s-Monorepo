"""
Unit tests for reasoning effort mapping utility.

Tests map_reasoning_effort_to_litellm() function to ensure correct mapping
from internal ReasoningEffort enum to provider-specific LiteLLMReasoningEffort values.

Also tests apply_reasoning_effort_to_completion_params() helper function.
"""

from shared.enums.reasoning import ReasoningEffort
from shared.enums.litellm_reasoning import LiteLLMReasoningEffort
from shared.enums import Models
from shared.utils.reasoning_utils import map_reasoning_effort_to_litellm, apply_reasoning_effort_to_completion_params


class TestMapReasoningEffortToLiteLLM:
    """Test cases for map_reasoning_effort_to_litellm function."""
    
    # OpenAI tests
    def test_map_reasoning_effort_openai_none_to_none(self):
        """Verify OpenAI NONE → LiteLLM NONE for models that support it."""
        result = map_reasoning_effort_to_litellm(ReasoningEffort.NONE, Models.GPT_5_1)
        assert result == LiteLLMReasoningEffort.NONE
    
    def test_map_reasoning_effort_openai_gpt_5_none_to_minimal(self):
        """Verify OpenAI GPT_5 NONE → LiteLLM MINIMAL (gpt-5 doesn't support NONE)."""
        result = map_reasoning_effort_to_litellm(ReasoningEffort.NONE, Models.GPT_5)
        assert result == LiteLLMReasoningEffort.MINIMAL
    
    def test_map_reasoning_effort_openai_gpt_5_mini_none_to_minimal(self):
        """Verify OpenAI GPT_5_MINI NONE → LiteLLM MINIMAL (gpt-5-mini doesn't support NONE)."""
        result = map_reasoning_effort_to_litellm(ReasoningEffort.NONE, Models.GPT_5_MINI)
        assert result == LiteLLMReasoningEffort.MINIMAL
    
    def test_map_reasoning_effort_openai_minimal_to_low(self):
        """Verify OpenAI MINIMAL → LiteLLM LOW."""
        result = map_reasoning_effort_to_litellm(ReasoningEffort.MINIMAL, Models.GPT_5)
        assert result == LiteLLMReasoningEffort.LOW
    
    def test_map_reasoning_effort_openai_medium_to_medium(self):
        """Verify OpenAI MEDIUM → LiteLLM MEDIUM."""
        result = map_reasoning_effort_to_litellm(ReasoningEffort.MEDIUM, Models.GPT_5)
        assert result == LiteLLMReasoningEffort.MEDIUM
    
    def test_map_reasoning_effort_openai_high_to_high(self):
        """Verify OpenAI HIGH → LiteLLM HIGH."""
        result = map_reasoning_effort_to_litellm(ReasoningEffort.HIGH, Models.GPT_5)
        assert result == LiteLLMReasoningEffort.HIGH
    
    def test_map_reasoning_effort_openai_gpt_5_1(self):
        """Verify OpenAI GPT_5_1 model works correctly."""
        result = map_reasoning_effort_to_litellm(ReasoningEffort.MEDIUM, Models.GPT_5_1)
        assert result == LiteLLMReasoningEffort.MEDIUM
    
    # Gemini tests
    def test_map_reasoning_effort_gemini_2_5_pro_none_to_low(self):
        """Verify Gemini 2.5 Pro NONE → LiteLLM LOW (doesn't support disable)."""
        result = map_reasoning_effort_to_litellm(ReasoningEffort.NONE, Models.GEMINI_2_5_PRO)
        assert result == LiteLLMReasoningEffort.LOW
    
    def test_map_reasoning_effort_gemini_2_5_flash_none_to_disable(self):
        """Verify Gemini 2.5 Flash NONE → LiteLLM DISABLE."""
        result = map_reasoning_effort_to_litellm(ReasoningEffort.NONE, Models.GEMINI_2_5_FLASH)
        assert result == LiteLLMReasoningEffort.DISABLE
    
    def test_map_reasoning_effort_gemini_minimal_to_low(self):
        """Verify Gemini MINIMAL → LiteLLM LOW."""
        result = map_reasoning_effort_to_litellm(ReasoningEffort.MINIMAL, Models.GEMINI_2_5_PRO)
        assert result == LiteLLMReasoningEffort.LOW
    
    def test_map_reasoning_effort_gemini_medium_to_medium(self):
        """Verify Gemini MEDIUM → LiteLLM MEDIUM."""
        result = map_reasoning_effort_to_litellm(ReasoningEffort.MEDIUM, Models.GEMINI_2_5_PRO)
        assert result == LiteLLMReasoningEffort.MEDIUM
    
    def test_map_reasoning_effort_gemini_high_to_high(self):
        """Verify Gemini HIGH → LiteLLM HIGH."""
        result = map_reasoning_effort_to_litellm(ReasoningEffort.HIGH, Models.GEMINI_2_5_PRO)
        assert result == LiteLLMReasoningEffort.HIGH
    
    # Anthropic tests
    def test_map_reasoning_effort_anthropic_none_returns_none(self):
        """Verify Anthropic NONE → None (not supported)."""
        result = map_reasoning_effort_to_litellm(ReasoningEffort.NONE, Models.CLAUDE_4_5_SONNET)
        assert result is None
    
    def test_map_reasoning_effort_anthropic_minimal_to_low(self):
        """Verify Anthropic MINIMAL → LiteLLM LOW."""
        result = map_reasoning_effort_to_litellm(ReasoningEffort.MINIMAL, Models.CLAUDE_4_5_SONNET)
        assert result == LiteLLMReasoningEffort.LOW
    
    def test_map_reasoning_effort_anthropic_medium_to_medium(self):
        """Verify Anthropic MEDIUM → LiteLLM MEDIUM."""
        result = map_reasoning_effort_to_litellm(ReasoningEffort.MEDIUM, Models.CLAUDE_4_5_SONNET)
        assert result == LiteLLMReasoningEffort.MEDIUM
    
    def test_map_reasoning_effort_anthropic_high_to_high(self):
        """Verify Anthropic HIGH → LiteLLM HIGH."""
        result = map_reasoning_effort_to_litellm(ReasoningEffort.HIGH, Models.CLAUDE_4_5_SONNET)
        assert result == LiteLLMReasoningEffort.HIGH
    
    def test_map_reasoning_effort_anthropic_claude_4_5_sonnet(self):
        """Verify Anthropic CLAUDE_4_5_SONNET model works correctly."""
        result = map_reasoning_effort_to_litellm(ReasoningEffort.MEDIUM, Models.CLAUDE_4_5_SONNET)
        assert result == LiteLLMReasoningEffort.MEDIUM


class TestApplyReasoningEffortToCompletionParams:
    """Test cases for apply_reasoning_effort_to_completion_params helper function."""
    
    def test_apply_reasoning_effort_sets_params_for_openai(self):
        """Verify helper sets reasoning_effort, temperature, and allowed_openai_params for OpenAI."""
        completion_params = {"temperature": 0.0}
        apply_reasoning_effort_to_completion_params(
            completion_params=completion_params,
            reasoning_effort=ReasoningEffort.HIGH,
            model=Models.GPT_5
        )
        
        assert completion_params["reasoning_effort"] == "high"
        assert completion_params["temperature"] == 1.0
        assert completion_params["allowed_openai_params"] == ["reasoning_effort"]
    
    def test_apply_reasoning_effort_sets_params_for_gemini(self):
        """Verify helper sets reasoning_effort and temperature but not allowed_openai_params for Gemini."""
        completion_params = {"temperature": 0.0}
        apply_reasoning_effort_to_completion_params(
            completion_params=completion_params,
            reasoning_effort=ReasoningEffort.MEDIUM,
            model=Models.GEMINI_2_5_PRO
        )
        
        assert completion_params["reasoning_effort"] == "medium"
        assert completion_params["temperature"] == 1.0
        assert "allowed_openai_params" not in completion_params
    
    def test_apply_reasoning_effort_sets_params_for_anthropic(self):
        """Verify helper sets reasoning_effort and temperature but not allowed_openai_params for Anthropic."""
        completion_params = {"temperature": 0.0}
        apply_reasoning_effort_to_completion_params(
            completion_params=completion_params,
            reasoning_effort=ReasoningEffort.HIGH,
            model=Models.CLAUDE_4_5_SONNET
        )
        
        assert completion_params["reasoning_effort"] == "high"
        assert completion_params["temperature"] == 1.0
        assert "allowed_openai_params" not in completion_params
    
    def test_apply_reasoning_effort_does_nothing_when_none_provided(self):
        """Verify helper does nothing when reasoning_effort is None."""
        completion_params = {"temperature": 0.0}
        apply_reasoning_effort_to_completion_params(
            completion_params=completion_params,
            reasoning_effort=None,
            model=Models.GPT_5
        )
        
        assert "reasoning_effort" not in completion_params
        assert completion_params["temperature"] == 0.0
        assert "allowed_openai_params" not in completion_params
    
    def test_apply_reasoning_effort_handles_anthropic_none(self):
        """Verify helper does nothing when Anthropic model gets NONE (not supported)."""
        completion_params = {"temperature": 0.0}
        apply_reasoning_effort_to_completion_params(
            completion_params=completion_params,
            reasoning_effort=ReasoningEffort.NONE,
            model=Models.CLAUDE_4_5_SONNET
        )
        
        # Anthropic doesn't support NONE, so nothing should be added
        assert "reasoning_effort" not in completion_params
        assert completion_params["temperature"] == 0.0
        assert "allowed_openai_params" not in completion_params
    
    def test_apply_reasoning_effort_gemini_2_5_pro_none_sets_low_with_temp_override(self):
        """Verify Gemini 2.5 Pro NONE sets reasoning_effort to 'low' and DOES override temperature."""
        completion_params = {"temperature": 0.0}
        apply_reasoning_effort_to_completion_params(
            completion_params=completion_params,
            reasoning_effort=ReasoningEffort.NONE,
            model=Models.GEMINI_2_5_PRO
        )
        
        # Gemini 2.5 Pro NONE maps to "low" (doesn't support disable) - this enables reasoning so temp is overridden
        assert completion_params["reasoning_effort"] == "low"
        assert completion_params["temperature"] == 1.0  # SHOULD override to 1.0 since we're using reasoning
        assert "allowed_openai_params" not in completion_params
    
    def test_apply_reasoning_effort_gemini_2_5_flash_none_sets_disable_without_temp_override(self):
        """Verify Gemini 2.5 Flash NONE sets reasoning_effort to 'disable' but doesn't override temperature."""
        completion_params = {"temperature": 0.0}
        apply_reasoning_effort_to_completion_params(
            completion_params=completion_params,
            reasoning_effort=ReasoningEffort.NONE,
            model=Models.GEMINI_2_5_FLASH
        )
        
        # Gemini 2.5 Flash NONE maps to "disable" - set the param but don't override temperature
        assert completion_params["reasoning_effort"] == "disable"
        assert completion_params["temperature"] == 0.0  # Should NOT override to 1.0
        assert "allowed_openai_params" not in completion_params
    
    def test_apply_reasoning_effort_openai_gpt51_none_sets_none_without_temp_override(self):
        """Verify OpenAI GPT-5.1 NONE sets reasoning_effort to 'none' but doesn't override temperature."""
        completion_params = {"temperature": 0.0}
        apply_reasoning_effort_to_completion_params(
            completion_params=completion_params,
            reasoning_effort=ReasoningEffort.NONE,
            model=Models.GPT_5_1
        )
        
        # GPT-5.1 NONE maps to "none" - set the param but don't override temperature
        assert completion_params["reasoning_effort"] == "none"
        assert completion_params["temperature"] == 0.0  # Should NOT override to 1.0
        assert completion_params["allowed_openai_params"] == ["reasoning_effort"]
    
    def test_apply_reasoning_effort_openai_gpt5_none_maps_to_minimal_with_temp_override(self):
        """Verify OpenAI GPT-5 NONE maps to 'minimal' and DOES override temperature."""
        completion_params = {"temperature": 0.0}
        apply_reasoning_effort_to_completion_params(
            completion_params=completion_params,
            reasoning_effort=ReasoningEffort.NONE,
            model=Models.GPT_5
        )
        
        # GPT-5 doesn't support NONE, so it maps to MINIMAL (which becomes "minimal" in LiteLLM)
        # Since it's actual reasoning (not none/disable), temperature should be overridden
        assert completion_params["reasoning_effort"] == "minimal"
        assert completion_params["temperature"] == 1.0  # Should override to 1.0
        assert completion_params["allowed_openai_params"] == ["reasoning_effort"]
    
    def test_apply_reasoning_effort_modifies_existing_params(self):
        """Verify helper correctly modifies existing completion params."""
        completion_params = {
            "model": "gpt-5",
            "messages": ["test"],
            "temperature": 0.5,
            "max_tokens": 100
        }
        
        apply_reasoning_effort_to_completion_params(
            completion_params=completion_params,
            reasoning_effort=ReasoningEffort.MINIMAL,
            model=Models.GPT_5
        )
        
        # Should modify temperature and add new params
        assert completion_params["reasoning_effort"] == "low"  # MINIMAL maps to LOW for OpenAI
        assert completion_params["temperature"] == 1.0  # Override
        assert completion_params["allowed_openai_params"] == ["reasoning_effort"]
        # Other params should remain unchanged
        assert completion_params["model"] == "gpt-5"
        assert completion_params["messages"] == ["test"]
        assert completion_params["max_tokens"] == 100
    