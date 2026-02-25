"""
Tests for Litmus endpoint logic.

These tests verify endpoint behavior including:
1. Variable store initialization (extract from first message, merge overrides on top)
2. Session management
3. Agent building logic
4. No welcome message generation (use transcript as-is)
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from shared.schemas import OpenAIMessage

from models.litmus_types import StartSessionRequest, TestCaseAssignment

# =============================================================================
# Transcript Handling Tests
# =============================================================================

class TestTranscriptHandling:
    """Tests for transcript handling - Litmus uses transcript as-is, no welcome message generation."""

    @pytest.mark.asyncio
    @patch("api.litmus_endpoints._session_mgr")
    @patch("api.litmus_endpoints.TeamSecretsManager")
    @patch("api.litmus_endpoints.ModalSandboxExecutor")
    @patch("api.litmus_endpoints.create_chat_agent_config")
    @patch("api.litmus_endpoints._build_chat_agent")
    async def test_does_not_generate_welcome_messages(
        self,
        mock_build_agent,
        mock_create_config,
        mock_sandbox,
        mock_secrets,
        mock_session_mgr,
    ):
        """Litmus should NOT call _send_welcome_messages, even with empty transcript."""
        from api.litmus_endpoints import start_session
        from utils.litmus.types import LitmusAuthContext

        # Setup mocks
        mock_secrets_instance = AsyncMock()
        mock_secrets.return_value = mock_secrets_instance

        mock_sandbox_instance = AsyncMock()
        mock_sandbox.return_value = mock_sandbox_instance

        mock_config = MagicMock()
        mock_config.actions = []
        mock_config.team_id = "test-team"
        mock_create_config.return_value = mock_config

        mock_agent = MagicMock()
        mock_agent.chat_history = []
        mock_agent.variable_store = MagicMock()
        mock_agent.variable_store.model_dump.return_value = {}
        mock_agent._send_welcome_messages = AsyncMock()  # Should NOT be called
        mock_build_agent.return_value = mock_agent

        mock_session_mgr.create = AsyncMock(return_value="test-session-id")

        # Create request with empty transcript (would previously trigger welcome message)
        req = StartSessionRequest(
            agent_config={"id": "test", "name": "Test", "system_prompt": "Help"},
            transcript=[],  # Empty - previously would trigger welcome messages
            assignment=TestCaseAssignment(),
        )

        auth = LitmusAuthContext(is_external=False, org_id=None)

        # Call the endpoint
        response = await start_session(req, auth)

        # Verify _send_welcome_messages was NOT called
        mock_agent._send_welcome_messages.assert_not_called()
        # Verify response only has session_id (no welcome_messages field)
        assert response.session_id is not None

    @pytest.mark.asyncio
    @patch("api.litmus_endpoints._session_mgr")
    @patch("api.litmus_endpoints.TeamSecretsManager")
    @patch("api.litmus_endpoints.ModalSandboxExecutor")
    @patch("api.litmus_endpoints.create_chat_agent_config")
    @patch("api.litmus_endpoints._build_chat_agent")
    async def test_uses_transcript_with_assistant_messages_as_is(
        self,
        mock_build_agent,
        mock_create_config,
        mock_sandbox,
        mock_secrets,
        mock_session_mgr,
    ):
        """Transcript with assistant messages should be used as-is (no modification)."""
        from api.litmus_endpoints import start_session
        from utils.litmus.types import LitmusAuthContext

        # Setup mocks
        mock_secrets_instance = AsyncMock()
        mock_secrets.return_value = mock_secrets_instance

        mock_sandbox_instance = AsyncMock()
        mock_sandbox.return_value = mock_sandbox_instance

        mock_config = MagicMock()
        mock_config.actions = []
        mock_config.team_id = "test-team"
        mock_create_config.return_value = mock_config

        # Track what transcript was passed to _build_chat_agent
        transcript_with_welcome = [
            OpenAIMessage(role="assistant", content="Welcome! How can I help?"),
        ]

        mock_agent = MagicMock()
        mock_agent.chat_history = transcript_with_welcome.copy()
        mock_agent.variable_store = MagicMock()
        mock_agent.variable_store.model_dump.return_value = {}
        mock_build_agent.return_value = mock_agent

        mock_session_mgr.create = AsyncMock(return_value="test-session-id")

        # Create request with transcript containing assistant welcome message
        req = StartSessionRequest(
            agent_config={"id": "test", "name": "Test", "system_prompt": "Help"},
            transcript=transcript_with_welcome,
            assignment=TestCaseAssignment(),
        )

        auth = LitmusAuthContext(is_external=False, org_id=None)

        # Call the endpoint
        await start_session(req, auth)

        # Verify _build_chat_agent was called with the original transcript
        call_kwargs = mock_build_agent.call_args.kwargs
        assert call_kwargs["transcript"] == transcript_with_welcome


# =============================================================================
# Variable Store Initialization Tests
# =============================================================================

class TestVariableStoreInitialization:
    """Tests for variable store initialization logic in start_session.

    The logic is:
    1. Extract variable_store from first message in transcript (if available)
    2. Merge overrides on top (overrides take precedence for conflicting keys)
    """

    @pytest.mark.asyncio
    @patch("api.litmus_endpoints._session_mgr")
    @patch("api.litmus_endpoints.TeamSecretsManager")
    @patch("api.litmus_endpoints.ModalSandboxExecutor")
    @patch("api.litmus_endpoints.create_chat_agent_config")
    @patch("api.litmus_endpoints._build_chat_agent")
    async def test_overrides_merged_on_top_of_first_message(
        self,
        mock_build_agent,
        mock_create_config,
        mock_sandbox,
        mock_secrets,
        mock_session_mgr,
    ):
        """Overrides are merged on top of first message's variable_store."""
        from api.litmus_endpoints import start_session
        from utils.litmus.types import LitmusAuthContext

        # Setup mocks
        mock_secrets_instance = AsyncMock()
        mock_secrets.return_value = mock_secrets_instance

        mock_sandbox_instance = AsyncMock()
        mock_sandbox.return_value = mock_sandbox_instance

        mock_config = MagicMock()
        mock_config.actions = []
        mock_config.team_id = "test-team"
        mock_create_config.return_value = mock_config

        mock_agent = MagicMock()
        mock_agent.chat_history = []
        mock_agent.variable_store = MagicMock()
        mock_agent.variable_store.model_dump.return_value = {"customer_id": "456", "name": "Alice"}
        mock_build_agent.return_value = mock_agent

        mock_session_mgr.create = AsyncMock(return_value="test-session-id")

        # Create request with first message store AND overrides (different keys)
        req = StartSessionRequest(
            agent_config={"id": "test", "name": "Test", "system_prompt": "Help"},
            transcript=[
                OpenAIMessage(role="assistant", content="Hello", variable_store={"name": "Alice"})
            ],
            assignment=TestCaseAssignment(
                variable_store_overrides={"customer_id": "456"},  # Different key - should merge
            ),
        )

        auth = LitmusAuthContext(is_external=False, org_id=None)

        # Call the endpoint
        await start_session(req, auth)

        # Verify _build_chat_agent was called with merged store
        call_kwargs = mock_build_agent.call_args.kwargs
        assert call_kwargs["variable_store"] == {"name": "Alice", "customer_id": "456"}

    @pytest.mark.asyncio
    @patch("api.litmus_endpoints._session_mgr")
    @patch("api.litmus_endpoints.TeamSecretsManager")
    @patch("api.litmus_endpoints.ModalSandboxExecutor")
    @patch("api.litmus_endpoints.create_chat_agent_config")
    @patch("api.litmus_endpoints._build_chat_agent")
    async def test_overrides_take_precedence_for_same_key(
        self,
        mock_build_agent,
        mock_create_config,
        mock_sandbox,
        mock_secrets,
        mock_session_mgr,
    ):
        """When same key exists in both, override wins."""
        from api.litmus_endpoints import start_session
        from utils.litmus.types import LitmusAuthContext

        # Setup mocks
        mock_secrets_instance = AsyncMock()
        mock_secrets.return_value = mock_secrets_instance

        mock_sandbox_instance = AsyncMock()
        mock_sandbox.return_value = mock_sandbox_instance

        mock_config = MagicMock()
        mock_config.actions = []
        mock_config.team_id = "test-team"
        mock_create_config.return_value = mock_config

        mock_agent = MagicMock()
        mock_agent.chat_history = []
        mock_agent.variable_store = MagicMock()
        mock_agent.variable_store.model_dump.return_value = {"customer_id": "456"}
        mock_build_agent.return_value = mock_agent

        mock_session_mgr.create = AsyncMock(return_value="test-session-id")

        # Create request with same key in both - override should win
        req = StartSessionRequest(
            agent_config={"id": "test", "name": "Test", "system_prompt": "Help"},
            transcript=[
                OpenAIMessage(role="assistant", content="Hello", variable_store={"customer_id": "123"})
            ],
            assignment=TestCaseAssignment(
                variable_store_overrides={"customer_id": "456"},  # Same key - should override
            ),
        )

        auth = LitmusAuthContext(is_external=False, org_id=None)

        # Call the endpoint
        await start_session(req, auth)

        # Verify _build_chat_agent was called with override value
        call_kwargs = mock_build_agent.call_args.kwargs
        assert call_kwargs["variable_store"] == {"customer_id": "456"}

    @pytest.mark.asyncio
    @patch("api.litmus_endpoints._session_mgr")
    @patch("api.litmus_endpoints.TeamSecretsManager")
    @patch("api.litmus_endpoints.ModalSandboxExecutor")
    @patch("api.litmus_endpoints.create_chat_agent_config")
    @patch("api.litmus_endpoints._build_chat_agent")
    async def test_empty_when_no_overrides_and_no_first_message_store(
        self,
        mock_build_agent,
        mock_create_config,
        mock_sandbox,
        mock_secrets,
        mock_session_mgr,
    ):
        """Returns empty dict when no overrides and first message has no store."""
        from api.litmus_endpoints import start_session
        from utils.litmus.types import LitmusAuthContext

        # Setup mocks
        mock_secrets_instance = AsyncMock()
        mock_secrets.return_value = mock_secrets_instance

        mock_sandbox_instance = AsyncMock()
        mock_sandbox.return_value = mock_sandbox_instance

        mock_config = MagicMock()
        mock_config.actions = []
        mock_config.team_id = "test-team"
        mock_create_config.return_value = mock_config

        mock_agent = MagicMock()
        mock_agent.chat_history = []
        mock_agent.variable_store = MagicMock()
        mock_agent.variable_store.model_dump.return_value = {}
        mock_build_agent.return_value = mock_agent

        mock_session_mgr.create = AsyncMock(return_value="test-session-id")

        # Create request with no overrides and no first message store
        req = StartSessionRequest(
            agent_config={"id": "test", "name": "Test", "system_prompt": "Help"},
            transcript=[
                OpenAIMessage(role="assistant", content="Hello", variable_store=None)
            ],
            assignment=TestCaseAssignment(
                variable_store_overrides={},
            ),
        )

        auth = LitmusAuthContext(is_external=False, org_id=None)

        # Call the endpoint
        await start_session(req, auth)

        # Verify _build_chat_agent was called with empty store
        call_kwargs = mock_build_agent.call_args.kwargs
        assert call_kwargs["variable_store"] == {}


