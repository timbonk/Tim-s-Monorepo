"""
Shared utilities for LLM parity tests.
"""

from typing import Any
from unittest.mock import MagicMock


class LLMCallCapture:
    """
    Captures LLM calls made to routers for comparison.

    Used to mock router.acompletion() and capture the actual kwargs sent,
    allowing us to verify both pipelines send equivalent requests.

    Usage:
        capture = LLMCallCapture(mock_response)
        with patch("module.router") as mock:
            mock.acompletion = capture.capture
            await some_function()

        sent = capture.get_last_call()
        assert sent["messages"][0]["role"] == "system"
    """

    def __init__(self, mock_response):
        self.calls: list[dict[str, Any]] = []
        self.mock_response = mock_response

    async def capture(self, **kwargs):
        self.calls.append(kwargs)
        return self.mock_response

    def get_last_call(self) -> dict[str, Any]:
        return self.calls[-1] if self.calls else {}

    def get_messages(self) -> list[dict]:
        return self.get_last_call().get("messages", [])

    def get_tools(self) -> list[dict]:
        return self.get_last_call().get("tools", [])

    def reset(self):
        self.calls = []


def extract_text_from_content(content) -> str:
    """
    Extract text from LLM message content.

    Handles both formats that Chat and Voice may use:
    - String: "Hello world"
    - Array: [{"type": "text", "text": "Hello"}, ...]

    This is needed because:
    - Chat typically sends string content
    - Voice may send array content (LiveKit format)
    - Both are valid OpenAI API formats
    """
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(
            item.get("text", "") if isinstance(item, dict) else str(item)
            for item in content
        ).strip()
    return str(content)


class StreamingLLMCallCapture:
    """
    Captures LLM calls for Voice pipeline (which uses streaming).

    Voice calls router.acompletion(stream=True), which returns an async generator.
    This class captures the kwargs AND returns a mock streaming response.

    Usage:
        capture = StreamingLLMCallCapture()
        mock_router = MagicMock()
        mock_router.acompletion = capture.capture

        voice_llm = LLM(model_config=ModelConfig(model=Models.GPT_4O), router=mock_router)
        stream = voice_llm.chat(chat_ctx=ctx, tools=[])
        await stream._run()

        sent = capture.get_last_call()
    """

    def __init__(self, response_text: str = "I'd be happy to help!"):
        self.calls: list[dict[str, Any]] = []
        self.response_text = response_text

    async def capture(self, **kwargs):
        """Capture call and return mock streaming response."""
        self.calls.append(kwargs)

        # Return async generator that yields chunks
        async def stream_response():
            # Yield a single chunk with the response
            chunk = MagicMock()
            chunk.id = "test_chunk_id"
            chunk.choices = [MagicMock()]
            chunk.choices[0].delta = MagicMock()
            chunk.choices[0].delta.content = self.response_text
            chunk.choices[0].delta.tool_calls = None
            chunk.choices[0].finish_reason = "stop"
            # Configure mock to handle usage checks
            chunk.get = MagicMock(return_value={"prompt_tokens": 10, "completion_tokens": 5})
            yield chunk

        return stream_response()

    def get_last_call(self) -> dict[str, Any]:
        return self.calls[-1] if self.calls else {}

    def get_messages(self) -> list[dict]:
        return self.get_last_call().get("messages", [])

    def get_tools(self) -> list[dict]:
        return self.get_last_call().get("tools", [])

    def reset(self):
        self.calls = []
