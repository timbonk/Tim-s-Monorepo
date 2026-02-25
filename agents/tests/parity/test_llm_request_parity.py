"""
Core LLM Request Parity Tests.

Strategy:
- HIGH-LEVEL TESTS: Test everything that goes through the production LLM call functions
  - Chat: LLMClient.get_regular_response() → router.acompletion()
  - Voice: LLM.chat() → LLMStream._run() → router.acompletion()

- GRANULAR TESTS: Only for things that happen BEFORE the LLM call and can't be captured
  - RAG template injection (happens before get_regular_response)

All LLM calls are MOCKED - no real API calls.
"""

from unittest.mock import MagicMock, patch

import pytest

from tests.parity.utils import LLMCallCapture, StreamingLLMCallCapture, extract_text_from_content

# =============================================================================
# HIGH-LEVEL TESTS - Test complete pipeline through production functions
# =============================================================================


class TestHighLevelPipelines:
    """
    Test both pipelines at high level by mocking routers.

    These tests capture what's ACTUALLY sent to the LLM router,
    including messages, tools, model, etc.
    """

    # -------------------------------------------------------------------------
    # Basic: System + User + Tools
    # -------------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_chat_pipeline_basic(
        self, sample_system_prompt, sample_llm_action, mock_llm_response
    ):
        """Chat: Basic system + user message with tools."""
        from shared.enums import Models
        from shared.schemas import MessageRole, OpenAIMessage
        from shared.schemas.model_config import ModelConfig

        from agents.chat.llm_client import LLMClient
        from communication_manager.base import CommunicationManager
        from tools.tool_manager import ToolManager

        messages = [
            OpenAIMessage(role=MessageRole.SYSTEM, content=sample_system_prompt),
            OpenAIMessage(role=MessageRole.USER, content="What's the status of order #12345?"),
        ]

        capture = LLMCallCapture(mock_llm_response)

        with patch("agents.chat.llm_client.router") as mock_router:
            mock_router.acompletion = capture.capture
            mock_comm = MagicMock(spec=CommunicationManager)
            mock_tool_manager = MagicMock(spec=ToolManager)
            mock_tool_manager.tools = [sample_llm_action.get_tool_information()]

            await LLMClient.get_regular_response(
                messages=messages,
                model_config=ModelConfig(model=Models.GPT_4O),
                communication_manager=mock_comm,
                tool_manager=mock_tool_manager,
                store={},
            )

        sent = capture.get_last_call()

        assert len(sent["messages"]) == 2
        assert sent["messages"][0]["role"] == "system"
        assert sent["messages"][1]["role"] == "user"
        assert len(sent["tools"]) == 1
        assert sent["tools"][0]["function"]["name"] == "lookup_order"

    @pytest.mark.asyncio
    async def test_voice_pipeline_basic(self, sample_system_prompt, sample_llm_action):
        """Voice: Basic system + user message with tools."""
        from livekit.agents import llm
        from shared.enums import Models
        from shared.schemas.model_config import ModelConfig

        from plugins.litellm.llm import LLM

        chat_ctx = llm.ChatContext()
        chat_ctx.items.append(llm.ChatMessage(role="system", content=[sample_system_prompt]))
        chat_ctx.items.append(
            llm.ChatMessage(role="user", content=["What's the status of order #12345?"])
        )

        @llm.function_tool(
            name=sample_llm_action.name,
            description=sample_llm_action.description,
            raw_schema={
                "name": sample_llm_action.name,
                "description": sample_llm_action.description,
                "parameters": sample_llm_action.input_schema,
            },
        )
        async def lookup_order_tool(raw_arguments: dict):
            return {"status": "ok"}

        capture = StreamingLLMCallCapture()
        mock_router = MagicMock()
        mock_router.acompletion = capture.capture

        voice_llm = LLM(model_config=ModelConfig(model=Models.GPT_4O), router=mock_router)
        stream = voice_llm.chat(chat_ctx=chat_ctx, tools=[lookup_order_tool])
        await stream._run()

        sent = capture.get_last_call()

        assert len(sent["messages"]) == 2
        assert sent["messages"][0]["role"] == "system"
        assert sent["messages"][1]["role"] == "user"
        assert len(sent["tools"]) == 1
        assert sent["tools"][0]["function"]["name"] == "lookup_order"

    # -------------------------------------------------------------------------
    # Multi-turn: System + User + Assistant + User
    # -------------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_chat_pipeline_multiturn(
        self, sample_system_prompt, sample_llm_action, mock_llm_response
    ):
        """Chat: Multi-turn conversation with assistant message in history."""
        from shared.enums import Models
        from shared.schemas import MessageRole, OpenAIMessage
        from shared.schemas.model_config import ModelConfig

        from agents.chat.llm_client import LLMClient
        from communication_manager.base import CommunicationManager
        from tools.tool_manager import ToolManager

        messages = [
            OpenAIMessage(role=MessageRole.SYSTEM, content=sample_system_prompt),
            OpenAIMessage(role=MessageRole.USER, content="What's my order status?"),
            OpenAIMessage(
                role=MessageRole.ASSISTANT,
                content="I'd be happy to help. What's your order number?",
            ),
            OpenAIMessage(role=MessageRole.USER, content="Order #12345"),
        ]

        capture = LLMCallCapture(mock_llm_response)

        with patch("agents.chat.llm_client.router") as mock_router:
            mock_router.acompletion = capture.capture
            mock_comm = MagicMock(spec=CommunicationManager)
            mock_tool_manager = MagicMock(spec=ToolManager)
            mock_tool_manager.tools = [sample_llm_action.get_tool_information()]

            await LLMClient.get_regular_response(
                messages=messages,
                model_config=ModelConfig(model=Models.GPT_4O),
                communication_manager=mock_comm,
                tool_manager=mock_tool_manager,
                store={},
            )

        sent = capture.get_last_call()

        assert len(sent["messages"]) == 4
        assert sent["messages"][0]["role"] == "system"
        assert sent["messages"][1]["role"] == "user"
        assert sent["messages"][2]["role"] == "assistant"
        assert sent["messages"][3]["role"] == "user"
        assert "order number" in sent["messages"][2]["content"].lower()

    @pytest.mark.asyncio
    async def test_voice_pipeline_multiturn(self, sample_system_prompt, sample_llm_action):
        """Voice: Multi-turn conversation with assistant message in history."""
        from livekit.agents import llm
        from shared.enums import Models
        from shared.schemas.model_config import ModelConfig

        from plugins.litellm.llm import LLM

        chat_ctx = llm.ChatContext()
        chat_ctx.items.append(llm.ChatMessage(role="system", content=[sample_system_prompt]))
        chat_ctx.items.append(llm.ChatMessage(role="user", content=["What's my order status?"]))
        chat_ctx.items.append(
            llm.ChatMessage(
                role="assistant", content=["I'd be happy to help. What's your order number?"]
            )
        )
        chat_ctx.items.append(llm.ChatMessage(role="user", content=["Order #12345"]))

        @llm.function_tool(
            name=sample_llm_action.name,
            description=sample_llm_action.description,
            raw_schema={
                "name": sample_llm_action.name,
                "description": sample_llm_action.description,
                "parameters": sample_llm_action.input_schema,
            },
        )
        async def lookup_order_tool(raw_arguments: dict):
            return {"status": "ok"}

        capture = StreamingLLMCallCapture()
        mock_router = MagicMock()
        mock_router.acompletion = capture.capture

        voice_llm = LLM(model_config=ModelConfig(model=Models.GPT_4O), router=mock_router)
        stream = voice_llm.chat(chat_ctx=chat_ctx, tools=[lookup_order_tool])
        await stream._run()

        sent = capture.get_last_call()

        assert len(sent["messages"]) == 4
        assert sent["messages"][0]["role"] == "system"
        assert sent["messages"][1]["role"] == "user"
        assert sent["messages"][2]["role"] == "assistant"
        assert sent["messages"][3]["role"] == "user"
        assert "order number" in extract_text_from_content(sent["messages"][2]["content"]).lower()

    # -------------------------------------------------------------------------
    # Empty tools list
    # -------------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_chat_pipeline_no_tools(self, sample_system_prompt, mock_llm_response):
        """Chat: Conversation with no tools."""
        from shared.enums import Models
        from shared.schemas import MessageRole, OpenAIMessage
        from shared.schemas.model_config import ModelConfig

        from agents.chat.llm_client import LLMClient
        from communication_manager.base import CommunicationManager
        from tools.tool_manager import ToolManager

        messages = [
            OpenAIMessage(role=MessageRole.SYSTEM, content=sample_system_prompt),
            OpenAIMessage(role=MessageRole.USER, content="Hello, how are you?"),
        ]

        capture = LLMCallCapture(mock_llm_response)

        with patch("agents.chat.llm_client.router") as mock_router:
            mock_router.acompletion = capture.capture
            mock_comm = MagicMock(spec=CommunicationManager)
            mock_tool_manager = MagicMock(spec=ToolManager)
            mock_tool_manager.tools = []  # Empty tools

            await LLMClient.get_regular_response(
                messages=messages,
                model_config=ModelConfig(model=Models.GPT_4O),
                communication_manager=mock_comm,
                tool_manager=mock_tool_manager,
                store={},
            )

        sent = capture.get_last_call()

        assert len(sent["messages"]) == 2
        # Tools should be empty or not present
        assert sent.get("tools", []) == []

    @pytest.mark.asyncio
    async def test_voice_pipeline_no_tools(self, sample_system_prompt):
        """Voice: Conversation with no tools."""
        from livekit.agents import llm
        from shared.enums import Models
        from shared.schemas.model_config import ModelConfig

        from plugins.litellm.llm import LLM

        chat_ctx = llm.ChatContext()
        chat_ctx.items.append(llm.ChatMessage(role="system", content=[sample_system_prompt]))
        chat_ctx.items.append(llm.ChatMessage(role="user", content=["Hello, how are you?"]))

        capture = StreamingLLMCallCapture()
        mock_router = MagicMock()
        mock_router.acompletion = capture.capture

        voice_llm = LLM(model_config=ModelConfig(model=Models.GPT_4O), router=mock_router)
        stream = voice_llm.chat(chat_ctx=chat_ctx, tools=[])  # Empty tools
        await stream._run()

        sent = capture.get_last_call()

        assert len(sent["messages"]) == 2
        # Tools should be empty or not present
        assert sent.get("tools", []) == []

    # -------------------------------------------------------------------------
    # Tool call + Tool result in history (after tool execution)
    # -------------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_chat_pipeline_with_tool_history(
        self, sample_system_prompt, sample_llm_action, mock_llm_response
    ):
        """Chat: Conversation with tool call and tool result in history."""
        from shared.enums import Models
        from shared.schemas import Function, MessageRole, OpenAIMessage, ToolCall
        from shared.schemas.model_config import ModelConfig

        from agents.chat.llm_client import LLMClient
        from communication_manager.base import CommunicationManager
        from tools.tool_manager import ToolManager

        tool_call_id = "call_abc123"

        messages = [
            OpenAIMessage(role=MessageRole.SYSTEM, content=sample_system_prompt),
            OpenAIMessage(role=MessageRole.USER, content="What's my order status for #12345?"),
            # Assistant made a tool call
            OpenAIMessage(
                role=MessageRole.ASSISTANT,
                content=None,
                tool_calls=[
                    ToolCall(
                        id=tool_call_id,
                        type="function",
                        function=Function(name="lookup_order", arguments='{"order_id": "12345"}'),
                    )
                ],
            ),
            # Tool result
            OpenAIMessage(
                role=MessageRole.TOOL,
                content='{"status": "shipped", "tracking": "1Z999"}',
                tool_call_id=tool_call_id,
            ),
        ]

        capture = LLMCallCapture(mock_llm_response)

        with patch("agents.chat.llm_client.router") as mock_router:
            mock_router.acompletion = capture.capture
            mock_comm = MagicMock(spec=CommunicationManager)
            mock_tool_manager = MagicMock(spec=ToolManager)
            mock_tool_manager.tools = [sample_llm_action.get_tool_information()]

            await LLMClient.get_regular_response(
                messages=messages,
                model_config=ModelConfig(model=Models.GPT_4O),
                communication_manager=mock_comm,
                tool_manager=mock_tool_manager,
                store={},
            )

        sent = capture.get_last_call()

        assert len(sent["messages"]) == 4
        assert sent["messages"][0]["role"] == "system"
        assert sent["messages"][1]["role"] == "user"
        assert sent["messages"][2]["role"] == "assistant"
        assert sent["messages"][3]["role"] == "tool"

        # Verify tool call structure
        assert sent["messages"][2].get("tool_calls") is not None
        assert sent["messages"][2]["tool_calls"][0]["id"] == tool_call_id

        # Verify tool result
        assert sent["messages"][3]["tool_call_id"] == tool_call_id
        assert "shipped" in sent["messages"][3]["content"]

    @pytest.mark.asyncio
    async def test_voice_pipeline_with_tool_history(self, sample_system_prompt, sample_llm_action):
        """Voice: Conversation with tool call and tool result in history."""
        from livekit.agents import llm
        from shared.enums import Models
        from shared.schemas.model_config import ModelConfig

        from plugins.litellm.llm import LLM

        tool_call_id = "call_abc123"

        chat_ctx = llm.ChatContext()
        chat_ctx.items.append(llm.ChatMessage(role="system", content=[sample_system_prompt]))
        chat_ctx.items.append(
            llm.ChatMessage(role="user", content=["What's my order status for #12345?"])
        )

        # Assistant made a tool call - in LiveKit, this is a FunctionToolCall item
        chat_ctx.items.append(
            llm.FunctionToolCall(
                call_id=tool_call_id, name="lookup_order", arguments='{"order_id": "12345"}'
            )
        )

        # Tool result
        chat_ctx.items.append(
            llm.FunctionCallOutput(
                call_id=tool_call_id,
                name="lookup_order",
                output='{"status": "shipped", "tracking": "1Z999"}',
                is_error=False,
            )
        )

        @llm.function_tool(
            name=sample_llm_action.name,
            description=sample_llm_action.description,
            raw_schema={
                "name": sample_llm_action.name,
                "description": sample_llm_action.description,
                "parameters": sample_llm_action.input_schema,
            },
        )
        async def lookup_order_tool(raw_arguments: dict):
            return {"status": "ok"}

        capture = StreamingLLMCallCapture()
        mock_router = MagicMock()
        mock_router.acompletion = capture.capture

        voice_llm = LLM(model_config=ModelConfig(model=Models.GPT_4O), router=mock_router)
        stream = voice_llm.chat(chat_ctx=chat_ctx, tools=[lookup_order_tool])
        await stream._run()

        sent = capture.get_last_call()

        # Voice converts FunctionToolCall differently than Chat - verify core structure
        assert len(sent["messages"]) >= 3
        assert sent["messages"][0]["role"] == "system"
        assert sent["messages"][1]["role"] == "user"

        # Find and verify tool result message
        tool_msg = next((m for m in sent["messages"] if m["role"] == "tool"), None)
        assert tool_msg is not None
        assert tool_msg["tool_call_id"] == tool_call_id
        assert "shipped" in tool_msg["content"]

    # -------------------------------------------------------------------------
    # Multiple tools
    # -------------------------------------------------------------------------

    @pytest.mark.asyncio
    async def test_chat_pipeline_multiple_tools(self, sample_system_prompt, mock_llm_response):
        """Chat: Conversation with multiple tools available."""
        from datetime import datetime

        from shared.enums import Models
        from shared.schemas import MessageRole, OpenAIMessage
        from shared.schemas.model_config import ModelConfig

        from agents.chat.llm_client import LLMClient
        from communication_manager.base import CommunicationManager
        from tools.tool_manager import ToolManager
        from tools.types import HTTPMethod, LLMAction

        tool1 = LLMAction(
            id="tool1",
            name="lookup_order",
            description="Look up order status",
            org_id="test",
            user_id="test",
            method=HTTPMethod.GET,
            url="https://api.example.com/orders",
            input_schema={"type": "object", "properties": {"order_id": {"type": "string"}}},
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )
        tool2 = LLMAction(
            id="tool2",
            name="cancel_order",
            description="Cancel an order",
            org_id="test",
            user_id="test",
            method=HTTPMethod.POST,
            url="https://api.example.com/cancel",
            input_schema={
                "type": "object",
                "properties": {"order_id": {"type": "string"}, "reason": {"type": "string"}},
            },
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )

        messages = [
            OpenAIMessage(role=MessageRole.SYSTEM, content=sample_system_prompt),
            OpenAIMessage(role=MessageRole.USER, content="I need help with my order"),
        ]

        capture = LLMCallCapture(mock_llm_response)

        with patch("agents.chat.llm_client.router") as mock_router:
            mock_router.acompletion = capture.capture
            mock_comm = MagicMock(spec=CommunicationManager)
            mock_tool_manager = MagicMock(spec=ToolManager)
            mock_tool_manager.tools = [tool1.get_tool_information(), tool2.get_tool_information()]

            await LLMClient.get_regular_response(
                messages=messages,
                model_config=ModelConfig(model=Models.GPT_4O),
                communication_manager=mock_comm,
                tool_manager=mock_tool_manager,
                store={},
            )

        sent = capture.get_last_call()

        assert len(sent["tools"]) == 2
        tool_names = {t["function"]["name"] for t in sent["tools"]}
        assert "lookup_order" in tool_names
        assert "cancel_order" in tool_names

    @pytest.mark.asyncio
    async def test_voice_pipeline_multiple_tools(self, sample_system_prompt):
        """Voice: Conversation with multiple tools available."""
        from livekit.agents import llm
        from shared.enums import Models
        from shared.schemas.model_config import ModelConfig

        from plugins.litellm.llm import LLM

        chat_ctx = llm.ChatContext()
        chat_ctx.items.append(llm.ChatMessage(role="system", content=[sample_system_prompt]))
        chat_ctx.items.append(llm.ChatMessage(role="user", content=["I need help with my order"]))

        @llm.function_tool(
            name="lookup_order",
            description="Look up order status",
            raw_schema={
                "name": "lookup_order",
                "description": "Look up order status",
                "parameters": {"type": "object", "properties": {"order_id": {"type": "string"}}},
            },
        )
        async def lookup_order_tool(raw_arguments: dict):
            return {"status": "ok"}

        @llm.function_tool(
            name="cancel_order",
            description="Cancel an order",
            raw_schema={
                "name": "cancel_order",
                "description": "Cancel an order",
                "parameters": {
                    "type": "object",
                    "properties": {"order_id": {"type": "string"}, "reason": {"type": "string"}},
                },
            },
        )
        async def cancel_order_tool(raw_arguments: dict):
            return {"status": "cancelled"}

        capture = StreamingLLMCallCapture()
        mock_router = MagicMock()
        mock_router.acompletion = capture.capture

        voice_llm = LLM(model_config=ModelConfig(model=Models.GPT_4O), router=mock_router)
        stream = voice_llm.chat(chat_ctx=chat_ctx, tools=[lookup_order_tool, cancel_order_tool])
        await stream._run()

        sent = capture.get_last_call()

        assert len(sent["tools"]) == 2
        tool_names = {t["function"]["name"] for t in sent["tools"]}
        assert "lookup_order" in tool_names
        assert "cancel_order" in tool_names


