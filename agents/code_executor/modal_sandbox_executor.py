"""Modal sandbox executor for code execution."""

import base64
import json
import re
import time
from collections.abc import Callable
from typing import Any

import modal
from pydantic import BaseModel
from shared.utils.secrets import redact_secrets

from agents.base.types import ExecutableCode
from code_executor.modal_config import APP_NAME, SANDBOX_PROXY_NAME, app, image
from constants import CUSTOM_TRANSFER_CODE_NAME
from logger import GlobalLogger
from store.pydantic_model_generator import generate_pydantic_model
from tools.types import LLMAction, ToolCallResponse


class ParsedModalExecution(BaseModel):
    """Result of parsing Modal sandbox execution output."""

    response: ToolCallResponse
    execution_time_seconds: float | None = None


class ModalSandboxExecutor:
    """
    Modal-backed sandbox executor that executes code in isolated sandboxes.

    Creates a single sandbox in init() that is reused for all executions during
    the lifetime of the executor, and handles fallback to local CodeExecutor on failure.
    """

    def __init__(
        self,
        *,
        llm_actions: list[LLMAction] | None = None,
        name: str | None = None,
        timeout: int | None = None,
        idle_timeout: int | None = None,
    ) -> None:
        """
        Initialize Modal sandbox executor.

        Args:
            llm_actions: Optional list of LLM actions to include in namespace
            name: Optional name for the sandbox (must be unique within app).
                  Invalid characters will be sanitized to underscores.
            timeout: Optional timeout in seconds (max 24 hours = 86400). Defaults to 5 minutes.
            idle_timeout: Optional idle timeout in seconds. The amount of time in seconds that
                         a sandbox can be idle before being terminated.

        Note:
            Proxy configuration is automatically loaded from modal_config.SANDBOX_PROXY_NAME.
            In production (main environment), this will use the "Sandbox" proxy.
        """
        self._llm_actions = llm_actions or []
        self._closed = False
        self._sandbox: modal.Sandbox | None = None
        self._sandbox_initialized = False
        self._name = self._sanitize_sandbox_name(name)
        self._timeout = timeout
        self._idle_timeout = idle_timeout
        self._input_schema_cache: dict[str, type] = {}

    @staticmethod
    def _sanitize_sandbox_name(name: str | None) -> str | None:
        """
        Sanitize sandbox name to comply with Modal requirements.

        Modal allows: alphanumeric, dashes, periods, underscores
        Max length: 64 characters

        Args:
            name: Original sandbox name

        Returns:
            Sanitized name with invalid characters replaced by underscores, or None if empty/None
        """
        # Return None if name is None or empty
        if not name:
            return None

        # Replace any character that's not alphanumeric, dash, period, or underscore with underscore
        sanitized = re.sub(r"[^a-zA-Z0-9._-]", "_", name)

        # Truncate to 64 characters (Modal limit)
        if len(sanitized) > 64:
            sanitized = sanitized[:64]

        # If name contains only underscores (no alphanumeric, dash, or period), return None
        # This handles cases where all characters were invalid and replaced with underscores
        if re.match(r"^_+$", sanitized):
            return None

        # If name becomes empty after sanitization, return None
        if not sanitized:
            return None

        return sanitized

    async def init(self) -> None:
        """Initialize sandbox connection by creating or reusing a Modal sandbox."""

        if self._closed:
            GlobalLogger.warning("ModalSandboxExecutor is closed, cannot initialize sandbox")
            return

        start_time = time.perf_counter()
        try:
            GlobalLogger.info(
                f"Creating Modal sandbox for code execution (name={self._name}, timeout={self._timeout}s, idle_timeout={self._idle_timeout}s, proxy={SANDBOX_PROXY_NAME})"
            )
            create_kwargs = {
                "app": app,
                "image": image,
                "verbose": True,
                "name": self._name,
                "timeout": self._timeout,
                "idle_timeout": self._idle_timeout,
            }

            # Remove None values to avoid passing them to Modal API
            create_kwargs = {k: v for k, v in create_kwargs.items() if v is not None}

            if SANDBOX_PROXY_NAME:
                create_kwargs["proxy"] = modal.Proxy.from_name(SANDBOX_PROXY_NAME)

            if self._name:
                try:
                    sandbox = await modal.Sandbox.from_name.aio(
                        app_name=APP_NAME,
                        name=self._name,
                    )
                    self._sandbox = sandbox
                    self._sandbox_initialized = True
                    elapsed_time = time.perf_counter() - start_time
                    GlobalLogger.info(
                        "Reused existing Modal sandbox",
                        extra={
                            "duration_seconds": elapsed_time,
                            "name": self._name,
                        },
                    )
                    return
                except modal.exception.NotFoundError:
                    pass

            self._sandbox = await modal.Sandbox.create.aio(**create_kwargs)
            self._sandbox_initialized = True
            elapsed_time = time.perf_counter() - start_time
            GlobalLogger.info(
                "Modal sandbox created successfully",
                extra={
                    "duration_seconds": elapsed_time,
                    "name": self._name,
                    "timeout": self._timeout,
                    "idle_timeout": self._idle_timeout,
                },
            )
        except Exception as e:
            elapsed_time = time.perf_counter() - start_time
            GlobalLogger.error(
                f"Failed to create Modal sandbox in init(), will fallback to local executor: {e}",
                extra={
                    "duration_seconds": elapsed_time,
                    "name": self._name,
                    "timeout": self._timeout,
                    "idle_timeout": self._idle_timeout,
                },
            )
            self._sandbox_initialized = False
            # Don't raise - allow fallback to local executor

    async def close(self) -> None:
        """Cleanup sandbox resources."""
        self._closed = True
        if not self._sandbox:
            try:
                self._sandbox = await modal.Sandbox.from_name.aio(
                    app_name=APP_NAME,
                    name=self._name,
                )
            except modal.exception.NotFoundError:
                return

        close_start_time = time.perf_counter()
        try:
            await self._sandbox.terminate.aio()
            elapsed_time = time.perf_counter() - close_start_time
            GlobalLogger.info(
                "Modal sandbox terminated",
                extra={"duration_seconds": elapsed_time, "name": self._name},
            )
        except Exception as e:
            elapsed_time = time.perf_counter() - close_start_time
            GlobalLogger.error(
                f"Error terminating Modal sandbox: {e}",
                extra={"duration_seconds": elapsed_time, "name": self._name},
            )
        finally:
            self._sandbox = None
            self._sandbox_initialized = False

    def _serialize_actions_to_json_str(self, actions: list[LLMAction]) -> str:
        """Serialize LLM actions to JSON string for registration."""
        if not actions:
            return "{}"
        actions_dict = {}
        for action in actions:
            actions_dict[action.name] = {
                "name": action.name,
                "method": action.method.value
                if hasattr(action.method, "value")
                else str(action.method),
                "url": action.url or "",
                "headers": [{"key": h.key, "value": h.value} for h in (action.headers or [])],
                "input_schema": action.input_schema or {},
            }
        return json.dumps(actions_dict)

    def _serialize_namespace_to_code(self, namespace: dict[str, Callable]) -> str:
        """
        Generate code to import helper functions and register actions.

        The sandbox_helpers.py file is added to the Modal image and contains
        all the preset helper functions (logger, get_value_recursive, etc.)
        """
        code = """
# Import helper functions from sandbox_helpers module
import sys
sys.path.insert(0, '/root')
import sandbox_helpers
from sandbox_helpers import (
    logger,
    get_value_recursive,
    safe_interpolate,
    register_actions,
)

# Make helpers available in global namespace
globals().update({
    'logger': sandbox_helpers.logger,
    'get_value_recursive': sandbox_helpers.get_value_recursive,
    'safe_interpolate': sandbox_helpers.safe_interpolate,
    'secrets': sandbox_helpers.secrets,
})
"""
        # Register actions if we have any
        if self._llm_actions:
            actions_json_str = self._serialize_actions_to_json_str(self._llm_actions)
            GlobalLogger.info(f"Actions JSON string: {actions_json_str}")
            code += f"\n# Register LLM actions\nregister_actions({actions_json_str!r}, globals())\n"

        return code

    def _build_execution_code(
        self,
        executable_code: ExecutableCode,
        inputs: dict[str, Any],
        store: dict[str, Any],
        namespace: dict[str, Callable],
        secrets: dict[str, str] | None = None,
    ) -> str:
        """
        Build full code snippet with namespace, store injection, and user code.

        Note: Since we can't easily serialize async callables, we'll need to
        include the namespace serialization logic here. For now, we'll build
        a code snippet that includes the user code wrapped in an async function.

        Args:
            executable_code: The executable code block to run
            inputs: Combined store and variables dict
            store: Variable store dict
            namespace: Namespace of callable functions available to the code
            secrets: Optional dict of secrets for interpolation
        """
        # Use base64 encoding to safely embed JSON in generated code.
        # This avoids all string escaping issues (raw strings break on ''',
        # and double-encoding has edge cases). Base64 is completely safe.
        inputs_b64 = base64.b64encode(json.dumps(inputs).encode()).decode()
        store_b64 = base64.b64encode(json.dumps(store).encode()).decode()
        secrets_b64 = base64.b64encode(json.dumps(secrets or {}).encode()).decode()

        # Get user code and indent it
        user_code = executable_code.code or "return {}"
        indented_code = "\n".join(["    " + line for line in user_code.splitlines()])

        # Build variable names string
        variables_str = ", ".join(inputs.keys())

        # Build the full execution code
        # Note: Namespace serialization is simplified - in practice, LLM actions
        # would need to be serialized as HTTP call code, which is complex.
        # For now, we'll include basic helpers and the user code.
        namespace_code = self._serialize_namespace_to_code(namespace)

        return f"""
{namespace_code}

# Per-run store injection (update the global store from sandbox_helpers)
import json
import asyncio
import httpx
import time
import base64
sandbox_helpers.store = json.loads(base64.b64decode('{store_b64}').decode())
store = sandbox_helpers.store

# Per-run secrets injection (update the global secrets from sandbox_helpers)
sandbox_helpers.secrets = json.loads(base64.b64decode('{secrets_b64}').decode())
secrets = sandbox_helpers.secrets

# User code wrapped in async function
async def _wrapped_async_code({variables_str}):
{indented_code}

# Execute the wrapped code with timing
__inputs__ = json.loads(base64.b64decode('{inputs_b64}').decode())
__execution_start__ = time.perf_counter()
__result__ = asyncio.run(_wrapped_async_code(**__inputs__))
__execution_elapsed__ = time.perf_counter() - __execution_start__
__result__ = __result__ if __result__ is not None else {{}}

# Validate result is a dict and add execution timing
if not isinstance(__result__, dict):
    raise TypeError(f"Expected dict result, got {{type(__result__).__name__}}")
__result__['_execution_time_seconds'] = __execution_elapsed__

# Print result as JSON for capture
print(json.dumps(__result__))
"""

    async def _parse_modal_response(
        self,
        code_name: str,
        stdout: str,
        stderr: str,
        exit_code: int,
        secrets: dict[str, str] | None = None,
    ) -> ParsedModalExecution:
        """Parse Modal execution output into ToolCallResponse format.

        Args:
            code_name: Name of the executable code (e.g., "initialization", "custom_transfer_code")
            stdout: Standard output from the sandbox
            stderr: Standard error from the sandbox
            exit_code: Exit code from the sandbox
            secrets: Optional dict of secrets for redaction

        Returns:
            ParsedModalExecution containing the response and execution time.
        """
        # Redact secrets from stdout/stderr before processing
        stdout = redact_secrets(stdout, secrets or {})
        stderr = redact_secrets(stderr, secrets or {})

        logs_list: list[dict[str, str]] = []

        # Parse logs from stdout/stderr
        # Look for JSON log entries or treat lines as plain text logs
        for line in stdout.split("\n"):
            if not line.strip():
                continue
            try:
                # Try to parse as JSON log entry
                log_entry = json.loads(line)
                if isinstance(log_entry, dict) and "level" in log_entry and "msg" in log_entry:
                    logs_list.append(log_entry)
            except json.JSONDecodeError:
                # Not JSON, treat as plain text
                logs_list.append({"level": "INFO", "msg": line})

        # Add stderr as error logs
        if stderr:
            logs_list.extend(
                {"level": "ERROR", "msg": line} for line in stderr.split("\n") if line.strip()
            )

        # Error path: exit_code != 0
        if exit_code != 0:
            error_msg = stderr or stdout or f"Execution failed with exit code {exit_code}"
            logs_list.append({"level": "ERROR", "msg": f"Execution error: {error_msg}"})
            return ParsedModalExecution(
                response=ToolCallResponse(
                    assistant_message=f"There was an error executing the code: {error_msg}",
                    store_updates={},
                    success=False,
                    logs=logs_list,
                ),
                execution_time_seconds=None,
            )

        # Success path: parse JSON result from stdout
        # Last line should be the JSON result from print(json.dumps(__result__))
        try:
            result_lines = stdout.strip().split("\n")
            payload: dict[str, Any] = {}

            # Extract the last line only (where we print the result JSON)
            if result_lines:
                last_line = result_lines[-1].strip()
                if last_line:
                    payload = json.loads(last_line)

            # Extract execution time from payload (added by sandbox timing code)
            execution_time_seconds = payload.pop("_execution_time_seconds", None)

            # If this is initialization code, return the payload as is
            if code_name == "initialization":
                return ParsedModalExecution(
                    response=ToolCallResponse(
                        assistant_message="Initialization code executed successfully",
                        store_updates=payload,
                        success=True,
                        logs=logs_list,
                    ),
                    execution_time_seconds=execution_time_seconds,
                )

            # Custom transfer code only returns store_updates (reason, phone_number, ivr_input)
            # No assistant_message is needed - the result is used internally for transfer routing
            if code_name == CUSTOM_TRANSFER_CODE_NAME:
                store_updates = payload.get("store_updates", {})
                return ParsedModalExecution(
                    response=ToolCallResponse(
                        assistant_message="Custom transfer code executed",
                        store_updates=store_updates,
                        success=True,
                        logs=logs_list,
                    ),
                    execution_time_seconds=execution_time_seconds,
                )

            # If no JSON found, raise an error
            if not payload:
                raise ValueError("No JSON found in the result")

            assistant_message = payload.get("assistant_message") or "No response provided"
            store_updates = payload.get("store_updates", {})

            return ParsedModalExecution(
                response=ToolCallResponse(
                    assistant_message=assistant_message,
                    store_updates=store_updates,
                    success=True,
                    logs=logs_list,
                ),
                execution_time_seconds=execution_time_seconds,
            )
        except Exception as e:
            GlobalLogger.error(f"Failed to parse Modal execution result: {e}")
            return ParsedModalExecution(
                response=ToolCallResponse(
                    assistant_message=stdout or "No response provided",
                    store_updates={},
                    success=True,
                    logs=logs_list,
                ),
                execution_time_seconds=None,
            )

    def _validate_inputs(
        self, executable_code: ExecutableCode, inputs: dict[str, Any]
    ) -> ToolCallResponse | None:
        """Validate inputs against executable code schema."""
        try:
            # Cache Pydantic model by executable code name to avoid regenerating
            code_name = executable_code.name or "unknown"

            if code_name not in self._input_schema_cache:
                InputSchema = generate_pydantic_model(executable_code.input_schema, "InputSchema")
                self._input_schema_cache[code_name] = InputSchema
            else:
                InputSchema = self._input_schema_cache[code_name]

            _ = InputSchema(**inputs)
            return None
        except Exception as e:
            GlobalLogger.critical(f"Error validating input schema: {e}")
            return ToolCallResponse(
                assistant_message=f"Error calling this tool: {e!s}",
                store_updates={},
                success=False,
                logs=[],
            )

    async def execute(
        self,
        *,
        executable_code: ExecutableCode,
        variables: dict[str, Any],
        store: dict[str, Any] | None = None,
        namespace: dict[str, Any] | None = None,
        secrets: dict[str, str] | None = None,
    ) -> ToolCallResponse:
        """
        Execute code in Modal sandbox.

        Uses the sandbox created in init() for all executions.

        Args:
            executable_code: The executable code block to run
            variables: Variables to pass to the code
            store: Variable store dict
            namespace: Namespace of callable functions available to the code
            secrets: Optional dict of secrets for interpolation and redaction
        """
        # Check if sandbox is available
        if self._closed:
            raise RuntimeError("ModalSandboxExecutor is closed")
        if not self._sandbox_initialized:
            raise RuntimeError("Modal sandbox not initialized")
        if self._sandbox is None:
            raise RuntimeError("Modal sandbox is None")

        # Validate inputs
        store_dict: dict[str, Any] = store or {}
        inputs: dict[str, Any] = {**store_dict, **(variables or {})}

        invalid = self._validate_inputs(executable_code, inputs)
        if invalid is not None:
            return invalid

        # Build code snippet
        code = self._build_execution_code(
            executable_code, inputs, store_dict, namespace or {}, secrets
        )

        # Execute using the pre-created sandbox
        exec_start_time = time.perf_counter()
        GlobalLogger.info(f"Executing code in Modal sandbox: {executable_code.name}")
        process = await self._sandbox.exec.aio("python3", "-c", code)
        exit_code = await process.wait.aio()

        # Read output
        stdout = await process.stdout.read.aio()
        stderr = await process.stderr.read.aio()

        exec_elapsed_time = time.perf_counter() - exec_start_time

        # Parse response and get execution time
        parsed = await self._parse_modal_response(
            executable_code.name, stdout, stderr, exit_code, secrets
        )

        log_extra = {
            "total_duration_seconds": exec_elapsed_time,
            "exit_code": exit_code,
            "code_name": executable_code.name,
        }
        if parsed.execution_time_seconds is not None:
            log_extra["sandbox_execution_time_seconds"] = parsed.execution_time_seconds
            log_extra["network_overhead_seconds"] = (
                exec_elapsed_time - parsed.execution_time_seconds
            )

        GlobalLogger.info(
            "Modal sandbox execution completed",
            extra=log_extra,
        )
        return parsed.response
