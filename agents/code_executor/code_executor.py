import asyncio
import json
import logging
import traceback
import uuid
from contextlib import suppress
from typing import Any

import httpx
from shared.utils.secrets import redact_secrets, redact_secrets_recursive

from agents.base.types import ExecutableCode
from code_executor.modal_sandbox_executor import ModalSandboxExecutor
from code_executor.sandbox_helpers import get_value_recursive
from constants import CUSTOM_TRANSFER_CODE_NAME
from logger import GlobalLogger
from store.pydantic_model_generator import generate_pydantic_model
from tools.types import ToolCallResponse

_WRAPPED_CODE = """
async def _wrapped_async_code({variables_str}):
{code}
"""

DEFAULT_NAMESPACE = {"json": json, "httpx": httpx, "asyncio": asyncio}


class ListHandler(logging.Handler):
    """Handler that appends log records to a provided list."""

    def __init__(self, buffer: list[dict[str, str]]):
        super().__init__()
        self.buffer = buffer

    def emit(self, record: logging.LogRecord):
        self.buffer.append({"level": record.levelname, "msg": record.getMessage()})


class CodeExecutor:
    def __init__(
        self,
        code: str,
        variables: dict[str, Any],
        namespace: dict[str, Any] | None = None,
        secrets: dict[str, str] | None = None,
    ):
        # Update each line of the code to have a tab in front of it
        # Code should be saved to DB with no leading tabs
        if code == "":
            code = "return {}"
        self.code = "\n".join([f"\t{line}" for line in code.split("\n")])
        self.variables = variables
        self._namespace = {**DEFAULT_NAMESPACE, **(namespace or {})}
        self._secrets = secrets or {}

    async def execute(self) -> tuple[dict[str, Any], bool]:
        # Wrap the code in an async function
        variables_str = ", ".join(list(self.variables.keys()))
        wrapped_code = _WRAPPED_CODE.format(code=self.code, variables_str=variables_str)
        GlobalLogger.info(f"Executing code: {wrapped_code}")

        # Capture log lines
        captured_logs: list[dict[str, str]] = []

        try:
            # -----------------------
            # Create per-execution isolated logger
            # -----------------------
            exec_logger = logging.getLogger(f"code_executor.{uuid.uuid4().hex}")
            exec_logger.setLevel(logging.INFO)
            list_handler = ListHandler(captured_logs)
            exec_logger.addHandler(list_handler)
            exec_logger.propagate = False

            # custom_print funnels into exec_logger at INFO
            def custom_print(*args, **kwargs):
                msg = kwargs.get("sep", " ").join(map(str, args))
                if msg or kwargs.get("end", "\n") != "\n":
                    exec_logger.info(msg)

            # Combine namespace with variables and add some helper functions
            local_namespace = {
                **self._namespace,
                **self.variables,
                "get_value_recursive": get_value_recursive,
                "print": custom_print,  # Override print to capture logs
                "logger": exec_logger,  # Provide logger directly
                "secrets": self._secrets,  # Team secrets dictionary
            }

            # Execute the wrapped code to define the async function
            exec(wrapped_code, local_namespace)
            # Run the async function
            result = await local_namespace.get("_wrapped_async_code")(**self.variables)
            GlobalLogger.info(
                f"Result from executing code: {redact_secrets(str(result), self._secrets)}"
            )

            if result is None:
                result = {}

            # Redact secrets from captured logs to match sandbox behavior
            redacted_logs = redact_secrets_recursive(captured_logs, self._secrets)

            # Redact secrets from result values
            redacted_result = redact_secrets_recursive(result, self._secrets)

            # Attach captured logs
            redacted_result["logs"] = redacted_logs

            # Order matters here, results should override variables
            return {**self.variables, **redacted_result}, True

        except Exception as e:
            _, lineno, func, _ = traceback.extract_tb(e.__traceback__)[-1]
            exc_only = "".join(traceback.format_exception_only(type(e), e)).strip()

            # Redact secrets from exception message to prevent leaking secrets
            # (e.g., if user code does `raise ValueError(secrets['API_KEY'])`)
            redacted_exc = redact_secrets(exc_only, self._secrets)

            # Only include the error message and line number. Don't include the traceback bc customer doesn't need to see it.
            short_err = f"{redacted_exc} (line {lineno})"
            GlobalLogger.error(f"Error executing code: in {func}: {short_err}")

            # Redact secrets from captured logs
            redacted_logs = redact_secrets_recursive(captured_logs, self._secrets)

            error_result = {
                **self.variables,
                "assistant_message": f"There was an error executing the code: {short_err}",
                "logs": redacted_logs,
            }

            return error_result, False
        finally:
            # Detach our handler to avoid leaks
            with suppress(Exception):
                exec_logger.removeHandler(list_handler)

    @staticmethod
    async def run_executable_code(
        executable_code: ExecutableCode,
        variables: dict[str, Any],
        store: dict[str, Any] | None = None,
        namespace: dict[str, Any] | None = None,
        sandbox_executor: ModalSandboxExecutor | None = None,
        secrets: dict[str, str] | None = None,
    ) -> ToolCallResponse:
        """
        Run the executable code and return the result.

        If sandbox_executor is provided and initialized, uses it; otherwise falls back to local execution.

        Args:
            executable_code: The executable code block to run
            variables: Variables to pass to the code
            store: Variable store dict
            namespace: Namespace of callable functions available to the code
            sandbox_executor: Optional Modal sandbox executor
            secrets: Optional dict of secrets for interpolation and redaction
        """
        if sandbox_executor:
            try:
                return await sandbox_executor.execute(
                    executable_code=executable_code,
                    variables=variables,
                    store=store,
                    namespace=namespace or {},
                    secrets=secrets,
                )
            except Exception as e:
                GlobalLogger.error(f"Sandbox executor failed, falling back to local executor: {e}")
                # Fall through to local execution

        store: dict[str, Any] = store if store else {}
        inputs: dict[str, Any] = {**store, **variables}

        # Validate schema
        try:
            InputSchema = generate_pydantic_model(executable_code.input_schema, "InputSchema")
            _ = InputSchema(**inputs)
        except Exception as e:
            GlobalLogger.error(
                f"Error validating input schema: {e!s}, traceback: {traceback.format_exc()}"
            )
            return ToolCallResponse(
                assistant_message=f"Error calling this tool: {e!s}",
                store_updates={},
                success=False,
            )

        # Use passed secrets
        effective_secrets = secrets if secrets is not None else {}

        GlobalLogger.info(f"Running executable code with args: {inputs}")
        code_executor = CodeExecutor(
            code=executable_code.code,
            variables=inputs,
            namespace=namespace,
            secrets=effective_secrets,
        )
        # Should always return a str (Agent response) and a dict (store updates)
        response, success = await code_executor.execute()

        GlobalLogger.info(
            f"Response from executable code: {redact_secrets(str(response), secrets)}"
        )

        # Separate executor bookkeeping before building the final response
        logs: list[dict] = response.pop("logs", [])

        if executable_code.name == "initialization":
            return ToolCallResponse(
                assistant_message=f"Initialization code executed with success: {success}",
                store_updates=response,
                success=success,
                logs=logs,
            )

        # Custom transfer code only returns store_updates (reason, phone_number, ivr_input)
        # No assistant_message is needed - the result is used internally for transfer routing
        if executable_code.name == CUSTOM_TRANSFER_CODE_NAME:
            store_updates = response.get("store_updates", {})
            return ToolCallResponse(
                assistant_message="Custom transfer code executed",
                store_updates=store_updates,
                success=success,
                logs=logs,
            )

        assistant_message: str | None = response.get("assistant_message", None)
        store_updates: dict = response.get("store_updates", {})

        # Assistant message is required. store_updates is optional
        if assistant_message is None:
            GlobalLogger.critical(f"Assistant message is not found in response: {response}")
            assistant_message = "No response provided"

        return ToolCallResponse(
            assistant_message=assistant_message,
            store_updates=store_updates,
            success=success,
            logs=logs,
        )
