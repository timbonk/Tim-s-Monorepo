"""Transform ES call documents to SimplifiedCallResponse payload. All logic for the simplified call endpoint lives here."""
import json
from typing import Any

from api.external.utils import format_epoch_millis_to_iso
from models.openai_types import SessionAnalysis
from voice.metrics.types import CallStatus


def build_simplified_call_from_es_doc(
    doc: dict[str, Any],
    recording_url: str | None,
) -> dict[str, Any]:
    """
    Build SimplifiedCallResponse payload from raw ES call document and presigned recording URL.
    Owns all transformation for the simplified call endpoint.
    """
    session_analysis_data = doc.get("session_analysis")
    session_analysis_obj = SessionAnalysis(**session_analysis_data) if session_analysis_data else None
    sentiment = (
        session_analysis_obj.sentiment.value
        if session_analysis_obj and session_analysis_obj.sentiment
        else None
    )

    status = doc.get("status")
    if status not in [s.value for s in CallStatus]:
        status = CallStatus.USER_ENDED.value

    response_dict: dict[str, Any] = {
        "call_id": doc["call_id"],
        "external_conversation_id": doc.get("external_conversation_id"),
        "call_medium": doc.get("call_medium", "unknown"),
        "status": status,
        "reason": doc.get("reason"),
        "created_at": format_epoch_millis_to_iso(doc.get("created_at")),
        "closed_at": format_epoch_millis_to_iso(doc.get("finished_at")),
        "duration": doc.get("duration_seconds"),
        "agent_id": doc.get("agent_id"),
        "agent_name": doc.get("agent_name"),
        "language": doc.get("language"),
        "from_number": doc.get("from_number"),
        "to_number": doc.get("to_number"),
        "sentiment": sentiment,
        "transfer_to": doc.get("transfer_to"),
        "is_outbound": doc.get("is_outbound") if isinstance(doc.get("is_outbound"), bool) else False,
        "recording_url": recording_url,
        "intent": doc.get("intent"),
    }

    flattened_session = _flatten_session_analysis(session_analysis_obj)
    response_dict.update(flattened_session)

    flattened_custom = _flatten_custom_fields(session_analysis_data)
    response_dict.update(flattened_custom)

    messages = doc.get("messages", [])
    global_vars = {}
    if messages:
        last_message = messages[-1]
        global_vars = last_message.get("variable_store", {}) or {}

    core_field_keys = set(response_dict.keys())
    filtered_global_vars = {
        k: v if v is not None else ""
        for k, v in global_vars.items()
        if k not in core_field_keys
    }
    response_dict.update(filtered_global_vars)

    return response_dict


_CUSTOM_FIELD_VALUE_KEYS = {
    "string": "string_val",
    "number": "number_val",
    "boolean": "boolean_val",
    "object": "json_val",
}


def _flatten_custom_fields(session_analysis_data: dict[str, Any] | None) -> dict[str, Any]:
    """Flatten session_analysis.custom_fields to custom_field_{name} keys.
    Object-type fields are stringified as JSON."""
    if not session_analysis_data:
        return {}

    custom_fields = session_analysis_data.get("custom_fields") or []
    flattened: dict[str, Any] = {}

    for field in custom_fields:
        name = field.get("name")
        if not name:
            continue

        field_type = field.get("field_type", "string")
        value_key = _CUSTOM_FIELD_VALUE_KEYS.get(field_type, "string_val")
        value = field.get(value_key)

        if field_type == "object" and value is not None:
            value = json.dumps(value)

        if value is None:
            value = ""

        flattened[f"custom_field_{name}"] = value

    return flattened


def _flatten_session_analysis(session_analysis: SessionAnalysis | None) -> dict[str, Any]:
    """Flatten session_analysis fields with 'session_analysis_' prefix. Safe if fields don't exist."""
    if not session_analysis:
        return {}

    data = session_analysis.model_dump()
    flattened = {}

    for field in ["summary", "transfer_summary"]:
        value = data.get(field)
        if value is not None:
            flattened[f"session_analysis_{field}"] = value

    for field in ["sentiment", "resolution_status"]:
        value = data.get(field)
        if value is not None:
            flattened[f"session_analysis_{field}"] = value.value if hasattr(value, "value") else value

    for field in ["sentiment_reasoning", "resolution_reasoning", "tags"]:
        value = data.get(field)
        if value is not None and isinstance(value, list):
            flattened[f"session_analysis_{field}"] = ", ".join(str(v) for v in value) if value else ""

    return flattened
