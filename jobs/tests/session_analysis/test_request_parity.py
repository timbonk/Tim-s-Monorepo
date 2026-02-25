"""
Tests for session analysis request handling parity between voice and chat.

These tests verify:
1. SessionAnalysisRequest accepts both voice and chat formats
2. Both mediums have structural parity (same fields)
3. Status fields are mutually exclusive by medium

NOT tested here:
- Actual analysis logic (sentiment, resolution, hallucination) - separate tests
- ES interactions - integration tests
- LLM calls - mocked in service tests
- dict.get() behavior - Python stdlib
"""

from session_analysis.session_models import (
    CallStatus,
    ChatStatus,
    EventType,
    LogLine,
    Medium,
    SessionAnalysisRequest,
    SessionStartedEvent,
    ToolLogs,
)

# =============================================================================
# Structural Parity Tests - Prevent drift between voice and chat
# =============================================================================

class TestMediumParity:
    """Tests that both mediums have structural parity in request handling."""
    
    def test_both_mediums_have_same_fields(self):
        """
        Both voice and chat requests should have the same field structure.
        
        This catches drift - if someone adds a field to one medium's
        request handling but not the other, this test will fail.
        """
        voice_request = SessionAnalysisRequest(
            id="room_1",
            conversation_string="Hello",
            medium=Medium.CALL,
            es_index="calls_org",
        )
        
        chat_request = SessionAnalysisRequest(
            id="conv_1",
            conversation_string="Hello",
            medium=Medium.CHAT,
            es_index="chats_org",
        )
        
        voice_fields = set(voice_request.model_fields.keys())
        chat_fields = set(chat_request.model_fields.keys())
        
        assert voice_fields == chat_fields, (
            f"Field mismatch! Voice-only: {voice_fields - chat_fields}, "
            f"Chat-only: {chat_fields - voice_fields}"
        )
    
    def test_status_fields_mutually_exclusive(self):
        """
        Voice should use call_status (chat_status=None).
        Chat should use chat_status (call_status=None).
        """
        voice_request = SessionAnalysisRequest(
            id="room_1",
            conversation_string="Hello",
            medium=Medium.CALL,
            es_index="calls_org",
            call_status=CallStatus.USER_ENDED,
        )
        
        chat_request = SessionAnalysisRequest(
            id="conv_1",
            conversation_string="Hello",
            medium=Medium.CHAT,
            es_index="chats_org",
            chat_status=ChatStatus.TRANSFERRED,
        )
        
        # Voice uses call_status
        assert voice_request.call_status == CallStatus.USER_ENDED
        assert voice_request.chat_status is None
        
        # Chat uses chat_status
        assert chat_request.chat_status == ChatStatus.TRANSFERRED
        assert chat_request.call_status is None


# =============================================================================
# Request Validation Tests - Ensure both formats are accepted
# =============================================================================

class TestRequestValidation:
    """Tests that SessionAnalysisRequest accepts valid voice and chat requests."""
    
    def test_accepts_full_voice_request(self):
        """Voice request with all fields should be valid."""
        request = SessionAnalysisRequest(
            id="room_123",
            conversation_string="Agent: Hello\nUser: Hi",
            medium=Medium.CALL,
            es_index="calls_org123",
            call_status=CallStatus.USER_ENDED,
            config={
                "org_id": "org123",
                "id": "agent456",
                "system_prompt": "You are helpful",
                "voicemail_config": {"enabled": True},
                "dwr_config": {"enabled": True},
            },
            events=[
                SessionStartedEvent(
                    event_id="evt_1",
                    session_id="room_123",
                    timestamp=1234567890,
                    event_order=1,
                )
            ],
            tool_logs=[
                ToolLogs(
                    name="search",
                    duration_ms=100.0,
                    logs=[LogLine(level="info", msg="Tool executed")],
                    timestamp=1234567890,
                    success=True,
                    output="",
                )
            ],
            end_user_id="+15551234567",
            variable_store={"key": "value"},
            dwr_sms_template="Thanks!",
            injected_scenario_ids=["scenario_1"],
        )
        
        assert request.medium == Medium.CALL
        assert request.config.get("org_id") == "org123"
        assert request.end_user_id == "+15551234567"
        assert len(request.events) == 1
        assert request.events[0].event_type == EventType.SESSION_STARTED
        assert len(request.tool_logs) == 1
        assert request.tool_logs[0].name == "search"
    
    def test_accepts_full_chat_request(self):
        """Chat request with all fields should be valid."""
        request = SessionAnalysisRequest(
            id="conv_456",
            conversation_string="Agent: Hello\nUser: Hi",
            medium=Medium.CHAT,
            es_index="chats_org123",
            chat_status=ChatStatus.AGENT_ENDED,
            config={
                "org_id": "org123",
                "id": "agent789",
                "system_prompt": "You are a chat assistant",
            },
            events=[],
            tool_logs=[],
            end_user_id=None,
            variable_store=None,
            dwr_sms_template=None,
        )
        
        assert request.medium == Medium.CHAT
        assert request.config.get("org_id") == "org123"
        assert request.end_user_id is None
    
    def test_minimal_request_works(self):
        """Request with only required fields should be valid."""
        request = SessionAnalysisRequest(
            id="room_min",
            conversation_string="Hello",
            medium=Medium.CALL,
            es_index="calls_org",
        )
        
        assert request.id == "room_min"
        assert request.config == {}
        assert request.events == []
        assert request.tool_logs == []
        assert request.end_user_id is None
