from datetime import UTC, datetime
from typing import Any

from shared.schemas import OpenAIMessage

from logger import GlobalLogger
from models.openai_types import SessionAnalysis


def format_epoch_millis_to_iso(epoch_millis: int | float | None) -> str | None:
    """Convert epoch milliseconds to ISO 8601 format string."""
    if epoch_millis is None:
        return None
    try:
        return datetime.fromtimestamp(float(epoch_millis) / 1000, UTC).isoformat().replace("+00:00", "Z")
    except (ValueError, TypeError) as e:
        GlobalLogger.error(f"Invalid timestamp for conversion: {epoch_millis}, error: {e}")
        return None

def transform_es_doc_to_response_model(es_doc: dict[str, Any]) -> dict[str, Any]:
    """Transform Elasticsearch document to a format suitable for GetCallResponse."""
    try:
        transformed_messages = []
        for msg_data in es_doc.get("messages", []):
            # Add default values for any missing optional fields
            msg_data.setdefault("tool_call_id", None)
            msg_data.setdefault("tool_calls", None)
            msg_data.setdefault("sources", [])
            msg_data.setdefault("variable_store", None)
            if "timestamp" not in msg_data or msg_data["timestamp"] is None:
                msg_data["timestamp"] = int(datetime.now(UTC).timestamp() * 1000)
            transformed_messages.append(OpenAIMessage(**msg_data))

        session_analysis_data = es_doc.get("session_analysis")
        session_analysis_obj = SessionAnalysis(**session_analysis_data) if session_analysis_data else None

        print(f"ES Doc: {es_doc}")

        return {
            "call_id": es_doc["call_id"],
            "external_conversation_id": es_doc.get("external_conversation_id"),
            "call_medium": es_doc.get("call_medium", "unknown"),
            "status": es_doc["status"],
            "reason": es_doc.get("reason"),
            "created_at": format_epoch_millis_to_iso(es_doc.get("created_at")),
            "closed_at": format_epoch_millis_to_iso(es_doc.get("finished_at")),
            "duration": es_doc.get("duration_seconds"),
            "agent_id": es_doc.get("agent_id"),
            "agent_name": es_doc.get("agent_name"),
            "language": es_doc.get("language"),
            "from_number": es_doc.get("from_number"),
            "to_number": es_doc.get("to_number"),
            "sentiment": session_analysis_obj.sentiment.value if session_analysis_obj and session_analysis_obj.sentiment else None,
            "transfer_to": es_doc.get("transfer_to"),
            "messages": transformed_messages,
            "session_analysis": session_analysis_obj,
            "is_outbound": es_doc.get("is_outbound") if isinstance(es_doc.get("is_outbound"), bool) else False,
            "recording_url": es_doc.get("recording_url")
        }
    except Exception as e:
        GlobalLogger.error(f"Error transforming ES doc: {e!s}")
        raise ValueError(f"Failed to transform document: {e!s}") from e