# =============================================================================
# PARITY COMPARISON TESTS - Run both pipelines and compare
# =============================================================================


class TestParity:
    """
    Run BOTH Chat and Voice pipelines and compare outputs.
    These are the core parity tests.
    """

    @pytest.mark.asyncio
    async def test_basic_parity(self, sample_system_prompt, sample_llm_action, mock_llm_response):
        """Parity: Basic system + user + tools."""
        from livekit.agents import llm
        from shared.enums import Models
        from shared.schemas import MessageRole, OpenAIMessage
        from shared.schemas.model_config import ModelConfig

        from agents.chat.llm_client import LLMClient
        from communication_manager.base import CommunicationManager
        from plugins.litellm.llm import LLM
        from tools.tool_manager import ToolManager

        # ===== CHAT =====
        chat_messages = [
            OpenAIMessage(role=MessageRole.SYSTEM, content=sample_system_prompt),
            OpenAIMessage(role=MessageRole.USER, content="What's the status of order #12345?"),
        ]

        chat_capture = LLMCallCapture(mock_llm_response)

        with patch("agents.chat.llm_client.router") as mock_router:
            mock_router.acompletion = chat_capture.capture
            mock_comm = MagicMock(spec=CommunicationManager)
            mock_tool_manager = MagicMock(spec=ToolManager)
            mock_tool_manager.tools = [sample_llm_action.get_tool_information()]

            await LLMClient.get_regular_response(
                messages=chat_messages,
                model_config=ModelConfig(model=Models.GPT_4O),
                communication_manager=mock_comm,
                tool_manager=mock_tool_manager,
                store={},
            )

        chat_req = chat_capture.get_last_call()

        # ===== VOICE =====
        voice_ctx = llm.ChatContext()
        voice_ctx.items.append(llm.ChatMessage(role="system", content=[sample_system_prompt]))
        voice_ctx.items.append(
            llm.ChatMessage(role="user", content=["What's the status of order #12345?"])
        )

        @llm.function_tool(
            name=sample_llm_action.name,
            description=sample_llm_action.description,
            raw_schema={
                "name": sample_llm_action.name,
                "description": sample_llm_action.description,
                "parameters": sample_llm_action.input_schema,
            },
        )
        async def lookup_order_tool(raw_arguments: dict):
            return {"status": "ok"}

        voice_capture = StreamingLLMCallCapture()
        mock_voice_router = MagicMock()
        mock_voice_router.acompletion = voice_capture.capture

        voice_llm = LLM(model_config=ModelConfig(model=Models.GPT_4O), router=mock_voice_router)
        stream = voice_llm.chat(chat_ctx=voice_ctx, tools=[lookup_order_tool])
        await stream._run()

        voice_req = voice_capture.get_last_call()

        # ===== COMPARE =====
        assert len(chat_req["messages"]) == len(voice_req["messages"])
        assert chat_req["model"] == voice_req["model"]
        assert len(chat_req["tools"]) == len(voice_req["tools"])

        for idx, (c, v) in enumerate(zip(chat_req["messages"], voice_req["messages"], strict=True)):
            assert c["role"] == v["role"], f"Role mismatch at {idx}"
            assert extract_text_from_content(c["content"]) == extract_text_from_content(
                v["content"]
            )

        assert chat_req["tools"][0]["function"]["name"] == voice_req["tools"][0]["function"]["name"]

    @pytest.mark.asyncio
    async def test_multiturn_parity(
        self, sample_system_prompt, sample_llm_action, mock_llm_response
    ):
        """Parity: Multi-turn conversation."""
        from livekit.agents import llm
        from shared.enums import Models
        from shared.schemas import MessageRole, OpenAIMessage
        from shared.schemas.model_config import ModelConfig

        from agents.chat.llm_client import LLMClient
        from communication_manager.base import CommunicationManager
        from plugins.litellm.llm import LLM
        from tools.tool_manager import ToolManager

        # ===== CHAT =====
        chat_messages = [
            OpenAIMessage(role=MessageRole.SYSTEM, content=sample_system_prompt),
            OpenAIMessage(role=MessageRole.USER, content="Hi there"),
            OpenAIMessage(role=MessageRole.ASSISTANT, content="Hello! How can I help?"),
            OpenAIMessage(role=MessageRole.USER, content="Order #12345 please"),
        ]

        chat_capture = LLMCallCapture(mock_llm_response)

        with patch("agents.chat.llm_client.router") as mock_router:
            mock_router.acompletion = chat_capture.capture
            mock_comm = MagicMock(spec=CommunicationManager)
            mock_tool_manager = MagicMock(spec=ToolManager)
            mock_tool_manager.tools = [sample_llm_action.get_tool_information()]

            await LLMClient.get_regular_response(
                messages=chat_messages,
                model_config=ModelConfig(model=Models.GPT_4O),
                communication_manager=mock_comm,
                tool_manager=mock_tool_manager,
                store={},
            )

        chat_req = chat_capture.get_last_call()

        # ===== VOICE =====
        voice_ctx = llm.ChatContext()
        voice_ctx.items.append(llm.ChatMessage(role="system", content=[sample_system_prompt]))
        voice_ctx.items.append(llm.ChatMessage(role="user", content=["Hi there"]))
        voice_ctx.items.append(
            llm.ChatMessage(role="assistant", content=["Hello! How can I help?"])
        )
        voice_ctx.items.append(llm.ChatMessage(role="user", content=["Order #12345 please"]))

        @llm.function_tool(
            name=sample_llm_action.name,
            description=sample_llm_action.description,
            raw_schema={
                "name": sample_llm_action.name,
                "description": sample_llm_action.description,
                "parameters": sample_llm_action.input_schema,
            },
        )
        async def lookup_order_tool(raw_arguments: dict):
            return {"status": "ok"}

        voice_capture = StreamingLLMCallCapture()
        mock_voice_router = MagicMock()
        mock_voice_router.acompletion = voice_capture.capture

        voice_llm = LLM(model_config=ModelConfig(model=Models.GPT_4O), router=mock_voice_router)
        stream = voice_llm.chat(chat_ctx=voice_ctx, tools=[lookup_order_tool])
        await stream._run()

        voice_req = voice_capture.get_last_call()

        # ===== COMPARE =====
        assert len(chat_req["messages"]) == len(voice_req["messages"]) == 4

        for idx, (c, v) in enumerate(zip(chat_req["messages"], voice_req["messages"], strict=True)):
            assert c["role"] == v["role"], f"Role mismatch at {idx}"
            assert extract_text_from_content(c["content"]) == extract_text_from_content(
                v["content"]
            )

    @pytest.mark.asyncio
    async def test_tool_history_parity(
        self, sample_system_prompt, sample_llm_action, mock_llm_response
    ):
        """Parity: Conversation with tool call and result in history."""
        from livekit.agents import llm
        from shared.enums import Models
        from shared.schemas import Function, MessageRole, OpenAIMessage, ToolCall
        from shared.schemas.model_config import ModelConfig

        from agents.chat.llm_client import LLMClient
        from communication_manager.base import CommunicationManager
        from plugins.litellm.llm import LLM
        from tools.tool_manager import ToolManager

        tool_call_id = "call_xyz789"

        # ===== CHAT =====
        chat_messages = [
            OpenAIMessage(role=MessageRole.SYSTEM, content=sample_system_prompt),
            OpenAIMessage(role=MessageRole.USER, content="Check order #999"),
            OpenAIMessage(
                role=MessageRole.ASSISTANT,
                content=None,
                tool_calls=[
                    ToolCall(
                        id=tool_call_id,
                        type="function",
                        function=Function(name="lookup_order", arguments='{"order_id": "999"}'),
                    )
                ],
            ),
            OpenAIMessage(
                role=MessageRole.TOOL, content='{"status": "delivered"}', tool_call_id=tool_call_id
            ),
        ]

        chat_capture = LLMCallCapture(mock_llm_response)

        with patch("agents.chat.llm_client.router") as mock_router:
            mock_router.acompletion = chat_capture.capture
            mock_comm = MagicMock(spec=CommunicationManager)
            mock_tool_manager = MagicMock(spec=ToolManager)
            mock_tool_manager.tools = [sample_llm_action.get_tool_information()]

            await LLMClient.get_regular_response(
                messages=chat_messages,
                model_config=ModelConfig(model=Models.GPT_4O),
                communication_manager=mock_comm,
                tool_manager=mock_tool_manager,
                store={},
            )

        chat_req = chat_capture.get_last_call()

        # ===== VOICE =====
        voice_ctx = llm.ChatContext()
        voice_ctx.items.append(llm.ChatMessage(role="system", content=[sample_system_prompt]))
        voice_ctx.items.append(llm.ChatMessage(role="user", content=["Check order #999"]))

        # In LiveKit, tool calls are FunctionToolCall items
        voice_ctx.items.append(
            llm.FunctionToolCall(
                call_id=tool_call_id, name="lookup_order", arguments='{"order_id": "999"}'
            )
        )

        voice_ctx.items.append(
            llm.FunctionCallOutput(
                call_id=tool_call_id,
                name="lookup_order",
                output='{"status": "delivered"}',
                is_error=False,
            )
        )

        @llm.function_tool(
            name=sample_llm_action.name,
            description=sample_llm_action.description,
            raw_schema={
                "name": sample_llm_action.name,
                "description": sample_llm_action.description,
                "parameters": sample_llm_action.input_schema,
            },
        )
        async def lookup_order_tool(raw_arguments: dict):
            return {"status": "ok"}

        voice_capture = StreamingLLMCallCapture()
        mock_voice_router = MagicMock()
        mock_voice_router.acompletion = voice_capture.capture

        voice_llm = LLM(model_config=ModelConfig(model=Models.GPT_4O), router=mock_voice_router)
        stream = voice_llm.chat(chat_ctx=voice_ctx, tools=[lookup_order_tool])
        await stream._run()

        voice_req = voice_capture.get_last_call()

        # ===== COMPARE =====
        # Both should have system and user messages
        assert chat_req["messages"][0]["role"] == "system"
        assert voice_req["messages"][0]["role"] == "system"
        assert chat_req["messages"][1]["role"] == "user"
        assert voice_req["messages"][1]["role"] == "user"

        # Both should have tool result with same content
        chat_tool = next((m for m in chat_req["messages"] if m["role"] == "tool"), None)
        voice_tool = next((m for m in voice_req["messages"] if m["role"] == "tool"), None)

        assert chat_tool is not None
        assert voice_tool is not None
        assert chat_tool["tool_call_id"] == voice_tool["tool_call_id"]
        assert chat_tool["content"] == voice_tool["content"]

    @pytest.mark.asyncio
    async def test_no_tools_parity(self, sample_system_prompt, mock_llm_response):
        """Parity: Conversation with no tools."""
        from livekit.agents import llm
        from shared.enums import Models
        from shared.schemas import MessageRole, OpenAIMessage
        from shared.schemas.model_config import ModelConfig

        from agents.chat.llm_client import LLMClient
        from communication_manager.base import CommunicationManager
        from plugins.litellm.llm import LLM
        from tools.tool_manager import ToolManager

        # ===== CHAT =====
        chat_messages = [
            OpenAIMessage(role=MessageRole.SYSTEM, content=sample_system_prompt),
            OpenAIMessage(role=MessageRole.USER, content="Just saying hello"),
        ]

        chat_capture = LLMCallCapture(mock_llm_response)

        with patch("agents.chat.llm_client.router") as mock_router:
            mock_router.acompletion = chat_capture.capture
            mock_comm = MagicMock(spec=CommunicationManager)
            mock_tool_manager = MagicMock(spec=ToolManager)
            mock_tool_manager.tools = []

            await LLMClient.get_regular_response(
                messages=chat_messages,
                model_config=ModelConfig(model=Models.GPT_4O),
                communication_manager=mock_comm,
                tool_manager=mock_tool_manager,
                store={},
            )

        chat_req = chat_capture.get_last_call()

        # ===== VOICE =====
        voice_ctx = llm.ChatContext()
        voice_ctx.items.append(llm.ChatMessage(role="system", content=[sample_system_prompt]))
        voice_ctx.items.append(llm.ChatMessage(role="user", content=["Just saying hello"]))

        voice_capture = StreamingLLMCallCapture()
        mock_voice_router = MagicMock()
        mock_voice_router.acompletion = voice_capture.capture

        voice_llm = LLM(model_config=ModelConfig(model=Models.GPT_4O), router=mock_voice_router)
        stream = voice_llm.chat(chat_ctx=voice_ctx, tools=[])
        await stream._run()

        voice_req = voice_capture.get_last_call()

        # ===== COMPARE =====
        assert len(chat_req["messages"]) == len(voice_req["messages"]) == 2
        assert chat_req.get("tools", []) == voice_req.get("tools", []) == []

        for c, v in zip(chat_req["messages"], voice_req["messages"], strict=True):
            assert c["role"] == v["role"]
            assert extract_text_from_content(c["content"]) == extract_text_from_content(
                v["content"]
            )
