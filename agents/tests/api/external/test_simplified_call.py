"""
Tests for build_simplified_call_from_es_doc (simplified call transformation).

Uses doc.json in this directory as a real ES document fixture to assert:
- All variable_store fields from last message appear at top level
- Required core + variable_store fields are present
- session_analysis flattening produces expected prefixed keys with correct types
- custom_fields flattening produces custom_field_* keys with correct types
"""

import json
from pathlib import Path

from api.external.models import SimplifiedCallResponse
from api.external.simplified_call import build_simplified_call_from_es_doc

DOC_JSON_PATH = Path(__file__).parent / "doc.json"

REQUIRED_TOP_LEVEL_FIELDS = [
    "call_id",
    "external_conversation_id",
    "status",
    "reason",
    "duration",
    "language",
    "lastName",
    "provided_phone_number",
    "chosenName",
    "from_number",
    "locationName_1",
    "to_number",
    "phoneVerified",
    "last_call_summary",
    "fullName",
    "session_id",
    "conversation_call_id",
    "userGuid",
    "firstName",
]

SESSION_ANALYSIS_FLAT_KEYS = {
    "session_analysis_summary",
    "session_analysis_transfer_summary",
    "session_analysis_sentiment",
    "session_analysis_resolution_status",
    "session_analysis_sentiment_reasoning",
    "session_analysis_resolution_reasoning",
    "session_analysis_tags",
}


def test_build_simplified_call_from_doc_json():
    """Holistic test: required fields, variable_store fields, and session_analysis flattening."""

    doc = json.loads(DOC_JSON_PATH.read_text())
    recording_url = "https://presigned.example/recording.mp4"
    result = build_simplified_call_from_es_doc(doc, recording_url)

    # --- Required top-level fields ---
    missing = [f for f in REQUIRED_TOP_LEVEL_FIELDS if f not in result]
    assert not missing, f"Required top-level fields missing: {missing}"

    # --- All variable_store keys from last message at top level ---
    messages = doc.get("messages", [])
    assert messages, "Expected messages in doc.json"
    variable_store = messages[-1].get("variable_store") or {}
    for key in variable_store:
        assert key in result, f"variable_store field {key!r} missing from top level"

    # --- session_analysis flattening ---
    session_analysis_keys = {k for k in result if k.startswith("session_analysis_")}
    unexpected = session_analysis_keys - SESSION_ANALYSIS_FLAT_KEYS
    assert not unexpected, f"Unexpected session_analysis_ keys: {unexpected}"

    session_analysis = doc.get("session_analysis")
    assert session_analysis, "Expected session_analysis in doc.json"

    assert (
        result["session_analysis_summary"]
        == "User had Elo MSR issues. Awaiting account verification."
    )
    assert result["session_analysis_sentiment"] == "neutral"
    assert (
        result["session_analysis_sentiment_reasoning"]
        == "User stated problem calmly., No negative sentiment detected."
    )
    assert (
        result["session_analysis_resolution_reasoning"]
        == "User ended call early., Issue was not resolved."
    )
    assert result["session_analysis_resolution_status"] == "abandoned"
    assert result["session_analysis_tags"] == "Card Reader Detection Issues, Hardware"
    assert (
        result["session_analysis_transfer_summary"]
        == "Customer called about Elo MSR not reading swipes. No resolution reached before call ended."
    )

    # --- custom_fields flattening ---
    assert result["custom_field_caller_location"] == "Miami"
    assert result["custom_field_resolution_status"] == (
        '{"Deflected__confirmed_resolution_": null, "Deflected__resolved_": false, '
        '"No_meaningful_engagement_with_AI_and_transferred": false, '
        '"Engaged_meaningfully_with_AI_and_transferred": false, '
        '"field_name": "No resolution; awaiting caller location/verification"}'
    )

    # --- No null values in the response ---
    response = SimplifiedCallResponse(**result)
    dumped = response.model_dump()
    null_fields = [k for k, v in dumped.items() if v is None]
    assert not null_fields, f"Fields with null values in model_dump: {null_fields}"

    # --- Validate SimplifiedCallResponse model fields ---
    assert response.call_id == "room_66dfe29a-fcd3-476a-ad2c-beb028a0c373"
    assert response.external_conversation_id == ""
    assert response.call_medium == "websocket"
    assert response.status == "user_ended"
    assert response.reason == "customer_hangup"
    assert response.created_at is not None
    assert response.closed_at is not None
    assert response.duration == 45
    assert response.agent_id == "agent_7a448e1e-0414-4b1c-a5c1-4ecac669ad3b"
    assert response.agent_name == "Marissa"
    assert response.language == "en-US"
    assert response.from_number == ""
    assert response.to_number == ""
    assert response.sentiment == "neutral"
    assert response.transfer_to == ""
    assert not response.is_outbound
    assert response.recording_url == recording_url
    assert response.intent == "Flex Terminal (Hardware)"
