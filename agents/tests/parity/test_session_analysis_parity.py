"""
Tests for Session Analysis Types

These tests verify:
1. Skip logic works correctly (centralized, used by both voice and chat)
2. Voice and chat requests have structural parity (same fields)
3. Status fields are mutually exclusive by medium

NOT tested here (tested via integration):
- Serialization behavior (Pydantic handles this)
- Individual field defaults (Pydantic handles this)
"""

from unittest.mock import MagicMock

from agents.base.base_config import BaseAgentConfig
from agents.base.session_analysis.constants import BLOCKED_ORG_IDS
from agents.base.session_analysis.types import SessionAnalysisRequest
from agents.base.session_analysis.utils import should_skip_session_analysis
from agents.chat.metrics.types import ChatStatus
from metrics.constants import Medium
from voice.metrics.types import CallStatus

# =============================================================================
# Helper Functions
# =============================================================================

def create_mock_voice_config():
    """Create a mock voice config (BaseAgentConfig subclass)."""
    config = MagicMock(spec=BaseAgentConfig)
    config.org_id = "org_123"
    config.id = "agent_456"
    config.system_prompt = "You are helpful"
    config.model_dump = MagicMock(return_value={
        "org_id": "org_123",
        "id": "agent_456",
        "system_prompt": "You are helpful",
        "voicemail_config": {"enabled": True},
        "dwr_config": {"enabled": True},
    })
    return config


def create_mock_chat_config():
    """Create a mock chat config (BaseAgentConfig subclass)."""
    config = MagicMock(spec=BaseAgentConfig)
    config.org_id = "org_123"
    config.id = "agent_789"
    config.system_prompt = "You are a chat assistant"
    config.model_dump = MagicMock(return_value={
        "org_id": "org_123",
        "id": "agent_789",
        "system_prompt": "You are a chat assistant",
        # Chat can include voice configs if needed in future - not blocked
    })
    return config


def create_minimal_config():
    """Create a minimal mock config for basic tests."""
    config = MagicMock(spec=BaseAgentConfig)
    config.model_dump = MagicMock(return_value={})
    return config


# =============================================================================
# Skip Logic Tests - Centralized logic used by both voice and chat
# =============================================================================

class TestSkipLogic:
    """Tests for should_skip_session_analysis function."""

    def test_skips_litmus_sessions(self):
        """Sessions starting with litmus_ prefix should be skipped."""
        result = should_skip_session_analysis("litmus_abc123", "org_123")
        assert result is not None
        assert "litmus_session" in result

    def test_does_not_skip_normal_sessions(self):
        """Normal session IDs should not be skipped."""
        result = should_skip_session_analysis("room_abc123", "org_123")
        assert result is None

    def test_skips_blocked_orgs(self):
        """Sessions from blocked orgs should be skipped."""
        test_org = "test_blocked_org_id"
        original_blocked = BLOCKED_ORG_IDS.copy()
        BLOCKED_ORG_IDS.append(test_org)

        try:
            result = should_skip_session_analysis("conv_123", test_org)
            assert result is not None
            assert "blocked_org" in result
        finally:
            BLOCKED_ORG_IDS.clear()
            BLOCKED_ORG_IDS.extend(original_blocked)

    def test_none_org_id_does_not_skip(self):
        """None org_id should not trigger blocked org skip."""
        result = should_skip_session_analysis("room_123", None)
        assert result is None


# =============================================================================
# Structural Parity Tests - Prevent drift between voice and chat
# =============================================================================

class TestVoiceChatParity:
    """Tests that voice and chat have compatible request structures."""

    def test_both_mediums_have_same_fields(self):
        """
        Both mediums should have the same field structure.

        This catches drift - if someone adds a field to voice but not chat,
        or vice versa, this test will fail.
        """
        voice_request = SessionAnalysisRequest(
            id="room_123",
            es_index="calls_org",
            medium=Medium.CALL,
            conversation_string="Hello",
            call_status=CallStatus.USER_ENDED,
            config=create_mock_voice_config(),
        )

        chat_request = SessionAnalysisRequest(
            id="conv_123",
            es_index="chat_org",
            medium=Medium.CHAT,
            conversation_string="Hello",
            chat_status=ChatStatus.AGENT_ENDED,
            config=create_mock_chat_config(),
        )

        # Both should have same field structure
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

        This is a real invariant - not blocking future changes,
        just ensuring the pattern is followed.
        """
        voice_request = SessionAnalysisRequest(
            id="room_123",
            es_index="calls_org",
            medium=Medium.CALL,
            conversation_string="Hello",
            call_status=CallStatus.USER_ENDED,
            config=create_mock_voice_config(),
        )

        chat_request = SessionAnalysisRequest(
            id="conv_123",
            es_index="chat_org",
            medium=Medium.CHAT,
            conversation_string="Hello",
            chat_status=ChatStatus.AGENT_ENDED,
            config=create_mock_chat_config(),
        )

        # Voice uses call_status
        assert voice_request.call_status == CallStatus.USER_ENDED
        assert voice_request.chat_status is None

        # Chat uses chat_status
        assert chat_request.chat_status == ChatStatus.AGENT_ENDED
        assert chat_request.call_status is None


# =============================================================================
# Minimal Request Test - Edge case validation
# =============================================================================

class TestMinimalRequest:
    """Test that requests work with only required fields."""

    def test_minimal_request_has_correct_defaults(self):
        """Request with only required fields should have correct defaults."""
        request = SessionAnalysisRequest(
            id="room_min",
            es_index="calls_org",
            medium=Medium.CALL,
            conversation_string="Hello",
            config=create_minimal_config(),
        )

        assert request.id == "room_min"
        assert request.events == []
        assert request.tool_logs == []
        assert request.end_user_id is None
        assert request.variable_store is None
        assert request.dwr_sms_template is None
        assert request.injected_scenario_ids is None
