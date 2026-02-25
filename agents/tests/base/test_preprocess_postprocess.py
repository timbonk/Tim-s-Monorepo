"""Unit tests for preprocess/postprocess chat_transcript support in BaseAgent."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import BaseModel

from agents.base.base_agent import BaseAgent
from agents.base.types import Identity
from tools.types import ToolCallResponse


class SimpleVariableStore(BaseModel):
    """Minimal variable store for testing."""
    name: str = "test"


class ConcreteAgent(BaseAgent):
    """Concrete subclass of BaseAgent for testing (satisfies abstract methods)."""

    async def run(self, *args, **kwargs):
        pass


def _build_agent(preprocessing_code: str = "", postprocessing_code: str = "") -> ConcreteAgent:
    """Create a minimal ConcreteAgent with stubbed config."""
    config = MagicMock()
    config.system_prompt = ""
    config.agent_type = "chat"
    config.org_id = "test-org"
    config.llm_model = None
    config.prev_transfers = []
    config.preprocessing_code = preprocessing_code
    config.postprocessing_code = postprocessing_code
    config.initialization_code = ""
    config.identity_config = None
    config.initialization_schema = None
    config.variable_store_schema = None
    config.welcome_messages = []
    config.inactivity_messages = []

    agent = ConcreteAgent(config=config, forced_identity=Identity(agent_name="test-agent"))
    agent.VariableStoreType = SimpleVariableStore
    return agent


def _make_tool_response(store_updates: dict) -> ToolCallResponse:
    return ToolCallResponse(
        assistant_message="",
        store_updates=store_updates,
        success=True,
        logs=[],
    )


# -- Fixtures (sync, so pytz file I/O runs before async loop starts) ----------

@pytest.fixture
def agent_no_code():
    return _build_agent()


@pytest.fixture
def agent_with_preprocess():
    return _build_agent(preprocessing_code="pass")


@pytest.fixture
def agent_with_postprocess():
    return _build_agent(postprocessing_code="pass")


# -- Preprocess tests ---------------------------------------------------------

class TestPreprocess:
    """Tests for BaseAgent.preprocess()."""

    @pytest.mark.asyncio
    async def test_returns_store_unchanged_when_no_code(self, agent_no_code):
        """When no preprocessing_code is set, preprocess should return store as-is."""
        store = SimpleVariableStore(name="original")
        result = await agent_no_code.preprocess(store)
        assert result is store

    @pytest.mark.asyncio
    async def test_passes_chat_transcript_in_variables(self, agent_with_preprocess):
        """When chat_transcript is provided, it should appear in variables dict."""
        store = SimpleVariableStore(name="original")
        transcript = "User: hi\nAssistant: hello"
        mock_response = _make_tool_response({})

        with MagicMock() as _:
            agent_with_preprocess._run_executable_code_block = AsyncMock(return_value=mock_response)
            await agent_with_preprocess.preprocess(store, chat_transcript=transcript)

            agent_with_preprocess._run_executable_code_block.assert_called_once()
            call_kwargs = agent_with_preprocess._run_executable_code_block.call_args.kwargs
            # Store is serialized to dict for Modal sandbox JSON compatibility
            assert call_kwargs["variables"] == {"store": store.model_dump(mode="json"), "chat_transcript": transcript}
            props = call_kwargs["executable_code"].input_schema["properties"]
            assert "chat_transcript" in props
            assert props["chat_transcript"] == {"type": "string"}

    @pytest.mark.asyncio
    async def test_works_without_chat_transcript(self, agent_with_preprocess):
        """When chat_transcript is not provided, variables should only contain store."""
        store = SimpleVariableStore(name="original")
        mock_response = _make_tool_response({})

        agent_with_preprocess._run_executable_code_block = AsyncMock(return_value=mock_response)
        await agent_with_preprocess.preprocess(store)

        agent_with_preprocess._run_executable_code_block.assert_called_once()
        call_kwargs = agent_with_preprocess._run_executable_code_block.call_args.kwargs
        # Store is serialized to dict for Modal sandbox JSON compatibility
        assert call_kwargs["variables"] == {"store": store.model_dump(mode="json")}
        props = call_kwargs["executable_code"].input_schema["properties"]
        assert "chat_transcript" not in props


# -- Postprocess tests --------------------------------------------------------

class TestPostprocess:
    """Tests for BaseAgent.postprocess()."""

    @pytest.mark.asyncio
    async def test_returns_store_unchanged_when_no_code(self, agent_no_code):
        """When no postprocessing_code is set, postprocess should return store as-is."""
        store = SimpleVariableStore(name="original")
        result = await agent_no_code.postprocess(store)
        assert result is store

    @pytest.mark.asyncio
    async def test_passes_chat_transcript_in_variables(self, agent_with_postprocess):
        """When chat_transcript is provided, it should appear in variables dict."""
        store = SimpleVariableStore(name="original")
        transcript = "User: hi\nAssistant: hello"
        mock_response = _make_tool_response({})

        agent_with_postprocess._run_executable_code_block = AsyncMock(return_value=mock_response)
        await agent_with_postprocess.postprocess(store, chat_transcript=transcript)

        agent_with_postprocess._run_executable_code_block.assert_called_once()
        call_kwargs = agent_with_postprocess._run_executable_code_block.call_args.kwargs
        # Store is serialized to dict for Modal sandbox JSON compatibility
        assert call_kwargs["variables"] == {"store": store.model_dump(mode="json"), "chat_transcript": transcript}
        props = call_kwargs["executable_code"].input_schema["properties"]
        assert "chat_transcript" in props
        assert props["chat_transcript"] == {"type": "string"}

    @pytest.mark.asyncio
    async def test_works_without_chat_transcript(self, agent_with_postprocess):
        """When chat_transcript is not provided, variables should only contain store."""
        store = SimpleVariableStore(name="original")
        mock_response = _make_tool_response({})

        agent_with_postprocess._run_executable_code_block = AsyncMock(return_value=mock_response)
        await agent_with_postprocess.postprocess(store)

        agent_with_postprocess._run_executable_code_block.assert_called_once()
        call_kwargs = agent_with_postprocess._run_executable_code_block.call_args.kwargs
        # Store is serialized to dict for Modal sandbox JSON compatibility
        assert call_kwargs["variables"] == {"store": store.model_dump(mode="json")}
        props = call_kwargs["executable_code"].input_schema["properties"]
        assert "chat_transcript" not in props
