"""
Tests for Litmus types in the agents service.

These tests verify:
1. TestCaseAssignment model accepts valid override fields
2. StartSessionRequest properly validates and nests assignment
3. Mutual exclusivity of agent_id/agent_template_id vs agent_config
4. Default values work correctly

NOT tested here:
- Actual endpoint behavior - integration tests
- Agent execution - separate agent tests
"""

import pytest
from pydantic import ValidationError
from shared.schemas import OpenAIMessage

from models.litmus_types import StartSessionRequest, TestCaseAssignment

# =============================================================================
# TestCaseAssignment Model Tests
# =============================================================================

class TestTestCaseAssignment:
    """Tests for the TestCaseAssignment Pydantic model."""

    def test_default_values(self):
        """Assignment with no arguments should have sensible defaults."""
        assignment = TestCaseAssignment()

        assert assignment.variable_store_overrides == {}
        assert assignment.initialization_values == {}
        assert assignment.real_tool_allow_list == []
        assert assignment.run_initialization_code is False

    def test_accepts_variable_store_overrides(self):
        """Assignment should accept arbitrary JSON-serializable values."""
        overrides = {
            "customer_name": "John Doe",
            "order_id": "ORD-12345",
            "is_premium": True,
            "balance": 99.99,
        }
        assignment = TestCaseAssignment(variable_store_overrides=overrides)

        assert assignment.variable_store_overrides == overrides

    def test_accepts_nested_structures(self):
        """Assignment should accept deeply nested JSON structures."""
        overrides = {
            "customer": {
                "profile": {"name": "John", "tier": "gold"},
                "orders": [{"id": "1"}, {"id": "2"}],
            },
        }
        assignment = TestCaseAssignment(variable_store_overrides=overrides)

        assert assignment.variable_store_overrides["customer"]["profile"]["tier"] == "gold"

    def test_accepts_initialization_values(self):
        """Assignment should accept initialization values."""
        init_values = {"session_id": "abc123", "timestamp": 1234567890}
        assignment = TestCaseAssignment(initialization_values=init_values)

        assert assignment.initialization_values == init_values

    def test_accepts_real_tool_allow_list(self):
        """Assignment should accept list of tool names."""
        tools = ["get_order", "send_email"]
        assignment = TestCaseAssignment(real_tool_allow_list=tools)

        assert assignment.real_tool_allow_list == tools

    def test_accepts_run_initialization_code(self):
        """Assignment should accept boolean flag."""
        assignment = TestCaseAssignment(run_initialization_code=True)

        assert assignment.run_initialization_code is True


# =============================================================================
# StartSessionRequest Model Tests
# =============================================================================

