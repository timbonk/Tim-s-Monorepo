"""Unit tests for ModalSandboxExecutor using mocked Modal API."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from agents.base.types import ExecutableCode
from code_executor.modal_sandbox_executor import ModalSandboxExecutor, ParsedModalExecution
from tools.types import ToolCallResponse


@pytest.fixture
def mock_modal_sandbox():
    """Create a mock Modal sandbox with .aio() methods."""
    sandbox = MagicMock()
    process = MagicMock()
    # Create proper async mocks for .aio() methods
    process.wait = MagicMock()
    process.wait.aio = AsyncMock(return_value=0)
    process.stdout = MagicMock()
    process.stdout.read = MagicMock()
    process.stdout.read.aio = AsyncMock(
        return_value='{"assistant_message": "test", "store_updates": {}}'
    )
    process.stderr = MagicMock()
    process.stderr.read = MagicMock()
    process.stderr.read.aio = AsyncMock(return_value="")
    sandbox.exec = MagicMock()
    sandbox.exec.aio = AsyncMock(return_value=process)
    sandbox.terminate = MagicMock()
    sandbox.terminate.aio = AsyncMock()
    return sandbox


@pytest.fixture
def executor():
    """Create a ModalSandboxExecutor instance."""
    return ModalSandboxExecutor()


@pytest.fixture
def sample_secrets():
    """Sample secrets for testing."""
    return {
        "API_KEY": "sk-12345-secret-value",
        "DB_PASSWORD": "super_secret_password",
    }


@pytest.mark.asyncio
async def test_init_success(executor, mock_modal_sandbox):
    """Test successful sandbox initialization."""
    with (
        patch(
            "code_executor.modal_sandbox_executor.modal.Sandbox.create"
        ) as mock_create_class,
        patch("code_executor.modal_sandbox_executor.app", MagicMock()),
        patch("code_executor.modal_sandbox_executor.image", MagicMock()),
    ):
        # Mock the .aio() method on the create class
        mock_create_class.aio = AsyncMock(return_value=mock_modal_sandbox)
        await executor.init()

        assert executor._sandbox_initialized is True
        assert executor._sandbox == mock_modal_sandbox
        mock_create_class.aio.assert_called_once()


@pytest.mark.asyncio
async def test_init_failure(executor):
    """Test sandbox initialization failure falls back gracefully."""
    with (
        patch(
            "code_executor.modal_sandbox_executor.modal.Sandbox.create"
        ) as mock_create_class,
        patch("code_executor.modal_sandbox_executor.app", MagicMock()),
        patch("code_executor.modal_sandbox_executor.image", MagicMock()),
    ):
        mock_create_class.aio = AsyncMock(
            side_effect=Exception("Failed to create sandbox")
        )
        await executor.init()

        assert executor._sandbox_initialized is False
        assert executor._sandbox is None


@pytest.mark.asyncio
async def test_close(executor, mock_modal_sandbox):
    """Test sandbox cleanup."""
    executor._sandbox = mock_modal_sandbox
    executor._sandbox_initialized = True

    await executor.close()

    assert executor._closed is True
    assert executor._sandbox is None
    assert executor._sandbox_initialized is False
    mock_modal_sandbox.terminate.aio.assert_called_once()


@pytest.mark.asyncio
async def test_execute_success(executor, mock_modal_sandbox):
    """Test successful code execution."""
    executor._sandbox = mock_modal_sandbox
    executor._sandbox_initialized = True

    executable_code = ExecutableCode(
        code='return {"assistant_message": "Hello", "store_updates": {}}',
        input_schema={
            "type": "object",
            "properties": {},
        },  # Valid schema to avoid Pydantic issues
        description="Test code",
        is_active=True,
        name="test",
    )

    # Mock the validation to avoid Pydantic issues
    with patch.object(executor, "_validate_inputs", return_value=None):
        result = await executor.execute(
            executable_code=executable_code, variables={}, store={}, namespace={}
        )

    assert isinstance(result, ToolCallResponse)
    assert result.success is True
    mock_modal_sandbox.exec.aio.assert_called_once()


@pytest.mark.asyncio
async def test_execute_with_secrets(executor, mock_modal_sandbox, sample_secrets):
    """Test code execution with secrets passed to execute()."""
    executor._sandbox = mock_modal_sandbox
    executor._sandbox_initialized = True

    executable_code = ExecutableCode(
        code='return {"assistant_message": secrets.get("API_KEY", "none"), "store_updates": {}}',
        input_schema={
            "type": "object",
            "properties": {},
        },
        description="Test code with secrets",
        is_active=True,
        name="test_secrets",
    )

    # Mock the validation to avoid Pydantic issues
    with patch.object(executor, "_validate_inputs", return_value=None):
        result = await executor.execute(
            executable_code=executable_code,
            variables={},
            store={},
            namespace={},
            secrets=sample_secrets,
        )

    assert isinstance(result, ToolCallResponse)
    assert result.success is True
    mock_modal_sandbox.exec.aio.assert_called_once()


@pytest.mark.asyncio
async def test_parse_modal_response_success(executor):
    """Test parsing successful Modal response."""
    stdout = '{"assistant_message": "Success", "store_updates": {"key": "value"}, "_execution_time_seconds": 0.123}'
    stderr = ""
    exit_code = 0

    result = await executor._parse_modal_response("test_code", stdout, stderr, exit_code)

    assert isinstance(result, ParsedModalExecution)
    assert result.response.success is True
    assert result.response.assistant_message == "Success"
    assert result.response.store_updates == {"key": "value"}
    assert result.execution_time_seconds == 0.123


@pytest.mark.asyncio
async def test_parse_modal_response_with_secrets_redaction(executor, sample_secrets):
    """Test that secrets are redacted from Modal response output."""
    stdout = 'Using API key: sk-12345-secret-value\n{"assistant_message": "done", "store_updates": {}}'
    stderr = ""
    exit_code = 0

    result = await executor._parse_modal_response(
        "test_code", stdout, stderr, exit_code, secrets=sample_secrets
    )

    assert isinstance(result, ParsedModalExecution)
    assert result.response.success is True
    # Check that logs don't contain raw secret values
    for log in result.response.logs:
        assert "sk-12345-secret-value" not in log.get("msg", "")


@pytest.mark.asyncio
async def test_parse_modal_response_without_store_updates(executor):
    """Test parsing Modal response when store_updates key doesn't exist - should return empty dict."""
    stdout = '{"assistant_message": "Success", "custom_key": "custom_value", "another_key": 123, "_execution_time_seconds": 0.456}'
    stderr = ""
    exit_code = 0

    result = await executor._parse_modal_response("test_code", stdout, stderr, exit_code)

    assert isinstance(result, ParsedModalExecution)
    assert result.response.success is True
    assert result.response.assistant_message == "Success"
    # When store_updates doesn't exist in payload, should return empty dict
    assert result.response.store_updates == {}
    assert result.execution_time_seconds == 0.456


