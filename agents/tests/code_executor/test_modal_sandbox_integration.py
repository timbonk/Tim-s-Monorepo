"""Integration tests for Modal sandbox executor using real Modal API."""

from datetime import datetime

import pytest

from agents.base.types import ExecutableCode
from code_executor.modal_sandbox_executor import ModalSandboxExecutor
from tools.types import HTTPMethod, LLMAction, ToolCallResponse


@pytest.fixture(autouse=True)
def _no_blockbuster(detect_blocking_calls):
    """Disable blockbuster for Modal integration tests.

    Modal's SDK makes blocking filesystem/network calls internally (os.unlink,
    os.path.abspath, etc.) which are expected for sandbox orchestration.
    """
    detect_blocking_calls.deactivate()
    yield
    detect_blocking_calls.activate()


@pytest.mark.asyncio
async def test_sandbox_helpers_available_in_image():
    """Test that sandbox_helpers.py is available in the Modal image and can be imported."""
    executor = ModalSandboxExecutor()

    try:
        await executor.init()

        if not executor._sandbox_initialized:
            pytest.fail(
                "Sandbox initialization failed - check logs for errors. "
                "Make sure Modal token is configured (run 'modal token new' if needed)."
            )

        # Use execute() method instead of direct sandbox access
        executable_code = ExecutableCode(
            code="""
# Test that helpers are available
import sys
sys.path.insert(0, '/root')
import sandbox_helpers

assert hasattr(sandbox_helpers, 'logger'), "logger not found"
assert hasattr(sandbox_helpers, 'get_value_recursive'), "get_value_recursive not found"
assert hasattr(sandbox_helpers, 'safe_interpolate'), "safe_interpolate not found"
assert hasattr(sandbox_helpers, 'register_actions'), "register_actions not found"

# Test logger
sandbox_helpers.logger.info("Test log message")
sandbox_helpers.logger.warning("Test warning")
sandbox_helpers.logger.error("Test error")

# Test get_value_recursive
test_dict = {"a": {"b": {"c": 123}}}
result = sandbox_helpers.get_value_recursive(test_dict, "c")
assert result == 123, f"Expected 123, got {result}"

# Test safe_interpolate
template = "Hello {name}, you have {count} items"
variables = {"name": "Alice", "count": 5}
result = sandbox_helpers.safe_interpolate(template, variables)
assert result == "Hello Alice, you have 5 items", f"Unexpected result: {result}"

return {"assistant_message": "All helpers work correctly", "store_updates": {}}
""",
            input_schema={"type": "object", "properties": {}},
            description="Test sandbox helpers",
            is_active=True,
            name="test_helpers",
        )

        result: ToolCallResponse = await executor.execute(
            executable_code=executable_code,
            variables={},
            store={},
            namespace={},
        )

        assert result.success is True, f"Execution failed: {result.assistant_message}"
        assert "All helpers work correctly" in result.assistant_message

    finally:
        await executor.close()


@pytest.mark.asyncio
async def test_sandbox_image_has_httpx():
    """Test that the Modal image has httpx installed (required for sandbox_helpers)."""
    executor = ModalSandboxExecutor()

    try:
        await executor.init()
        if not executor._sandbox_initialized:
            pytest.fail(
                "Sandbox initialization failed - check logs for errors. Make sure Modal token is configured."
            )

        executable_code = ExecutableCode(
            code="""
import httpx
logger.debug("[DEBUG] httpx is available")
logger.info("[INFO] httpx is available")
logger.warning("[WARNING] httpx is available")
logger.error("[ERROR] httpx is available")
return {"assistant_message": "httpx is available", "store_updates": {}}
""",
            input_schema={"type": "object", "properties": {}},
            description="Test httpx availability",
            is_active=True,
            name="test_httpx",
        )

        result: ToolCallResponse = await executor.execute(
            executable_code=executable_code,
            variables={},
            store={},
            namespace={},
        )

        # Assert that all 4 logger methods are present in the logs
        log_messages = [log["msg"] for log in result.logs if "msg" in log]
        assert "[DEBUG] httpx is available" in "".join(log_messages), "Missing debug log"
        assert "[INFO] httpx is available" in "".join(log_messages), "Missing info log"
        assert "[WARNING] httpx is available" in "".join(log_messages), "Missing warning log"
        assert "[ERROR] httpx is available" in "".join(log_messages), "Missing error log"

        assert result.success is True, (
            f"httpx not available: {result.assistant_message}"
        )
        assert "httpx is available" in result.assistant_message

    finally:
        await executor.close()


@pytest.mark.asyncio
async def test_execute_action_in_sandbox():
    """Test that actions are registered and can be executed in the sandbox."""
    # Create a test action that calls jsonplaceholder.typicode.com/todos/1 (a test endpoint)
    test_action = LLMAction(
        id="test_action_123",
        name="get_todo",
        description="Test action",
        org_id="test_org",
        user_id="test_user",
        method=HTTPMethod.GET,
        # jsonplaceholder.typicode.com generally doesn't block requests from cloud environments
        url="https://jsonplaceholder.typicode.com/todos/1",
        headers=[],
        input_schema={"type": "object", "properties": {}},
        created_at=datetime.now(),
        updated_at=datetime.now(),
    )

    executor = ModalSandboxExecutor(llm_actions=[test_action])

    try:
        await executor.init()
        if not executor._sandbox_initialized:
            pytest.fail(
                "Sandbox initialization failed - check logs for errors. Make sure Modal token is configured."
            )

        executable_code = ExecutableCode(
            code="""
# Test that variables are accessible as function parameters but NOT in globals
try:
    if customer_name == "esha":
        var_accessible = True
    else:
        var_accessible = False
except NameError:
    var_accessible = False

var_in_globals = "customer_name" in globals()
var_accessible_via_locals = locals().get("customer_name") == "esha"
var_default_works = locals().get("non_existent_var", "DefaultValue") == "DefaultValue"

# Test that action is available and can be executed
assert callable(get_todo), "Action function should be callable"
action_result = await get_todo()
action_executed = isinstance(action_result, dict) and "id" in action_result

# Verify variable behavior
assert var_accessible, "Variable should be accessible as function parameter"
assert not var_in_globals, "Variable should NOT be in globals (only function parameters)"
assert var_accessible_via_locals, "Variable should be accessible via locals().get()"
assert var_default_works, "locals().get() should return default for non-existent variables"

return {
    "assistant_message": "Action executed successfully",
    "store_updates": {"action_executed": action_executed}
}
""",
            input_schema={
                "type": "object",
                "properties": {
                    "customer_name": {"type": "string"}
                }
            },
            description="Test action execution",
            is_active=True,
            name="test_execute_action",
        )

        result: ToolCallResponse = await executor.execute(
            executable_code=executable_code,
            variables={"customer_name": "esha"},
            store={},
            namespace={},
        )

        assert result.success is True, (
            f"Action execution failed: {result.assistant_message}"
        )
        assert "Action executed successfully" in result.assistant_message
        assert result.store_updates.get("action_executed") is True, "Action should have been executed"

    finally:
        await executor.close()
