"""Tests for explain_reasoning endpoint and _build_policy_from_spc helper.

Tests the SPC-aware policy building logic introduced for the "Why?" feature.
"""

import copy
import pytest
from analytics.views import _build_policy_from_spc


# =============================================================================
# Test Data
# =============================================================================

BASE_SPC = {
    "enabled": True,
    "base_prompt": "You are a helpful assistant.",
    "scenarios": [
        {"id": "refund", "scenario_prompt": "Handle refunds politely."},
        {"id": "shipping", "scenario_prompt": "Check shipping status."},
        {"id": "billing", "scenario_prompt": "Handle billing questions."},
    ],
}


@pytest.fixture
def spc():
    """Return a fresh copy of the base SPC for each test."""
    return copy.deepcopy(BASE_SPC)


# =============================================================================
# Tests for _build_policy_from_spc helper function
# =============================================================================


def test_build_policy_from_spc_with_enabled_spc_and_injected_ids(spc):
    """When SPC is enabled, only injected scenarios should be included."""
    # Arrange
    injected_ids = ["refund", "shipping"]

    # Act
    result = _build_policy_from_spc(spc, injected_ids)

    # Assert
    assert result is not None
    assert "You are a helpful assistant." in result
    assert "Handle refunds politely." in result
    assert "Check shipping status." in result
    assert "Handle billing questions." not in result  # Not injected


def test_build_policy_from_spc_preserves_injection_order(spc):
    """Scenarios should appear in injection order, not definition order."""
    # Arrange - inject in reverse order (billing, refund instead of refund, shipping, billing)
    injected_ids = ["billing", "refund"]

    # Act
    result = _build_policy_from_spc(spc, injected_ids)

    # Assert
    assert result is not None
    # billing should come before refund in the result
    billing_pos = result.find("Handle billing questions.")
    refund_pos = result.find("Handle refunds politely.")
    assert billing_pos < refund_pos, "Scenarios should be in injection order"
    assert "Check shipping status." not in result


def test_build_policy_from_spc_disabled_returns_none(spc):
    """When SPC is disabled, should return None."""
    # Arrange
    spc["enabled"] = False

    # Act
    result = _build_policy_from_spc(spc, [])

    # Assert
    assert result is None


def test_build_policy_from_spc_missing_enabled_returns_none():
    """When enabled key is missing, should return None (defaults to False)."""
    # Arrange
    spc = {"base_prompt": "Some prompt"}

    # Act
    result = _build_policy_from_spc(spc, [])

    # Assert
    assert result is None


def test_build_policy_from_spc_none_spc_returns_none():
    """When SPC is None, should return None."""
    # Act
    result = _build_policy_from_spc(None, [])

    # Assert
    assert result is None


def test_build_policy_from_spc_empty_base_prompt_returns_none(spc):
    """When base_prompt is empty, should return None."""
    # Arrange
    spc["base_prompt"] = ""

    # Act
    result = _build_policy_from_spc(spc, [])

    # Assert
    assert result is None


def test_build_policy_from_spc_no_injected_ids_uses_all_scenarios(spc):
    """When injected_ids is None (not available), should fall back to all scenarios."""
    # Act - pass None to simulate no injection data available
    result = _build_policy_from_spc(spc, None)

    # Assert - should include all scenarios
    assert "Handle refunds politely." in result
    assert "Check shipping status." in result
    assert "Handle billing questions." in result


def test_build_policy_from_spc_empty_injected_ids_returns_base_only(spc):
    """When injected_ids is empty list, should return only base prompt (no scenarios injected)."""
    # Act - empty list = no scenarios were injected at runtime
    result = _build_policy_from_spc(spc, [])

    # Assert - should include only base prompt, NO scenarios (matches runtime behavior)
    assert result == "You are a helpful assistant."
    assert "Handle refunds politely." not in result
    assert "Check shipping status." not in result
    assert "Handle billing questions." not in result


def test_build_policy_from_spc_handles_missing_scenario_prompt(spc):
    """Scenarios without scenario_prompt should be skipped."""
    # Arrange - add scenarios with missing/empty prompts
    spc["scenarios"].extend([
        {"id": "missing_prompt"},  # No scenario_prompt
        {"id": "empty_prompt", "scenario_prompt": ""},  # Empty scenario_prompt
    ])
    injected_ids = ["refund", "missing_prompt", "empty_prompt"]

    # Act
    result = _build_policy_from_spc(spc, injected_ids)

    # Assert
    assert "Handle refunds politely." in result
    assert "missing_prompt" not in result
    assert "empty_prompt" not in result


def test_build_policy_from_spc_handles_invalid_scenario_id(spc):
    """Injected IDs that don't exist in scenarios should be skipped."""
    # Arrange
    injected_ids = ["refund", "does_not_exist"]

    # Act
    result = _build_policy_from_spc(spc, injected_ids)

    # Assert
    assert "Handle refunds politely." in result
    assert "does_not_exist" not in result
    assert result is not None


def test_build_policy_from_spc_strips_whitespace(spc):
    """Scenario prompts should be stripped of leading/trailing whitespace."""
    # Arrange
    spc["base_prompt"] = "  Base with spaces.  "
    spc["scenarios"] = [{"id": "a", "scenario_prompt": "  Padded scenario.  "}]
    injected_ids = ["a"]

    # Act
    result = _build_policy_from_spc(spc, injected_ids)

    # Assert - base_prompt gets rstrip, scenario_prompt gets strip
    assert "Base with spaces." in result
    assert "Padded scenario." in result


def test_build_policy_from_spc_empty_scenarios_list(spc):
    """When scenarios list is empty, should return just base prompt."""
    # Arrange
    spc["scenarios"] = []

    # Act
    result = _build_policy_from_spc(spc, None)

    # Assert
    assert result == "You are a helpful assistant."
