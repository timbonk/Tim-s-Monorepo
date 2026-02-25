"""
Unit tests for verbosity utilities and supports_verbosity model property.

Tests:
- apply_verbosity_to_completion_params() sets extra_body correctly
- Models.supports_verbosity returns correct values for all model families
"""

import pytest
from shared.enums.verbosity import Verbosity
from shared.enums import Models
from shared.utils.verbosity_utils import map_verbosity_to_litellm, apply_verbosity_to_completion_params


class TestSupportsVerbosity:
    """Verify supports_verbosity returns True only for GPT-5 family models."""

    # Models that SHOULD support verbosity
    @pytest.mark.parametrize("model", [
        Models.GPT_5,
        Models.GPT_5_MINI,
        Models.GPT_5_NANO,
        Models.GPT_5_1,
        Models.GPT_5_1_PRIORITY,
        Models.GPT_5_2,
        Models.GPT_5_2_PRIORITY,
        Models.AZURE_GPT_5,
        Models.AZURE_GPT_5_MINI,
        Models.AZURE_GPT_5_NANO,
    ])
    def test_gpt5_family_supports_verbosity(self, model):
        """GPT-5 family models should support verbosity."""
        assert model.supports_verbosity is True

    # Models that should NOT support verbosity
    @pytest.mark.parametrize("model", [
        Models.GPT_4O,
        Models.GPT_4O_MINI,
        Models.CLAUDE_3_5_SONNET,
        Models.CLAUDE_4_5_SONNET,
        Models.CLAUDE_4_5_OPUS,
        Models.GEMINI_2_5_PRO,
        Models.GEMINI_2_5_FLASH,
    ])
    def test_non_gpt5_models_do_not_support_verbosity(self, model):
        """Non GPT-5 models should not support verbosity."""
        assert model.supports_verbosity is False


class TestMapVerbosityToLiteLLM:
    """Test cases for map_verbosity_to_litellm function."""

    def test_returns_verbosity_when_model_supports_it(self):
        """Should return the verbosity value for supported models."""
        result = map_verbosity_to_litellm(Verbosity.LOW, Models.GPT_5)
        assert result == Verbosity.LOW

    def test_returns_none_when_model_does_not_support_it(self):
        """Should return None for unsupported models."""
        result = map_verbosity_to_litellm(Verbosity.MEDIUM, Models.GPT_4O)
        assert result is None

    @pytest.mark.parametrize("verbosity", [Verbosity.LOW, Verbosity.MEDIUM, Verbosity.HIGH])
    def test_all_verbosity_levels_passed_through(self, verbosity):
        """All verbosity levels should pass through for supported models."""
        result = map_verbosity_to_litellm(verbosity, Models.GPT_5_2)
        assert result == verbosity


class TestApplyVerbosityToCompletionParams:
    """Test cases for apply_verbosity_to_completion_params helper function."""

    def test_sets_extra_body_for_supported_model(self):
        """Verify verbosity is set in extra_body for GPT-5 models."""
        completion_params = {}
        apply_verbosity_to_completion_params(
            completion_params=completion_params,
            verbosity=Verbosity.LOW,
            model=Models.GPT_5
        )

        assert "extra_body" in completion_params
        assert completion_params["extra_body"]["verbosity"] == "low"

    def test_all_verbosity_levels_set_correctly(self):
        """Verify low, medium, and high all set the correct value in extra_body."""
        for verbosity, expected in [
            (Verbosity.LOW, "low"),
            (Verbosity.MEDIUM, "medium"),
            (Verbosity.HIGH, "high"),
        ]:
            completion_params = {}
            apply_verbosity_to_completion_params(
                completion_params=completion_params,
                verbosity=verbosity,
                model=Models.GPT_5_2
            )
            assert completion_params["extra_body"]["verbosity"] == expected

    def test_does_nothing_when_verbosity_is_none(self):
        """Verify helper does nothing when verbosity is None."""
        completion_params = {"temperature": 0.0}
        apply_verbosity_to_completion_params(
            completion_params=completion_params,
            verbosity=None,
            model=Models.GPT_5
        )

        assert "extra_body" not in completion_params
        assert completion_params == {"temperature": 0.0}

    def test_does_nothing_when_model_does_not_support_verbosity(self):
        """Verify helper does nothing for unsupported models (e.g. GPT-4o)."""
        completion_params = {}
        apply_verbosity_to_completion_params(
            completion_params=completion_params,
            verbosity=Verbosity.MEDIUM,
            model=Models.GPT_4O
        )

        assert "extra_body" not in completion_params

    def test_preserves_existing_extra_body(self):
        """Verify verbosity is merged into existing extra_body without clobbering."""
        completion_params = {"extra_body": {"some_other_param": True}}
        apply_verbosity_to_completion_params(
            completion_params=completion_params,
            verbosity=Verbosity.HIGH,
            model=Models.GPT_5_2
        )

        assert completion_params["extra_body"]["verbosity"] == "high"
        assert completion_params["extra_body"]["some_other_param"] is True

    def test_preserves_existing_completion_params(self):
        """Verify other completion params are not modified."""
        completion_params = {
            "model": "gpt-5",
            "messages": ["test"],
            "temperature": 0.5,
        }
        apply_verbosity_to_completion_params(
            completion_params=completion_params,
            verbosity=Verbosity.LOW,
            model=Models.GPT_5
        )

        assert completion_params["model"] == "gpt-5"
        assert completion_params["messages"] == ["test"]
        assert completion_params["temperature"] == 0.5
        assert completion_params["extra_body"]["verbosity"] == "low"

    def test_does_nothing_for_anthropic_model(self):
        """Verify verbosity is not set for Anthropic models."""
        completion_params = {}
        apply_verbosity_to_completion_params(
            completion_params=completion_params,
            verbosity=Verbosity.MEDIUM,
            model=Models.CLAUDE_4_5_SONNET
        )

        assert "extra_body" not in completion_params

    def test_does_nothing_for_gemini_model(self):
        """Verify verbosity is not set for Gemini models."""
        completion_params = {}
        apply_verbosity_to_completion_params(
            completion_params=completion_params,
            verbosity=Verbosity.HIGH,
            model=Models.GEMINI_2_5_PRO
        )

        assert "extra_body" not in completion_params
