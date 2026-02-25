import uuid
from enum import StrEnum

from pydantic import BaseModel, Field
from shared.schemas import OpenAIMessage

from metrics.utils import get_current_time_ms


class EventType(StrEnum):
    """Supported event categories for a session lifecycle."""

    ASSISTANT_MESSAGE = "assistant_message"
    USER_MESSAGE = "user_message"
    TOOL_CALL = "tool_call"
    TOOL_RESPONSE = "tool_response"
    SESSION_STARTED = "session_started"
    SESSION_ENDED = "session_ended"
    ERROR_OCCURRED = "error_occurred"
    TRANSFER = "transfer"


class BaseEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: EventManager.generate_event_id())
    session_id: str
    external_conversation_id: str | None = None
    timestamp: int = Field(default_factory=lambda: get_current_time_ms())
    event_order: int | None = None
    event_type: EventType

    class Config:
        arbitrary_types_allowed = True
        allow_mutation = False


# --- Concrete event definitions ------------------------------------------------

class AssistantMessageEvent(BaseEvent):
    event_type: EventType = Field(default=EventType.ASSISTANT_MESSAGE)
    message: OpenAIMessage


class UserMessageEvent(BaseEvent):
    event_type: EventType = Field(default=EventType.USER_MESSAGE)
    message: OpenAIMessage


class ToolCallEvent(BaseEvent):
    event_type: EventType = Field(default=EventType.TOOL_CALL)
    message: OpenAIMessage


class ToolResponseEvent(BaseEvent):
    event_type: EventType = Field(default=EventType.TOOL_RESPONSE)
    message: OpenAIMessage


class SessionStartedEvent(BaseEvent):
    event_type: EventType = Field(default=EventType.SESSION_STARTED)


class SessionEndedEvent(BaseEvent):
    event_type: EventType = Field(default=EventType.SESSION_ENDED)


class ErrorOccurredEvent(BaseEvent):
    event_type: EventType = Field(default=EventType.ERROR_OCCURRED)
    text: str


class TransferEvent(BaseEvent):
    event_type: EventType = Field(default=EventType.TRANSFER)
    reason: str
    transfer_from: str | None = None
    transfer_to: str | None = None
    dtmf_digits: str | None = None

# --- Event manager -------------------------------------------------------------


class EventManager:
    """Utility class for registering and retrieving session events."""

    def __init__(self, session_id: str) -> None:
        self._session_id: str = session_id
        self._events: list[BaseEvent] = []

    @staticmethod
    def generate_event_id() -> str:
        return f"e_{uuid.uuid4()}"

    @property
    def events(self) -> list[BaseEvent]:
        """Return a snapshot of all recorded events."""
        return list(self._events)

    @property
    def next_event_order(self) -> int:
        return len(self._events) + 1

    def add_event(self, event: BaseEvent) -> None:
        event.event_order = self.next_event_order
        self._events.append(event)

    def add_conversation_item(self, message: OpenAIMessage) -> None:
        if message.role == "assistant" and not message.tool_calls:
            self.add_event(AssistantMessageEvent(message=message, session_id=self._session_id))
        elif message.role == "assistant" and message.tool_calls:
            self.add_event(ToolCallEvent(message=message, session_id=self._session_id))
        elif message.role == "user":
            self.add_event(UserMessageEvent(message=message, session_id=self._session_id))
        elif message.role == "tool":
            self.add_event(ToolResponseEvent(message=message, session_id=self._session_id))
        elif message.role == "system":
            pass
        else:
            raise ValueError(f"Invalid role: {message.role}")

    def mark_session_started(self) -> None:
        self.add_event(SessionStartedEvent(session_id=self._session_id))

    def mark_session_ended(self) -> None:
        self.add_event(SessionEndedEvent(session_id=self._session_id))

    def record_error(self, text: str) -> None:
        self.add_event(ErrorOccurredEvent(text=text, session_id=self._session_id))

    def record_transfer(self, reason: str, transfer_from: str | None = None, transfer_to: str | None = None, dtmf_digits: str | None = None) -> None:
        self.add_event(TransferEvent(reason=reason, transfer_from=transfer_from, transfer_to=transfer_to, dtmf_digits=dtmf_digits, session_id=self._session_id))

