from typing import Any

from pydantic import BaseModel
from shared.schemas import OpenAIMessage


class ClientSideToolCall(BaseModel):
    type: str = "client_side_tool_call"
    tool_name: str
    arguments: str
    store: dict[str, Any]
    current_history: list[OpenAIMessage]
    tool_call_id: str