@pytest.mark.asyncio
async def test_parse_modal_response_error(executor):
    """Test parsing Modal response with error."""
    stdout = ""
    stderr = "Error: something went wrong"
    exit_code = 1

    result = await executor._parse_modal_response("test_code", stdout, stderr, exit_code)

    assert isinstance(result, ParsedModalExecution)
    assert result.response.success is False
    assert "error" in result.response.assistant_message.lower()
    assert result.execution_time_seconds is None


@pytest.mark.asyncio
async def test_parse_modal_response_initialization(executor):
    """Test parsing Modal response for initialization code - payload should be returned as store_updates."""
    stdout = '{"total_order_count": 42, "org_id": "org_123", "custom_field": "value", "_execution_time_seconds": 0.789}'
    stderr = ""
    exit_code = 0

    result = await executor._parse_modal_response("initialization", stdout, stderr, exit_code)

    assert isinstance(result, ParsedModalExecution)
    assert result.response.success is True
    assert result.response.assistant_message == "Initialization code executed successfully"
    # For initialization code, entire payload (minus _execution_time_seconds) should be in store_updates
    assert result.response.store_updates == {"total_order_count": 42, "org_id": "org_123", "custom_field": "value"}
    assert result.execution_time_seconds == 0.789


@pytest.mark.asyncio
async def test_build_execution_code(executor):
    """Test building execution code snippet."""
    import base64
    import json

    executable_code = ExecutableCode(
        code='return {"test": "value"}',
        input_schema={},
        description="Test",
        is_active=True,
        name="test",
    )

    code = executor._build_execution_code(
        executable_code=executable_code,
        inputs={"var1": "value1"},
        store={"store_key": "store_value"},
        namespace={},
    )

    # Check that base64 module is used for safe serialization
    assert "import base64" in code
    assert "base64.b64decode" in code

    # Verify the store is correctly base64 encoded in the generated code
    expected_store_b64 = base64.b64encode(json.dumps({"store_key": "store_value"}).encode()).decode()
    assert expected_store_b64 in code

    # Verify inputs are correctly base64 encoded
    expected_inputs_b64 = base64.b64encode(json.dumps({"var1": "value1"}).encode()).decode()
    assert expected_inputs_b64 in code

    # Verify empty secrets are base64 encoded (default when no secrets passed)
    expected_empty_secrets_b64 = base64.b64encode(json.dumps({}).encode()).decode()
    assert expected_empty_secrets_b64 in code