class TestInitializationCodeWithVariableStore:
    """Tests for variable store preservation after initialization code runs."""

    @pytest.mark.asyncio
    @patch("api.litmus_endpoints._session_mgr")
    @patch("api.litmus_endpoints.TeamSecretsManager")
    @patch("api.litmus_endpoints.ModalSandboxExecutor")
    @patch("api.litmus_endpoints.create_chat_agent_config")
    @patch("api.litmus_endpoints._build_chat_agent")
    async def test_overrides_preserved_after_initialization(
        self,
        mock_build_agent,
        mock_create_config,
        mock_sandbox,
        mock_secrets,
        mock_session_mgr,
    ):
        """Overrides should be merged on top after initialization code runs."""
        from pydantic import BaseModel

        from api.litmus_endpoints import start_session
        from utils.litmus.types import LitmusAuthContext

        # Setup mocks
        mock_secrets_instance = AsyncMock()
        mock_secrets.return_value = mock_secrets_instance

        mock_sandbox_instance = AsyncMock()
        mock_sandbox.return_value = mock_sandbox_instance

        mock_config = MagicMock()
        mock_config.actions = []
        mock_config.team_id = "test-team"
        mock_create_config.return_value = mock_config

        # Create a real-ish variable store type
        class MockVariableStore(BaseModel):
            init_field: str = ""
            customer_id: str = ""

        mock_agent = MagicMock()
        mock_agent.chat_history = []
        mock_agent.initialize = AsyncMock()
        # After initialize(), store has init_field from init code
        mock_agent.variable_store = MockVariableStore(init_field="from_init", customer_id="")
        mock_agent.VariableStoreType = MockVariableStore
        mock_build_agent.return_value = mock_agent

        mock_session_mgr.create = AsyncMock(return_value="test-session-id")

        # Create request with overrides AND run_initialization_code=True
        req = StartSessionRequest(
            agent_config={"id": "test", "name": "Test", "system_prompt": "Help"},
            transcript=[],
            assignment=TestCaseAssignment(
                variable_store_overrides={"customer_id": "456"},
                run_initialization_code=True,
            ),
        )

        auth = LitmusAuthContext(is_external=False, org_id=None)

        # Call the endpoint
        await start_session(req, auth)

        # Verify initialize was called
        mock_agent.initialize.assert_called_once()

        # Verify the final variable_store has both init values and overrides
        # The endpoint does: merged = {**agent.variable_store.model_dump(), **variable_store_overrides}
        # So customer_id from overrides should be present
        assert mock_agent.variable_store.customer_id == "456"
        assert mock_agent.variable_store.init_field == "from_init"
