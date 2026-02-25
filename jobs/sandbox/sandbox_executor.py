"""Modal sandbox executor for post-conversation code execution.

Simplified version of agents/code_executor/modal_sandbox_executor.py,
tailored for PCC execution in jobs service.
"""

import json
import re
import time
from typing import Any, Dict, List, Optional, Tuple

import modal
from shared.utils.secrets import redact_secrets_recursive

from logger import GlobalLogger
from sandbox.config import APP_NAME, app, image
from session_analysis.session_models import LogLine

# Default timeouts for newly created sandboxes
DEFAULT_TIMEOUT = 300  # 5 minutes
DEFAULT_IDLE_TIMEOUT = 60  # 1 minute (short since PCC is quick)


class SandboxExecutor:
    """
    Modal sandbox executor for post-conversation code.

    Attempts to reuse an existing sandbox created by the agents service.
    If not found (e.g., sandbox was killed due to idle timeout), creates a new one.
    """

    def __init__(
        self,
        *,
        name: str,
        timeout: int = DEFAULT_TIMEOUT,
        idle_timeout: int = DEFAULT_IDLE_TIMEOUT,
    ) -> None:
        """
        Initialize sandbox executor.

        Args:
            name: Sandbox name (typically ticket/conversation ID).
                  Invalid characters will be sanitized to underscores.
            timeout: Timeout in seconds for newly created sandboxes.
            idle_timeout: Idle timeout in seconds for newly created sandboxes.
        """
        self._name = self._sanitize_sandbox_name(name)
        self._timeout = timeout
        self._idle_timeout = idle_timeout
        self._sandbox: Optional[modal.Sandbox] = None
        self._sandbox_initialized = False
        self._was_created = False  # Track if we created vs reused

    @staticmethod
    def _sanitize_sandbox_name(name: str) -> str:
        """
        Sanitize sandbox name to comply with Modal requirements.

        Modal allows: alphanumeric, dashes, periods, underscores
        Max length: 64 characters
        """
        sanitized = re.sub(r"[^a-zA-Z0-9._-]", "_", name)

        if len(sanitized) > 64:
            sanitized = sanitized[:64]

        if re.match(r"^_+$", sanitized) or not sanitized:
            raise ValueError(f"Invalid sandbox name: {name}")

        return sanitized

    async def init(self) -> bool:
        """
        Initialize sandbox - lookup existing or create new.

        Returns:
            True if sandbox is ready, False on failure.
        """
        start_time = time.perf_counter()

        # First, try to find an existing sandbox
        try:
            GlobalLogger.info(f"Looking up existing sandbox: {self._name}")

            self._sandbox = await modal.Sandbox.from_name.aio(
                app_name=APP_NAME,
                name=self._name,
            )
            self._sandbox_initialized = True
            self._was_created = False

            elapsed_time = time.perf_counter() - start_time
            GlobalLogger.info(
                "Reusing existing Modal sandbox",
                extra={"duration_seconds": elapsed_time, "name": self._name},
            )
            return True

        except modal.exception.NotFoundError:
            elapsed_time = time.perf_counter() - start_time
            GlobalLogger.info(
                f"No existing sandbox found, creating new one: {self._name}",
                extra={"lookup_duration_seconds": elapsed_time},
            )

        except Exception as e:
            elapsed_time = time.perf_counter() - start_time
            GlobalLogger.warning(
                f"Error looking up sandbox, will try to create: {e}",
                extra={"duration_seconds": elapsed_time, "name": self._name},
            )

        # Sandbox not found or lookup failed - create a new one
        create_start = time.perf_counter()
        try:
            GlobalLogger.info(
                f"Creating new sandbox: {self._name}",
                extra={
                    "timeout": self._timeout,
                    "idle_timeout": self._idle_timeout,
                },
            )

            self._sandbox = await modal.Sandbox.create.aio(
                app=app,
                image=image,
                name=self._name,
                timeout=self._timeout,
                idle_timeout=self._idle_timeout,
            )
            self._sandbox_initialized = True
            self._was_created = True

            elapsed_time = time.perf_counter() - create_start
            GlobalLogger.info(
                "Created new Modal sandbox",
                extra={"duration_seconds": elapsed_time, "name": self._name},
            )
            return True

        except Exception as e:
            elapsed_time = time.perf_counter() - create_start
            GlobalLogger.error(
                f"Failed to create Modal sandbox: {e}",
                extra={"duration_seconds": elapsed_time, "name": self._name},
            )
            return False

    def _build_execution_code(
        self,
        code: str,
        variables: Dict[str, Any],
        secrets: Optional[Dict[str, str]] = None,
    ) -> str:
        """
        Build full code snippet with helpers, variable injection, and user code.
        """
        # Use base64 encoding to safely embed JSON in generated code.
        # This avoids all string escaping issues (raw strings break on ''',
        # and double-encoding has edge cases). Base64 is completely safe.
        import base64
        variables_b64 = base64.b64encode(json.dumps(variables).encode()).decode()
        secrets_b64 = base64.b64encode(json.dumps(secrets or {}).encode()).decode()
        variables_str = ", ".join(variables.keys()) if variables else ""

        # Handle empty code
        user_code = code.strip() if code else "return {}"
        if not user_code:
            user_code = "return {}"
        indented_code = "\n".join(["    " + line for line in user_code.splitlines()])

        return f"""
# Import helper functions from sandbox_helpers module
import sys
sys.path.insert(0, '/root')
import sandbox_helpers
from sandbox_helpers import (
    logger,
    get_value_recursive,
    safe_interpolate,
)

# Make helpers available in global namespace
globals().update({{
    'logger': sandbox_helpers.logger,
    'get_value_recursive': sandbox_helpers.get_value_recursive,
    'safe_interpolate': sandbox_helpers.safe_interpolate,
}})

import json
import asyncio
import httpx
import time
import base64

# Inject variables
__variables__ = json.loads(base64.b64decode('{variables_b64}').decode())

# Inject secrets (available as `secrets` dict in user code)
secrets = json.loads(base64.b64decode('{secrets_b64}').decode())

# User code wrapped in async function
async def _wrapped_async_code({variables_str}):
{indented_code}

# Execute the wrapped code with timing
__execution_start__ = time.perf_counter()
__result__ = asyncio.run(_wrapped_async_code(**__variables__))
__execution_elapsed__ = time.perf_counter() - __execution_start__

# Ensure result is a dict
if __result__ is None:
    __result__ = {{}}
elif not isinstance(__result__, dict):
    __result__ = {{"_raw_result": __result__}}

# Merge variables into result (CodeExecutor behavior)
__result__ = {{**__variables__, **__result__}}

# Add execution timing
__result__['_execution_time_seconds'] = __execution_elapsed__

# Print result as JSON for capture
print(json.dumps(__result__))
"""

    def _parse_output(
        self,
        stdout: str,
        stderr: str,
        exit_code: int,
        original_variables: Dict[str, Any],
        secrets: Optional[Dict[str, str]] = None,
    ) -> Tuple[Dict[str, Any], bool]:
        """
        Parse Modal execution output into CodeExecutor-compatible format.

        Returns:
            Tuple of (result_dict, success) matching CodeExecutor interface.
        """
        logs: List[LogLine] = []

        # Parse logs from stdout (all lines except the last JSON result)
        lines = stdout.strip().split("\n") if stdout.strip() else []
        for line in lines[:-1] if lines else []:
            if not line.strip():
                continue
            try:
                log_line = LogLine(**json.loads(line))
            except Exception as e:
                GlobalLogger.warning(f"Failed to parse log line {line}: {e}")
                log_line = LogLine(level="INFO", msg=line)
            logs.append(log_line)

        # Add stderr as error logs
        if stderr:
            logs.append(LogLine(level="ERROR", msg=stderr))

        # Error path
        if exit_code != 0:
            error_msg = (
                stderr or stdout or f"Execution failed with exit code {exit_code}"
            )
            result = {**original_variables, "logs": logs, "_error": error_msg}
            # Redact secrets from error results
            if secrets:
                result = redact_secrets_recursive(result, secrets)
            return (result, False)

        # Success path: parse JSON result from last line
        try:
            if lines:
                result_line = lines[-1].strip()
                if result_line:
                    result = json.loads(result_line)
                    result.pop("_execution_time_seconds", None)
                    result["logs"] = logs
                    # Redact secrets from results
                    if secrets:
                        result = redact_secrets_recursive(result, secrets)
                    return (result, True)

            result = {**original_variables, "logs": logs}
            if secrets:
                result = redact_secrets_recursive(result, secrets)
            return (result, True)

        except json.JSONDecodeError as e:
            GlobalLogger.warning(f"Failed to parse sandbox JSON output: {e}")
            result = {**original_variables, "logs": logs, "_parse_error": str(e)}
            if secrets:
                result = redact_secrets_recursive(result, secrets)
            return (result, True)

    async def execute(
        self,
        code: str,
        variables: Dict[str, Any],
        secrets: Optional[Dict[str, str]] = None,
    ) -> Tuple[Dict[str, Any], bool]:
        """
        Execute code in the Modal sandbox.

        Args:
            code: Python code to execute (post-conversation code)
            variables: Variables to inject into code execution
            secrets: Optional dict of secrets to make available as `secrets` in code

        Returns:
            Tuple of (result_dict, success) matching CodeExecutor interface.

        Raises:
            RuntimeError: If sandbox is not initialized.
        """
        if not self._sandbox_initialized or self._sandbox is None:
            raise RuntimeError("Sandbox not initialized")

        exec_start_time = time.perf_counter()
        execution_code = self._build_execution_code(code, variables, secrets)

        GlobalLogger.info(
            f"Executing PCC in Modal sandbox: {self._name}",
            extra={"was_created": self._was_created},
        )

        process = await self._sandbox.exec.aio("python3", "-c", execution_code)
        exit_code = await process.wait.aio()

        stdout = await process.stdout.read.aio()
        stderr = await process.stderr.read.aio()

        exec_elapsed = time.perf_counter() - exec_start_time

        GlobalLogger.info(
            "Modal sandbox execution completed",
            extra={
                "duration_seconds": exec_elapsed,
                "exit_code": exit_code,
                "name": self._name,
                "was_created": self._was_created,
            },
        )

        return self._parse_output(stdout, stderr, exit_code, variables, secrets)
