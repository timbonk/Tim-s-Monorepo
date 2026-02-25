import json
import requests
import traceback
from typing import Dict

from .models import ContentType
from shared.utils.pydantic_model_generator import generate_pydantic_model
from shared.utils.secrets import redact_secrets, resolve_secret_placeholders
from .constants import ACTION_TEST_TIMEOUT

def test_action_backend(action: dict, input_values: dict) -> tuple[dict, int]:
    """Test an LLMActionVersion by making an API call with its configured settings.

    Args:
        action (dict): The action data to test
        input_values (dict): The input values to test

    Returns:
        tuple: (response_data, status_code) or (None, None) if the request fails
    """
    # Track resolved secrets for redaction
    all_secrets: Dict[str, str] = {}

    try:
        # Get team_id from action for secret resolution
        team_id = action.get('team_id')

        # Batch fetch all secrets upfront if team context available
        if team_id:
            from credentials.resolver import SecretResolver
            all_secrets = SecretResolver.resolve_all_secrets(team_id)

        # Convert headers from list of dicts to single dict, resolving {{ SECRET }} patterns
        headers = {}
        for item in action['headers']:
            value = item['value']
            # Resolve {{ SECRET_NAME }} patterns from pre-fetched secrets
            value, _ = resolve_secret_placeholders(value, all_secrets)
            headers[item['key']] = value
        content_type = None
        
        # Validate input values against the input schema
        try:
            InputSchemaType = generate_pydantic_model(action['input_schema'], "Schema")
            input_values = InputSchemaType(**input_values)
        except Exception as e:
            filename, lineno, func, _ = traceback.extract_tb(e.__traceback__)[-1]
            exc_only = ''.join(traceback.format_exception_only(type(e), e)).strip()
            short_err = f"{exc_only} (line {lineno})"

            print(f"Input validation error: {str(e)}, traceback: {short_err}")
            return {"input_validation_error": short_err}, 500

        # Find content type in headers if it exists
        for key, value in headers.items():
            if key.lower() == 'content-type':
                content_type = value
                break
        
        # Set default timeout of 30 seconds
        timeout = ACTION_TEST_TIMEOUT
        
        if content_type == ContentType.FORM_URLENCODED.value:
            if action['method'].upper() in ['POST', 'PUT']:
                response = requests.request(
                    method=action['method'],
                    url=action['url'],
                    headers=headers,
                    data=_convert_to_x_www_form_urlencoded(input_values),
                    timeout=timeout
                )
            else:
                print(f"Content type {content_type} can only be used with POST and PUT requests")
                return {"error": "Content type can only be used with POST and PUT requests"}, 400
        else:
            # Make the API call using the action's method
            try:
                if action['method'].upper() == 'GET':
                    # Get the input values as a dict
                    input_dict = input_values.model_dump(mode='json')
                    
                    # Replace placeholders in URL with actual values
                    url = action['url']

                    # Create a list of keys to iterate over
                    keys_to_process = list(input_dict.keys())
                    for key in keys_to_process:
                        placeholder = f"{{{key}}}"
                        if placeholder in url:
                            url = url.replace(placeholder, str(input_dict[key]))
                            # Remove this key from params since it's now in the URL
                            input_dict.pop(key)

                    response = requests.request(
                        method=action['method'],
                        url=url,
                        headers=headers,
                        params=input_dict,
                        timeout=timeout
                    )
                else:
                    response = requests.request(
                        method=action['method'],
                        url=action['url'],
                        headers=headers,
                        json=input_values.model_dump(mode='json'),
                        timeout=timeout
                    )
            except requests.exceptions.RequestException as e:
                error_msg = redact_secrets(f"Request failed: {str(e)}", all_secrets)
                print(error_msg)
                return {"error": error_msg}, 500

        try:
            response_data = response.json()
        except ValueError:
            response_data = response.text

        return response_data, response.status_code

    except requests.exceptions.Timeout:
        error_msg = "Request timed out after 30 seconds"
        print(error_msg)
        return {"error": error_msg}, 504
    except requests.exceptions.RequestException as e:
        filename, lineno, func, _ = traceback.extract_tb(e.__traceback__)[-1]
        exc_only = ''.join(traceback.format_exception_only(type(e), e)).strip()
        short_err = redact_secrets(f"{exc_only} (line {lineno})", all_secrets)

        print(f"Request Error: {redact_secrets(str(e), all_secrets)}, traceback: {short_err}")
        return {"request_error": short_err}, 500
    except Exception as e:
        print(f"Error: {redact_secrets(str(e), all_secrets)}, traceback: {redact_secrets(traceback.format_exc(), all_secrets)}")
        return {"error": "API call failed. Check your input schema, test values, and try again."}, 500
    
def _convert_to_x_www_form_urlencoded(inputs: dict) -> dict:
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
    
    updated_inputs = {}
    for key, value in inputs.items():
        if isinstance(value, (dict, list)):
            updated_inputs[key] = json.dumps(value)
        else:
            updated_inputs[key] = str(value)
    
    print(f"Updated inputs are {updated_inputs}")
    return updated_inputs