@pytest.mark.asyncio
async def test_build_execution_code_with_secrets(executor, sample_secrets):
    """Test building execution code snippet with secrets."""
    import base64
    import json

    executable_code = ExecutableCode(
        code='return {"test": secrets.get("API_KEY")}',
        input_schema={},
        description="Test with secrets",
        is_active=True,
        name="test",
    )

    code = executor._build_execution_code(
        executable_code=executable_code,
        inputs={},
        store={},
        namespace={},
        secrets=sample_secrets,
    )

    # Verify secrets are correctly base64 encoded in the generated code
    expected_secrets_b64 = base64.b64encode(json.dumps(sample_secrets).encode()).decode()
    assert expected_secrets_b64 in code

    # Verify secrets are made available in sandbox namespace
    assert "sandbox_helpers.secrets" in code
    assert "secrets = sandbox_helpers.secrets" in code


def test_sanitize_sandbox_name_with_plus_sign():
    """Test sanitizing sandbox name with plus sign (common in phone numbers)."""
    name = "call-_+17027777777_JMkvtALfz8qv"
    sanitized = ModalSandboxExecutor._sanitize_sandbox_name(name)
    assert sanitized == "call-__17027777777_JMkvtALfz8qv"
    assert "+" not in sanitized
    assert "_" in sanitized


def test_sanitize_sandbox_name_valid_characters():
    """Test that valid characters are preserved."""
    name = "call-123_abc.xyz"
    sanitized = ModalSandboxExecutor._sanitize_sandbox_name(name)
    assert sanitized == name


def test_sanitize_sandbox_name_truncates_to_64_chars():
    """Test that names longer than 64 characters are truncated."""
    name = "a" * 100  # 100 'a' characters
    sanitized = ModalSandboxExecutor._sanitize_sandbox_name(name)
    assert len(sanitized) == 64
    assert sanitized == "a" * 64


def test_sanitize_sandbox_name_returns_none_when_empty():
    """Test that empty names after sanitization return None."""
    # Name with only invalid characters
    name = "+++!!!@@@###$$$"
    sanitized = ModalSandboxExecutor._sanitize_sandbox_name(name)
    assert sanitized is None


def test_sanitize_sandbox_name_various_invalid_chars():
    """Test sanitizing names with various invalid characters."""
    name = "test@name#with$special%chars&more"
    sanitized = ModalSandboxExecutor._sanitize_sandbox_name(name)
    assert sanitized == "test_name_with_special_chars_more"
    assert "@" not in sanitized
    assert "#" not in sanitized
    assert "$" not in sanitized
    assert "%" not in sanitized
    assert "&" not in sanitized


def test_sanitize_sandbox_name_preserves_valid_special_chars():
    """Test that valid special characters (dash, period, underscore) are preserved."""
    name = "test-name_with.periods"
    sanitized = ModalSandboxExecutor._sanitize_sandbox_name(name)
    assert sanitized == name
    assert "-" in sanitized
    assert "_" in sanitized
    assert "." in sanitized


def test_sanitize_sandbox_name_empty_string():
    """Test that empty string returns None."""
    sanitized = ModalSandboxExecutor._sanitize_sandbox_name("")
    assert sanitized is None


def test_sanitize_sandbox_name_integration_with_init():
    """Test that sanitization works when creating executor with invalid name."""
    executor = ModalSandboxExecutor(name="call-+123456789")
    # The name should be sanitized in __init__
    assert executor._name == "call-_123456789"
    assert "+" not in executor._name


def test_sanitize_sandbox_name_none_passed_to_init():
    """Test that None name passed to init results in None."""
    executor = ModalSandboxExecutor(name=None)
    assert executor._name is None
