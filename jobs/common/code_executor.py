import asyncio
import json
import logging
import traceback
import uuid
from typing import Any, Dict, List, Optional, Tuple
from typing import Dict as TypingDict

import httpx
from shared.utils.secrets import redact_secrets_recursive

from common.code_utils import get_value_recursive

logger = logging.getLogger(__name__)

_WRAPPED_CODE = """
async def _wrapped_async_code({variables_str}):
{code}
"""

DEFAULT_NAMESPACE = {"json": json, "httpx": httpx, "asyncio": asyncio}


class ListHandler(logging.Handler):
    """Handler that appends log records to a provided list."""

    def __init__(self, buffer: List[TypingDict[str, str]]):
        super().__init__()
        self.buffer = buffer

    def emit(self, record: logging.LogRecord):
        self.buffer.append({"level": record.levelname, "msg": record.getMessage()})


class CodeExecutor:
    def __init__(
        self,
        code: str,
        variables: Dict[str, Any],
        namespace: Dict[str, Any] = {},
        secrets: Optional[Dict[str, str]] = None,
    ):
        # Update each line of the code to have a tab in front of it
        # Code should be saved to DB with no leading tabs
        if code == "":
            code = "return {}"
        self.code = "\n".join([f"\t{line}" for line in code.split("\n")])
        self.variables = variables
        self._namespace = {**DEFAULT_NAMESPACE, **namespace}
        self._secrets = secrets or {}

    async def execute(self) -> Tuple[Dict[str, Any], bool]:
        # Wrap the code in an async function
        variables_str = ", ".join([key for key in self.variables.keys()])
        wrapped_code = _WRAPPED_CODE.format(code=self.code, variables_str=variables_str)
        logger.info(f"Executing code: {wrapped_code}")

        # Capture log lines
        captured_logs: List[TypingDict[str, str]] = []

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
                "secrets": self._secrets,
                "get_value_recursive": get_value_recursive,
                "print": custom_print,
                "logger": exec_logger,  # Provide logger directly
            }

            # Execute the wrapped code to define the async function
            exec(wrapped_code, local_namespace)
            # Run the async function
            result = await local_namespace.get("_wrapped_async_code")(**self.variables)
            logger.info(f"Return value from executing code: {result}")

            # Remove get_value_recursive from namespace before returning
            if "get_value_recursive" in local_namespace:
                del local_namespace["get_value_recursive"]

            # Add captured logs to the result
            if not isinstance(result, dict):
                result = {}

            result["logs"] = captured_logs

            # Redact secrets from results and logs
            final_result = {**self.variables, **result}
            if self._secrets:
                final_result = redact_secrets_recursive(final_result, self._secrets)

            # order matters here, results should override variables
            return final_result, True

        except Exception as e:
            filename, lineno, func, _ = traceback.extract_tb(e.__traceback__)[-1]
            exc_only = "".join(traceback.format_exception_only(type(e), e)).strip()

            # Only include the error message and line number. Don't include the traceback bc customer doesn't need to see it.
            short_err = f"{exc_only} (line {lineno})"
            logger.error(f"Error executing code: in {func}: {short_err}")

            error_result = {
                **self.variables,
                "assistant_message": f"There was an error executing the code: {short_err}",
                "logs": captured_logs,
            }

            # Redact secrets from error results
            if self._secrets:
                error_result = redact_secrets_recursive(error_result, self._secrets)

            return error_result, False
        finally:
            # Detach our handler to avoid leaks
            try:
                exec_logger.removeHandler(list_handler)
            except Exception:
                pass
