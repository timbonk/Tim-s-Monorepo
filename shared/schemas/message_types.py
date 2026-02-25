"""
Shared message types used across agents, giga_support, and jobs services.

This is the canonical definition - all services should import from here.
"""
from enum import StrEnum
from typing import Any, List, Literal, Optional

from pydantic import BaseModel, Field

from shared.utils.time_utils import get_current_timestamp_ms

__all__ = [
    "DocumentPreview",
    "Function",
    "ImageInput",
    "MessageRole",
    "OpenAIMessage",
    "OpenAIUrl",
    "TextInput",
    "ToolCall",
]


class MessageRole(StrEnum):
    """Role of a message sender. StrEnum so members ARE strings."""
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
    TOOL = "tool"


class DocumentPreview(BaseModel):
    """Preview of a RAG document source."""
    id: str
    source: str | None = None
    title: str | None = None


class Function(BaseModel):
    """Function definition for tool calls."""
    arguments: str
    description: str | None = ""
    name: str


class ToolCall(BaseModel):
    """A tool/function call from an assistant message."""
    id: str
    type: Literal["function"] = "function"
    function: Function


class OpenAIUrl(BaseModel):
    """URL wrapper for image inputs."""
    url: str  # Https or Http


class ImageInput(BaseModel):
    """Image content in a message."""
    type: Literal["image_url"] = "image_url"
    image_url: OpenAIUrl


class TextInput(BaseModel):
    """Text content in a message."""
    type: Literal["text"] = "text"
    text: str


class OpenAIMessage(BaseModel):
    """
    Represents a message in an OpenAI-style conversation.
    
    This model consolidates definitions from agents, giga_support, and jobs services.
    Frontend-only fields (ui_meta, logs) are NOT included here - see TicketDisplayMessage
    in giga_support for those.
    """
    # --- Common fields (all services) ---
    message_id: Optional[str] = Field(default=None, description="Message ID")
    role: MessageRole = Field(description="Role of the message sender")
    content: str | list[ImageInput | TextInput] | None = None
    tool_call_id: str | None = Field(
        default=None, description="Tool call id if the message is a tool call response"
    )
    tool_calls: list[ToolCall] | None = Field(
        default=None, description="Tool calls if the message is a tool call response"
    )
    timestamp: int | None = Field(
        default_factory=get_current_timestamp_ms,
        description="Message timestamp in epoch milliseconds",
    )
    sources: list[DocumentPreview] = Field(
        default=[], description="Rag sources used when generating this message"
    )
    variable_store: dict[str, Any] | None = Field(
        default=None,
        description="Variable store values at the time this message was created",
    )
    thinking_blocks: Optional[List[Any]] = Field(
        default=None,
        description="Model-provided reasoning traces returned by Claude thinking responses.",
    )
    injected_scenario_ids: list[str] | None = Field(
        default=None,
        description="IDs of scenarios proposed for injection on this turn (pre-dedup)",
    )

    # --- Voice fields (agents-specific but harmless for others) ---
    duration_ms: float | None = Field(
        default=None,
        description="Time taken (in milliseconds) for the associated tool / API call to complete. Only populated for tool response messages.",
    )
    speech_id: str | None = Field(
        default=None,
        description="LiveKit speech handle ID for correlating with latency metrics",
    )
    eou_delay_ms: float | None = Field(
        default=None, description="End-of-utterance delay in milliseconds"
    )
    llm_ttft_ms: float | None = Field(
        default=None, description="LLM time to first token in milliseconds"
    )
    tts_ttfb_ms: float | None = Field(
        default=None, description="TTS time to first byte in milliseconds"
    )
    e2e_latency_ms: float | None = Field(
        default=None,
        description="End-to-end latency (EOU + TTFT + TTFB) in milliseconds",
    )

    # Hallucination detection fields - only set on correction messages
    hallucination_detected: bool = Field(
        default=False,
        description="True if this is a corrected response, False otherwise",
    )
    hallucination_reason: Optional[str] = Field(
        default=None,
        description="Why the original response was flagged (only on correction messages)",
    )
    hallucination_full_text: Optional[str] = Field(
        default=None,
        description="The problematic text from the original response (only on correction messages)",
    )

    def to_elastic_format(self) -> dict:
        """Convert message to Elasticsearch-friendly format with proper content structure."""
        if isinstance(self.content, str):
            self.content = [TextInput(text=self.content)]
        return self.model_dump(mode="json")

    def get_text_content(self) -> Optional[str]:
        """Return the first text snippet in the content payload (if any).
        
        NOTE: For multimodal content with multiple TextInput items interleaved with images,
        this only returns the first text segment. Use a method that concatenates
        all text segments instead.
        """
        if isinstance(self.content, str):
            return self.content
        if isinstance(self.content, list):
            for item in self.content:
                if isinstance(item, TextInput):
                    return item.text
        return None

    @staticmethod
    def get_conv_history_str(messages: List["OpenAIMessage"]) -> str:
        """Format a list of messages as a conversation transcript string."""
        message_str = ""
        for message in messages:
            role_prefix = ""
            if message.role == "user":
                role_prefix = "User:"
            elif message.role == "assistant":
                role_prefix = "Assistant:"
            elif message.role == "tool":
                role_prefix = "Tool Response:"
            elif message.role == "system":
                continue
            else:
                role_prefix = f"{message.role.capitalize()}:"

            content_text = ""
            if isinstance(message.content, str):
                content_text = message.content
            elif isinstance(message.content, list):
                text_parts = []
                for item in message.content:
                    if isinstance(item, TextInput):
                        text_parts.append(item.text)
                content_text = " ".join(text_parts)
            elif message.content is None:
                content_text = ""
            else:
                content_text = str(message.content)

            if role_prefix and content_text.strip():
                message_str += f"{role_prefix} {content_text}\n"

            if message.role == "assistant" and message.tool_calls:
                tool_call_strs = []
                for tool_call in message.tool_calls:
                    if tool_call.type == "function" and tool_call.function:
                        args = tool_call.function.arguments or ""
                        tool_call_strs.append(
                            f"Function Call: {tool_call.function.name}({args})"
                        )

                if tool_call_strs:
                    message_str += f"Assistant: {', '.join(tool_call_strs)}\n"

        return message_str.strip()

    @staticmethod
    def extract_injected_scenario_ids(messages: List["OpenAIMessage"]) -> List[str]:
        """
        Extract injected scenario IDs from messages in injection order.
        The classifier already dedupes, so each turn only contains new scenarios.
        """
        ordered_ids: List[str] = []
        for message in messages:
            if message.role == "assistant" and message.injected_scenario_ids:
                ordered_ids.extend(message.injected_scenario_ids)
        return ordered_ids
