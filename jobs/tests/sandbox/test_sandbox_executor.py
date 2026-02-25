"""Unit tests for SandboxExecutor using mocked Modal API."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sandbox.sandbox_executor import SandboxExecutor


@pytest.fixture
def executor():
    """Create a SandboxExecutor instance."""
    return SandboxExecutor(name="test-sandbox-123")


@pytest.mark.asyncio
async def test_init_creates_new_sandbox(executor, mock_modal_sandbox):
    """Test successful sandbox creation when lookup fails."""
    with (
        patch("sandbox.sandbox_executor.modal.Sandbox.from_name") as mock_from_name,
        patch("sandbox.sandbox_executor.modal.Sandbox.create") as mock_create,
        patch("sandbox.sandbox_executor.app", MagicMock()),
        patch("sandbox.sandbox_executor.image", MagicMock()),
    ):
        # Simulate sandbox not found
        mock_from_name.aio = AsyncMock(
            side_effect=Exception("NotFoundError")
        )
        mock_create.aio = AsyncMock(return_value=mock_modal_sandbox)

        result = await executor.init()

        assert result is True
        assert executor._sandbox_initialized is True
        assert executor._sandbox == mock_modal_sandbox
        assert executor._was_created is True
        mock_create.aio.assert_called_once()


@pytest.mark.asyncio
async def test_init_reuses_existing_sandbox(executor, mock_modal_sandbox):
    """Test sandbox reuse when existing sandbox is found."""
    with (
        patch("sandbox.sandbox_executor.modal.Sandbox.from_name") as mock_from_name,
        patch("sandbox.sandbox_executor.app", MagicMock()),
    ):
        mock_from_name.aio = AsyncMock(return_value=mock_modal_sandbox)

        result = await executor.init()

        assert result is True
        assert executor._sandbox_initialized is True
        assert executor._sandbox == mock_modal_sandbox
        assert executor._was_created is False
        mock_from_name.aio.assert_called_once()


@pytest.mark.asyncio
async def test_init_failure(executor):
    """Test sandbox initialization failure returns False."""
    with (
        patch("sandbox.sandbox_executor.modal.Sandbox.from_name") as mock_from_name,
        patch("sandbox.sandbox_executor.modal.Sandbox.create") as mock_create,
        patch("sandbox.sandbox_executor.app", MagicMock()),
        patch("sandbox.sandbox_executor.image", MagicMock()),
    ):
        # Both lookup and create fail
        mock_from_name.aio = AsyncMock(side_effect=Exception("NotFoundError"))
        mock_create.aio = AsyncMock(side_effect=Exception("Failed to create"))

        result = await executor.init()

        assert result is False
        assert executor._sandbox_initialized is False
        assert executor._sandbox is None


@pytest.mark.asyncio
async def test_execute_success(executor, mock_modal_sandbox):
    """Test successful code execution."""
    executor._sandbox = mock_modal_sandbox
    executor._sandbox_initialized = True

    code = 'return {"result": "success"}'
    variables = {"analysis": {"sentiment": "happy"}, "tags": []}

    result, success = await executor.execute(code=code, variables=variables)

    assert success is True
    assert isinstance(result, dict)
    assert result.get("result") == "success"
    mock_modal_sandbox.exec.aio.assert_called_once()


@pytest.mark.asyncio
async def test_execute_not_initialized():
    """Test execute raises error when sandbox not initialized."""
    executor = SandboxExecutor(name="test")

    with pytest.raises(RuntimeError, match="Sandbox not initialized"):
        await executor.execute(code="return {}", variables={})


@pytest.mark.asyncio
async def test_execute_with_exit_code_error(executor, mock_modal_sandbox):
    """Test execution with non-zero exit code returns failure."""
    executor._sandbox = mock_modal_sandbox
    executor._sandbox_initialized = True

    # Mock process to return error
    process = MagicMock()
    process.wait = MagicMock()
    process.wait.aio = AsyncMock(return_value=1)  # Non-zero exit code
    process.stdout = MagicMock()
    process.stdout.read = MagicMock()
    process.stdout.read.aio = AsyncMock(return_value="")
    process.stderr = MagicMock()
    process.stderr.read = MagicMock()
    process.stderr.read.aio = AsyncMock(return_value="Error: something failed")

    mock_modal_sandbox.exec.aio = AsyncMock(return_value=process)

    result, success = await executor.execute(
        code="raise Exception('error')",
        variables={}
    )

    assert success is False
    assert "_error" in result
    assert "something failed" in result["_error"]


@pytest.mark.asyncio
async def test_parse_output_success(executor):
    """Test parsing successful output."""
    stdout = '{"key": "value"}\n'
    stderr = ""
    exit_code = 0
    original_variables = {"analysis": {"sentiment": "happy"}}

    result, success = executor._parse_output(
        stdout=stdout,
        stderr=stderr,
        exit_code=exit_code,
        original_variables=original_variables
    )

    assert success is True
    assert result.get("key") == "value"
    assert "logs" in result


@pytest.mark.asyncio
async def test_parse_output_with_logs(executor):
    """Test parsing output with log lines."""
    log_line = '{"level": "INFO", "msg": "Processing data"}'
    result_line = '{"result": "success"}'
    stdout = f'{log_line}\n{result_line}\n'
    stderr = ""
    exit_code = 0

    result, success = executor._parse_output(
        stdout=stdout,
        stderr=stderr,
        exit_code=exit_code,
        original_variables={}
    )

    assert success is True
    assert "logs" in result
    assert len(result["logs"]) == 1
    assert result["logs"][0].level == "INFO"
    assert result["logs"][0].msg == "Processing data"


@pytest.mark.asyncio
async def test_parse_output_with_stderr(executor):
    """Test parsing output with stderr errors."""
    stdout = '{"result": "value"}\n'
    stderr = "Warning: deprecated function used"
    exit_code = 0

    result, success = executor._parse_output(
        stdout=stdout,
        stderr=stderr,
        exit_code=exit_code,
        original_variables={}
    )

    assert success is True
    assert "logs" in result
    # Stderr should be added as error log
    assert any(log.level == "ERROR" for log in result["logs"])


@pytest.mark.asyncio
async def test_parse_output_error(executor):
    """Test parsing output with error exit code."""
    stdout = ""
    stderr = "Traceback (most recent call last):\n  File ...\nKeyError: 'missing_key'"
    exit_code = 1
    original_variables = {"test": "value"}

    result, success = executor._parse_output(
        stdout=stdout,
        stderr=stderr,
        exit_code=exit_code,
        original_variables=original_variables
    )

    assert success is False
    assert "_error" in result
    assert "KeyError" in result["_error"]
    assert result.get("test") == "value"  # Original variables preserved


def test_sanitize_sandbox_name_with_plus_sign():
    """Test sanitizing sandbox name with plus sign (common in phone numbers)."""
    name = "call-+17027777777_JMkvtALfz8qv"
    sanitized = SandboxExecutor._sanitize_sandbox_name(name)
    assert sanitized == "call-_17027777777_JMkvtALfz8qv"
    assert "+" not in sanitized


def test_sanitize_sandbox_name_valid_characters():
    """Test that valid characters are preserved."""
    name = "session-123_abc.xyz"
    sanitized = SandboxExecutor._sanitize_sandbox_name(name)
    assert sanitized == name


def test_sanitize_sandbox_name_truncates_to_64_chars():
    """Test that names longer than 64 characters are truncated."""
    name = "a" * 100
    sanitized = SandboxExecutor._sanitize_sandbox_name(name)
    assert len(sanitized) == 64
    assert sanitized == "a" * 64


def test_sanitize_sandbox_name_raises_on_invalid():
    """Test that invalid names raise ValueError."""
    # Name with only invalid characters becomes all underscores
    name = "+++!!!@@@###$$$"
    with pytest.raises(ValueError, match="Invalid sandbox name"):
        SandboxExecutor._sanitize_sandbox_name(name)


def test_sanitize_sandbox_name_various_invalid_chars():
    """Test sanitizing names with various invalid characters."""
    name = "test@name#with$special%chars&more"
    sanitized = SandboxExecutor._sanitize_sandbox_name(name)
    assert sanitized == "test_name_with_special_chars_more"
    assert "@" not in sanitized
    assert "#" not in sanitized


def test_sanitize_sandbox_name_preserves_valid_special_chars():
    """Test that valid special characters (dash, period, underscore) are preserved."""
    name = "test-name_with.periods"
    sanitized = SandboxExecutor._sanitize_sandbox_name(name)
    assert sanitized == name
    assert "-" in sanitized
    assert "_" in sanitized
    assert "." in sanitized


def test_sanitize_sandbox_name_empty_string():
    """Test that empty string raises ValueError."""
    with pytest.raises(ValueError, match="Invalid sandbox name"):
        SandboxExecutor._sanitize_sandbox_name("")


def test_build_execution_code(executor):
    """Test building execution code with variables."""
    code = 'return {"custom_field": analysis["sentiment"]}'
    variables = {
        "analysis": {"sentiment": "happy"},
        "tags": ["resolved"],
        "custom_fields": []
    }

    execution_code = executor._build_execution_code(code, variables)

    # Check that variables are injected
    assert "analysis" in execution_code
    assert "tags" in execution_code
    assert "custom_fields" in execution_code
    # Check imports
    assert "import json" in execution_code
    assert "import asyncio" in execution_code
    assert "import httpx" in execution_code
    # Check user code is wrapped
    assert "async def _wrapped_async_code" in execution_code


def test_build_execution_code_empty():
    """Test building execution code with empty code."""
    executor = SandboxExecutor(name="test")

    execution_code = executor._build_execution_code("", {})

    # Should have fallback "return {}"
    assert "return {}" in execution_code


def test_executor_initialization_with_custom_timeouts():
    """Test executor can be initialized with custom timeouts."""
    executor = SandboxExecutor(
        name="test-custom",
        timeout=600,
        idle_timeout=120
    )

    assert executor._name == "test-custom"
    assert executor._timeout == 600
    assert executor._idle_timeout == 120


def test_executor_initialization_with_defaults():
    """Test executor uses default timeouts when not specified."""
    executor = SandboxExecutor(name="test-defaults")

    assert executor._timeout == 300  # DEFAULT_TIMEOUT
    assert executor._idle_timeout == 60  # DEFAULT_IDLE_TIMEOUT
