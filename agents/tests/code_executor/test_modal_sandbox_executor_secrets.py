"""Unit tests for ModalSandboxExecutor secret handling.

Note: TeamSecretsManager tests have been moved to tests/utils/test_secrets_manager.py
since secrets management is now decoupled from the executor.
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from code_executor.modal_sandbox_executor import ModalSandboxExecutor


@pytest.fixture
def sample_secrets():
    """Sample team secrets for testing."""
    return {
        "API_KEY": "sk-12345-secret-value",
        "DB_PASSWORD": "super_secret_password",
        "SHORT": "x",
    }


@pytest.fixture
def mock_modal_sandbox():
    """Create a mock Modal sandbox with .aio() methods."""
    sandbox = MagicMock()
    process = MagicMock()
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


class TestModalSandboxExecutorSecrets:
    """Tests for secret handling in ModalSandboxExecutor.

    In the current architecture, secrets are passed to execute(), _build_execution_code(),
    and _parse_modal_response() methods rather than being stored on the executor itself.
    """

    @pytest.mark.asyncio
    async def test_parse_modal_response_redacts_secrets_in_stdout(self, sample_secrets):
        """Secrets in stdout are redacted before processing when passed to _parse_modal_response."""
        executor = ModalSandboxExecutor()

        stdout = 'Using API key: sk-12345-secret-value\n{"assistant_message": "done", "store_updates": {}}'
        stderr = ""
        exit_code = 0

        result = await executor._parse_modal_response("test", stdout, stderr, exit_code, secrets=sample_secrets)

        # The response should be processed, but any logs containing the secret should be redacted
        assert result.response.success is True
        # Check that logs don't contain raw secret values
        for log in result.response.logs:
            assert "sk-12345-secret-value" not in log.get("msg", "")
            # Should contain redacted version instead
            if "API key" in log.get("msg", ""):
                assert "[REDACTED:API_KEY]" in log.get("msg", "")

    @pytest.mark.asyncio
    async def test_parse_modal_response_redacts_secrets_in_stderr(self, sample_secrets):
        """Secrets in stderr are redacted before processing when passed to _parse_modal_response."""
        executor = ModalSandboxExecutor()

        stdout = '{"assistant_message": "done", "store_updates": {}}'
        stderr = "Error: authentication failed with password super_secret_password"
        exit_code = 0

        result = await executor._parse_modal_response("test", stdout, stderr, exit_code, secrets=sample_secrets)

        # Check that stderr logs don't contain raw secret values
        for log in result.response.logs:
            assert "super_secret_password" not in log.get("msg", "")
            if "password" in log.get("msg", "").lower():
                assert "[REDACTED:DB_PASSWORD]" in log.get("msg", "")

    @pytest.mark.asyncio
    async def test_parse_modal_response_without_secrets(self):
        """_parse_modal_response works without secrets (no redaction needed)."""
        executor = ModalSandboxExecutor()

        stdout = 'Some output\n{"assistant_message": "done", "store_updates": {}}'
        stderr = ""
        exit_code = 0

        result = await executor._parse_modal_response("test", stdout, stderr, exit_code)

        # The response should be processed
        assert result.response.success is True
        assert result.response.assistant_message == "done"

    @pytest.mark.asyncio
    async def test_secrets_injected_into_build_execution_code(self, sample_secrets):
        """Secrets are included in the generated execution code when passed to _build_execution_code."""
        from agents.base.types import ExecutableCode

        executor = ModalSandboxExecutor()

        executable_code = ExecutableCode(
            code='return {"test": secrets.get("API_KEY")}',
            input_schema={},
            description="Test",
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

        # The code should contain base64 encoded secrets
        import base64
        import json

        secrets_b64 = base64.b64encode(json.dumps(sample_secrets).encode()).decode()
        assert secrets_b64 in code

        # Should reference secrets in the execution code
        assert "sandbox_helpers.secrets" in code
        assert "secrets = sandbox_helpers.secrets" in code

    @pytest.mark.asyncio
    async def test_build_execution_code_without_secrets(self):
        """_build_execution_code works without secrets (empty dict injected)."""
        from agents.base.types import ExecutableCode

        executor = ModalSandboxExecutor()

        executable_code = ExecutableCode(
            code='return {"test": "value"}',
            input_schema={},
            description="Test",
            is_active=True,
            name="test",
        )

        code = executor._build_execution_code(
            executable_code=executable_code,
            inputs={},
            store={},
            namespace={},
        )

        # Should reference secrets in the execution code (empty dict)
        assert "sandbox_helpers.secrets" in code
        import base64
        import json
        empty_secrets_b64 = base64.b64encode(json.dumps({}).encode()).decode()
        assert empty_secrets_b64 in code

    @pytest.mark.asyncio
    async def test_execute_with_secrets(self, sample_secrets, mock_modal_sandbox):
        """execute() accepts secrets parameter and passes to internal methods."""
        from agents.base.types import ExecutableCode

        executor = ModalSandboxExecutor()
        executor._sandbox = mock_modal_sandbox
        executor._sandbox_initialized = True

        executable_code = ExecutableCode(
            code='return {"assistant_message": secrets.get("API_KEY", "none"), "store_updates": {}}',
            input_schema={"type": "object", "properties": {}},
            description="Test code with secrets",
            is_active=True,
            name="test_secrets",
        )

        with patch.object(executor, "_validate_inputs", return_value=None):
            result = await executor.execute(
                executable_code=executable_code,
                variables={},
                store={},
                namespace={},
                secrets=sample_secrets,
            )

        assert result.success is True
        mock_modal_sandbox.exec.aio.assert_called_once()

    @pytest.mark.asyncio
    async def test_execute_without_secrets(self, mock_modal_sandbox):
        """execute() works without secrets parameter."""
        from agents.base.types import ExecutableCode

        executor = ModalSandboxExecutor()
        executor._sandbox = mock_modal_sandbox
        executor._sandbox_initialized = True

        executable_code = ExecutableCode(
            code='return {"assistant_message": "Hello", "store_updates": {}}',
            input_schema={"type": "object", "properties": {}},
            description="Test code",
            is_active=True,
            name="test",
        )

        with patch.object(executor, "_validate_inputs", return_value=None):
            result = await executor.execute(
                executable_code=executable_code,
                variables={},
                store={},
                namespace={},
            )

        assert result.success is True
        mock_modal_sandbox.exec.aio.assert_called_once()