class TestStartSessionRequest:
    """Tests for StartSessionRequest with nested assignment."""

    def test_requires_agent_id_or_config(self):
        """Request must have either agent_id/agent_template_id or agent_config."""
        with pytest.raises(ValidationError) as exc_info:
            StartSessionRequest()

        assert "Must provide either agent_id/agent_template_id or agent_config" in str(exc_info.value)

    def test_rejects_both_agent_id_and_config(self):
        """Request cannot have both agent_id and agent_config."""
        with pytest.raises(ValidationError) as exc_info:
            StartSessionRequest(
                agent_id="agent_123",
                agent_config={"id": "agent_456"},
            )

        assert "Cannot provide both agent_id and agent_config" in str(exc_info.value)

    def test_accepts_agent_id(self):
        """Request with agent_id should be valid."""
        request = StartSessionRequest(agent_id="agent_123")

        assert request.agent_id == "agent_123"
        assert request.agent_config is None

    def test_accepts_agent_template_id(self):
        """Request with agent_template_id should be valid."""
        request = StartSessionRequest(agent_template_id="template_456")

        assert request.agent_template_id == "template_456"
        assert request.agent_config is None

    def test_accepts_agent_config(self):
        """Request with agent_config should be valid."""
        config = {"id": "agent_789", "name": "Test Agent", "system_prompt": "Help users"}
        request = StartSessionRequest(agent_config=config)

        assert request.agent_config == config
        assert request.agent_id is None

    def test_default_assignment(self):
        """Request should have default empty assignment."""
        request = StartSessionRequest(agent_id="agent_123")

        assert request.assignment is not None
        assert request.assignment.variable_store_overrides == {}
        assert request.assignment.initialization_values == {}
        assert request.assignment.real_tool_allow_list == []
        assert request.assignment.run_initialization_code is False

    def test_custom_assignment(self):
        """Request should accept custom assignment with all fields."""
        assignment = TestCaseAssignment(
            variable_store_overrides={"customer_name": "John"},
            initialization_values={"session_id": "sess_123"},
            real_tool_allow_list=["get_order", "send_email"],
            run_initialization_code=True,
        )
        request = StartSessionRequest(
            agent_id="agent_123",
            assignment=assignment,
        )

        assert request.assignment.variable_store_overrides == {"customer_name": "John"}
        assert request.assignment.initialization_values == {"session_id": "sess_123"}
        assert request.assignment.real_tool_allow_list == ["get_order", "send_email"]
        assert request.assignment.run_initialization_code is True

    def test_assignment_from_dict(self):
        """Request should accept assignment as dict (JSON deserialization)."""
        request = StartSessionRequest(
            agent_id="agent_123",
            assignment={
                "variable_store_overrides": {"key": "value"},
                "run_initialization_code": True,
            },
        )

        assert request.assignment.variable_store_overrides == {"key": "value"}
        assert request.assignment.run_initialization_code is True

    def test_full_request(self):
        """Request with all fields should be valid."""
        request = StartSessionRequest(
            agent_config={"id": "agent_test", "name": "Test"},
            tool_response_map={"tool1": {"response": "mocked"}},
            transcript=[
                OpenAIMessage(role="user", content="Hello"),
                OpenAIMessage(role="assistant", content="Hi!"),
            ],
            assignment=TestCaseAssignment(
                variable_store_overrides={"key": "value"},
                real_tool_allow_list=["tool1"],
                run_initialization_code=True,
            ),
        )

        assert request.agent_config["id"] == "agent_test"
        assert len(request.transcript) == 2
        assert request.assignment.variable_store_overrides == {"key": "value"}

    def test_serialization_roundtrip(self):
        """Assignment should survive JSON serialization roundtrip."""
        original = StartSessionRequest(
            agent_id="agent_test",
            assignment=TestCaseAssignment(
                variable_store_overrides={"nested": {"deep": "value"}},
                real_tool_allow_list=["tool1"],
            ),
        )

        # Serialize to dict then back to model
        serialized = original.model_dump(mode="json")
        deserialized = StartSessionRequest(**serialized)

        assert deserialized.assignment.variable_store_overrides == {"nested": {"deep": "value"}}
        assert deserialized.assignment.real_tool_allow_list == ["tool1"]


# =============================================================================
# External vs Internal Caller Tests
# =============================================================================

class TestExternalVsInternalCallers:
    """
    Tests verifying request patterns for external (API) vs internal (jobs) callers.

    External callers use agent_id/agent_template_id.
    Internal callers (jobs service) use agent_config.
    """

    def test_external_caller_pattern(self):
        """External callers provide agent_id and assignment overrides."""
        # This is what an external API caller would send
        request = StartSessionRequest(
            agent_id="agent_external_123",
            assignment=TestCaseAssignment(
                variable_store_overrides={"customer_id": "cust_456"},
                real_tool_allow_list=["approved_tool"],
            ),
        )

        assert request.agent_id == "agent_external_123"
        assert request.agent_config is None
        assert request.assignment.real_tool_allow_list == ["approved_tool"]

    def test_internal_caller_pattern(self):
        """Internal callers (jobs service) provide full agent_config."""
        # This is what the jobs/litmus service sends
        request = StartSessionRequest(
            agent_config={
                "id": "agent_internal_789",
                "name": "Test Agent",
                "system_prompt": "You are a test agent",
                "llm_model": "gpt-4o",
            },
            tool_response_map={
                "get_order": {"status": "shipped", "tracking": "ABC123"},
            },
            assignment=TestCaseAssignment(
                variable_store_overrides={"test_mode": True},
                run_initialization_code=True,
            ),
        )

        assert request.agent_config is not None
        assert request.agent_id is None
        assert request.tool_response_map["get_order"]["status"] == "shipped"
        assert request.assignment.run_initialization_code is True
