import json

from constants import DOORDASH_ORG_ID
from models.openai_types import ResolutionStatus


def _extract_transfer_reason_from_messages(messages: list) -> str | None:
    """
    Extract transfer reason from tool call messages.
    Looks for transfer_conversation tool calls and extracts the reason argument.
    """
    if not messages:
        return None

    for message in messages:
        # Check if this is an assistant message with tool calls
        if message.get("role") == "assistant" and message.get("tool_calls"):
            for tool_call in message.get("tool_calls", []):
                # Check if it's a transfer_conversation tool call
                if tool_call.get("function", {}).get("name") == "transfer_conversation":
                    arguments_str = tool_call.get("function", {}).get("arguments", "{}")
                    try:
                        arguments = json.loads(arguments_str) if isinstance(arguments_str, str) else arguments_str
                        return arguments.get("reason")
                    except (json.JSONDecodeError, TypeError):
                        continue
    return None


def get_custom_data(response_data: dict, es_doc: dict, org_id: str) -> dict:
    """
    Transform the response data to include custom fields.
    """
    if org_id == DOORDASH_ORG_ID:
        # Check if resolution_status is transferred and transfer reason is wrong_person
        session_analysis = es_doc.get("session_analysis", {})
        if isinstance(session_analysis, dict):
            resolution_status = session_analysis.get("resolution_status")

            # Extract reason from tool call messages
            messages = es_doc.get("messages", [])
            reason = _extract_transfer_reason_from_messages(messages)

            if resolution_status == ResolutionStatus.TRANSFERRED and reason == "wrong_persona":
                return {"persona": "CONSUMER"}

        # get the persona from initialization values
        if "initialization_values" in es_doc:
            initialization_values = es_doc["initialization_values"]
            user_type = initialization_values.get("user_type")
            if user_type == "USER_TYPE_DASHER":
                return {"persona": "DASHER"}
            else:
                return {"persona": "UNKNOWN"}

    return {}
