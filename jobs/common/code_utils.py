from typing import Any, Dict, List, Union

from session_analysis.session_models import BaseEvent, EventType, ToolLogs
from utils.pii_redactor import pii_redactor


def get_value_recursive(
    values: Union[Dict[str, Any], List[Any], Any],
    key: str
) -> Any:
    """
    Recursively search through nested dictionaries and lists to find a value associated with a given key.

    Args:
        values: The data structure to search through. Can be a dictionary, list, or any other type.
               If it's a dictionary or list, the function will search recursively through nested structures.
        key: The key to search for in the data structure.

    Returns:
        Any: The value associated with the key if found, None otherwise.
              For nested structures, returns the first matching value encountered in a depth-first search.

    Example:
        >>> data = {"a": 1, "b": {"c": 2, "d": {"e": 3}}, "f": [{"g": 4}]}
        >>> get_value_recursive(data, "e")
        3
        >>> get_value_recursive(data, "g")
        4
        >>> get_value_recursive(data, "missing")
        None
    """
    if isinstance(values, dict):
        if key in values:
            return values[key]
        for value in values.values():
            result = get_value_recursive(value, key)
            if result is not None:
                return result
    elif isinstance(values, list):
        for item in values:
            result = get_value_recursive(item, key)
            if result is not None:
                return result
    return None

def redact_event_pii(events: List[BaseEvent], redact_pii: bool = False) -> List[BaseEvent]:
    events_copy: list[BaseEvent] = [event.model_copy(deep=True) for event in events]

    if not redact_pii:
        return events_copy

    redacted_events: list[BaseEvent] = []
    for event in events_copy:
        if event.event_type in [EventType.ASSISTANT_MESSAGE, EventType.USER_MESSAGE, EventType.TOOL_CALL, EventType.TOOL_RESPONSE]:
            event.message = pii_redactor.redact_messages(messages=[event.message])[0]
        
        elif event.event_type == EventType.ERROR_OCCURRED:
            event.text = pii_redactor.redact_text(event.text)

        redacted_events.append(event)

    return redacted_events


def redact_tool_logs(tool_logs: List[ToolLogs], redact_pii: bool = False) -> List[ToolLogs]:
    tool_logs_copy: list[ToolLogs] = [tool_log.model_copy(deep=True) for tool_log in tool_logs]

    if not redact_pii:
        return tool_logs_copy

    redacted_tool_logs: list[ToolLogs] = []

    for tool_log in tool_logs_copy:
        if tool_log.output:
            tool_log.output = pii_redactor.redact_text(tool_log.output)

        redacted_logs = []
        for log in tool_log.logs:
            log.msg = pii_redactor.redact_text(log.msg)
            redacted_logs.append(log)

        tool_log.logs = redacted_logs
        redacted_tool_logs.append(tool_log)

    return redacted_tool_logs
