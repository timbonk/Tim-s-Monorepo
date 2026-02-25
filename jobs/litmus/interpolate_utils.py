import traceback

from litmus.base_agent_config import SCHEMA_FLATTEN_SEPARATOR
from logger import GlobalLogger


def safe_interpolate(template: str, variables: dict) -> str:
    """
    Interpolate variables from a dictionary into a template string, handling nested values.

    If a variable is not found in the dictionary, its placeholder (e.g. {variable})
    will remain unchanged in the resulting string.

    Args:
        template: String template with {variable} placeholders.
        variables: Dictionary of values to interpolate.

    Example:
        template = "Hello {name__firstName}! Your phone is {phone_number}."
        variables = {"name": {"firstName": "John"}, "phone_number": "123"}
        result = safe_interpolate(template, variables)
        # If a key is missing (e.g. {name__lastName}), it will remain as "{name__lastName}".
    """
    # Flatten nested dictionaries with dot notation
    flattened = {}
    flattened.update(variables)
    
    # Define separator for flattening nested keys
    for key, value in variables.items():
        if isinstance(value, dict):
            for sub_key, sub_value in value.items():
                flattened[f"{key}{SCHEMA_FLATTEN_SEPARATOR}{sub_key}"] = sub_value

    # Custom dictionary that leaves missing keys unchanged
    class SafeDict(dict):
        def __missing__(self, key):
            return '{' + key + '}'
    
    safe_dict = SafeDict(flattened)
    try:
        return template.format_map(safe_dict)
    except ValueError:
        # If there are format errors, process placeholders one by one - I am torn on this one on whether to throw an error or not
        GlobalLogger.critical(f"Error interpolating template: {template}, traceback: {traceback.format_exc()}")
        return template
