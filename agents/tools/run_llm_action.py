import json
import re
import traceback
from copy import deepcopy
from typing import Any

import httpx
from shared.utils.secrets import (
    redact_secrets,
    redact_secrets_recursive,
    resolve_secret_placeholders,
)

from agents.base.utils.interpolate import safe_interpolate
from logger import GlobalLogger
from tools.types import ContentType, HTTPMethod, LLMAction


async def run_llm_action(
    action: LLMAction,
    llm_inputs: dict[str, Any],
    store: dict[str, Any] | None = None,
    secrets: dict[str, str] | None = None,
) -> tuple[dict[str, Any], bool]:
    """
    Run a specific LLMAction with the given input values.

    Args:
        action: LLMAction instance containing the action configuration
        llm_inputs: Dictionary of input values matching the data_inputs specification
        store: Optional store dict for variable interpolation
        secrets: Optional secrets dict for {{ SECRET_NAME }} placeholder resolution.
                 Should be provided by ToolManager via secrets_manager.

    Returns:
        Tuple of (response_data, success_bool)
    """
    # Track resolved secrets for log redaction
    resolved_secrets: dict[str, str] = {}

    try:
        GlobalLogger.info(f"Running action {action.name}")

        # Use secrets provided by ToolManager (via secrets_manager)
        all_secrets: dict[str, str] = secrets if secrets is not None else {}

        # Reconstruct any nested objects from flattened dot notation
        reconstructed_inputs = llm_inputs
        store_dict = store or {}

        # Override inputs that should be fetched from store
        for key in action.keys_to_fetch_from_store:
            if key in store_dict:
                reconstructed_inputs[key] = store_dict[key]

        GlobalLogger.info(f"Reconstructed inputs are {reconstructed_inputs}")

        # Prepare headers
        # 1. First resolve {{ SECRET_NAME }} patterns from pre-fetched secrets
        # 2. Then interpolate runtime variables with {single_brace} syntax
        headers: dict[str, str] = {}

        for header in action.headers:
            value = header.value
            # Resolve {{ SECRET_NAME }} patterns from pre-fetched secrets
            value, secrets_used = resolve_secret_placeholders(value, all_secrets)
            resolved_secrets.update(secrets_used)
            # Interpolate runtime variables {variable_name}
            value = safe_interpolate(value, {**reconstructed_inputs, **store_dict})
            headers[header.key] = value


        # Handle URL interpolation for variables in curly braces
        url = action.url
        remaining_inputs = deepcopy(reconstructed_inputs)

        # Find all variables in curly braces like {variable_name}
        url_variables: list[str] = re.findall(r'\{([^}]+)\}', url)
        GlobalLogger.info(f"Interpolated URL variables are {url_variables}")

        # Replace each variable in the URL with its value from inputs
        for var_name in url_variables:
            if var_name not in remaining_inputs:
                raise ValueError(f"URL variable {var_name} not found in inputs")

            # Replace the variable with its value in the UR. Ex. {variable_name} -> variable_value
            url = url.replace(f"{{{var_name}}}", str(remaining_inputs[var_name]))
            # Remove from remaining inputs since it's been used in URL
            del remaining_inputs[var_name]


        GlobalLogger.info(f"Remaining inputs are {redact_secrets_recursive(remaining_inputs, resolved_secrets)}, method is {action.method}")

        # Check if URL already contains query parameters
        has_query_params = '?' in url

        # Make the HTTP request
        async with httpx.AsyncClient() as client:
            # Redact secrets from log message
            log_msg = f"Making an API call to {url} with method {action.method}"
            GlobalLogger.info(redact_secrets(log_msg, resolved_secrets))

            if action.content_type == ContentType.FORM_URLENCODED:
                if action.method == HTTPMethod.POST:
                    response = await client.post(url, headers=headers, data=_convert_to_x_www_form_urlencoded(remaining_inputs, resolved_secrets))
                elif action.method == HTTPMethod.PUT:
                    response = await client.put(url, headers=headers, data=_convert_to_x_www_form_urlencoded(remaining_inputs, resolved_secrets))
                else:
                    raise ValueError(f"Unsupported HTTP method for content type {action.content_type}: {action.method}")

            else:
                if action.method == HTTPMethod.GET:
                    # If URL already has query parameters, don't add them again
                    if has_query_params:
                        response = await client.get(url, headers=headers)
                    else:
                        response = await client.get(url, headers=headers, params=remaining_inputs)
                elif action.method == HTTPMethod.POST:
                    response = await client.post(url, headers=headers, json=remaining_inputs)
                elif action.method == HTTPMethod.PUT:
                    response = await client.put(url, headers=headers, json=remaining_inputs)
                elif action.method == HTTPMethod.DELETE:
                    # If URL already has query parameters, don't add them again
                    if has_query_params:
                        response = await client.delete(url, headers=headers)
                    else:
                        response = await client.delete(url, headers=headers, params=remaining_inputs)
                else:
                    raise ValueError(f"Unsupported HTTP method: {action.method}")

        # Parse response
        try:
            response_data = response.json()
        except json.JSONDecodeError:
            response_data = {"raw_response": response.text}

        GlobalLogger.info(
            f"Action {action.name} completed",
            extra={
                "action_name": action.name,
                "status_code": response.status_code,
                "response_data": redact_secrets_recursive(response_data, resolved_secrets),
                "response_size": len(str(response_data)),
            }
        )

        return response_data, True

    except Exception as e:
        error_str = redact_secrets(str(e), resolved_secrets)
        GlobalLogger.error(f"Error executing LLMAction: {error_str}")
        error_msg = f"Error executing LLMAction: {error_str}\n{redact_secrets(traceback.format_exc(), resolved_secrets)}"
        return {"error": error_msg}, False

def _convert_to_x_www_form_urlencoded(inputs: dict[str, Any], resolved_secrets: dict[str, str] | None = None) -> dict:
    """
    Convert input values to json strings.

    Examples:
    # List of dictionaries:
    # Input: {"rooms": [{"roomTypeID": "643650", "quantity": "1"}]}
    # Output: {"rooms": '[{"roomTypeID": "643650", "quantity": "1"}]'}

    # Simple list:
    # Input: {"numbers": [1, 2, 3]}
    # Output: {"numbers": '[1, 2, 3]'}

    # Nested objects:
    # Input: {"user": {"name": "John", "age": 30}}
    # Output: {"user": '{"name": "John", "age": 30}'}

    # Simple values:
    # Input: {"name": "John", "age": 30}
    # Output: {"name": "John", "age": "30"}
    """
    GlobalLogger.info(f"Inputs to convert are {redact_secrets_recursive(inputs, resolved_secrets or {})}")

    updated_inputs = {}
    for key, value in inputs.items():
        if isinstance(value, (dict, list)):
            updated_inputs[key] = json.dumps(value)
        else:
            updated_inputs[key] = str(value)

    return updated_inputs
