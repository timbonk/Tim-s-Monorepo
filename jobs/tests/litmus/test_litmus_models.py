"""
Tests for Litmus test case models with nested assignment structure.

These tests verify:
1. TestCaseAssignment model accepts valid override fields
2. TestCase model properly nests assignment
3. StartSessionRequest model properly nests assignment
4. Default values work correctly for all assignment fields

NOT tested here:
- Actual test execution logic - separate integration tests
- Agent session behavior - tested in agents service
"""


from shared.schemas import OpenAIMessage, TestCaseAssignment

from litmus.litmus_models import TestCase
from litmus.llm_as_judge.models import StartSessionRequest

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
        """Assignment should accept arbitrary JSON-serializable variable store values."""
        overrides = {
            "customer_name": "John Doe",
            "order_id": "ORD-12345",
            "is_premium": True,
            "balance": 99.99,
            "tags": ["vip", "returning"],
        }
        assignment = TestCaseAssignment(variable_store_overrides=overrides)

        assert assignment.variable_store_overrides == overrides
        assert assignment.variable_store_overrides["customer_name"] == "John Doe"
        assert assignment.variable_store_overrides["is_premium"] is True

    def test_accepts_nested_variable_store_overrides(self):
        """Assignment should accept deeply nested JSON structures."""
        overrides = {
            "customer": {
                "profile": {
                    "name": "John",
                    "address": {"city": "SF", "zip": "94105"},
                },
                "orders": [
                    {"id": "123", "status": "shipped"},
                    {"id": "456", "status": "pending"},
                ],
            },
        }
        assignment = TestCaseAssignment(variable_store_overrides=overrides)

        assert assignment.variable_store_overrides["customer"]["profile"]["address"]["city"] == "SF"
        assert len(assignment.variable_store_overrides["customer"]["orders"]) == 2

    def test_accepts_initialization_values(self):
        """Assignment should accept initialization values for init code."""
        init_values = {
            "session_id": "abc123",
            "timestamp": 1234567890,
            "config": {"debug": True},
        }
        assignment = TestCaseAssignment(initialization_values=init_values)

        assert assignment.initialization_values == init_values

    def test_accepts_real_tool_allow_list(self):
        """Assignment should accept list of allowed tool names."""
        tools = ["get_order_status", "send_email", "lookup_customer"]
        assignment = TestCaseAssignment(real_tool_allow_list=tools)

        assert assignment.real_tool_allow_list == tools
        assert "get_order_status" in assignment.real_tool_allow_list

    def test_accepts_run_initialization_code_flag(self):
        """Assignment should accept boolean for run_initialization_code."""
        assignment = TestCaseAssignment(run_initialization_code=True)

        assert assignment.run_initialization_code is True

    def test_full_assignment(self):
        """Assignment with all fields populated should be valid."""
        assignment = TestCaseAssignment(
            variable_store_overrides={"key": "value"},
            initialization_values={"init_key": "init_value"},
            real_tool_allow_list=["tool1", "tool2"],
            run_initialization_code=True,
        )

        assert assignment.variable_store_overrides == {"key": "value"}
        assert assignment.initialization_values == {"init_key": "init_value"}
        assert assignment.real_tool_allow_list == ["tool1", "tool2"]
        assert assignment.run_initialization_code is True


# =============================================================================
# TestCase Model Tests - Nested Assignment
# =============================================================================

class TestTestCaseWithAssignment:
    """Tests for TestCase model with nested assignment field."""

    def test_default_assignment(self):
        """TestCase should have a default empty assignment."""
        test_case = TestCase(
            id="tc_123",
            description="Test case description",
            sample_conversation=[
                OpenAIMessage(role="user", content="Hello"),
                OpenAIMessage(role="assistant", content="Hi there!"),
            ],
            max_steps=10,
            user_scenario_guide="Be friendly",
        )

        assert test_case.assignment is not None
        assert test_case.assignment.variable_store_overrides == {}
        assert test_case.assignment.run_initialization_code is False

    def test_custom_assignment(self):
        """TestCase should accept custom assignment with overrides."""
        assignment = TestCaseAssignment(
            variable_store_overrides={"customer_id": "cust_123"},
            run_initialization_code=True,
        )
        test_case = TestCase(
            id="tc_456",
            description="Test with custom assignment",
            sample_conversation=[],
            max_steps=5,
            user_scenario_guide="",
            assignment=assignment,
        )

        assert test_case.assignment.variable_store_overrides == {"customer_id": "cust_123"}
        assert test_case.assignment.run_initialization_code is True

    def test_assignment_from_dict(self):
        """TestCase should accept assignment as dict (JSON deserialization)."""
        test_case = TestCase(
            id="tc_789",
            description="Test from dict",
            sample_conversation=[],
            max_steps=5,
            user_scenario_guide="",
            assignment={
                "variable_store_overrides": {"key": "value"},
                "real_tool_allow_list": ["tool1"],
            },
        )

        assert test_case.assignment.variable_store_overrides == {"key": "value"}
        assert test_case.assignment.real_tool_allow_list == ["tool1"]


# =============================================================================
# StartSessionRequest Model Tests - Nested Assignment
# =============================================================================

class TestStartSessionRequestWithAssignment:
    """Tests for StartSessionRequest model with nested assignment field."""

    def test_default_assignment(self):
        """StartSessionRequest should have a default empty assignment."""
        request = StartSessionRequest(
            agent_config={"id": "agent_123", "name": "Test Agent"},
            tool_response_map={},
        )

        assert request.assignment is not None
        assert request.assignment.variable_store_overrides == {}
        assert request.assignment.initialization_values == {}
        assert request.assignment.real_tool_allow_list == []
        assert request.assignment.run_initialization_code is False

    def test_custom_assignment(self):
        """StartSessionRequest should accept custom assignment with all fields."""
        assignment = TestCaseAssignment(
            variable_store_overrides={"customer_name": "John"},
            initialization_values={"session_id": "sess_123"},
            real_tool_allow_list=["get_order", "send_email"],
            run_initialization_code=True,
        )
        request = StartSessionRequest(
            agent_config={"id": "agent_456"},
            tool_response_map={},
            assignment=assignment,
        )

        assert request.assignment.variable_store_overrides == {"customer_name": "John"}
        assert request.assignment.initialization_values == {"session_id": "sess_123"}
        assert request.assignment.real_tool_allow_list == ["get_order", "send_email"]
        assert request.assignment.run_initialization_code is True

    def test_assignment_from_dict(self):
        """StartSessionRequest should accept assignment as dict."""
        request = StartSessionRequest(
            agent_config={"id": "agent_789"},
            tool_response_map={},
            assignment={
                "variable_store_overrides": {"key": "value"},
                "run_initialization_code": True,
            },
        )

        assert request.assignment.variable_store_overrides == {"key": "value"}
        assert request.assignment.run_initialization_code is True

    def test_serialization_roundtrip(self):
        """Assignment should survive JSON serialization roundtrip."""
        original = StartSessionRequest(
            agent_config={"id": "agent_test"},
            tool_response_map={"tool1": {"response": "mocked"}},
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

