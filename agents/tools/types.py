from datetime import datetime
from typing import Any

from pydantic import BaseModel, validator
from shared.enums.tools import ContentType, HTTPMethod  # noqa: F401 - ContentType re-exported
from shared.schemas.tools import AuthHeader

from constants import (
    COMPUTER_DISPLAY_HEIGHT_PX,
    COMPUTER_DISPLAY_WIDTH_PX,
    COMPUTER_TOOL_NAME,
    COMPUTER_TOOL_TYPE,
)

DEFAULT_JSON_SCHEMA = {
    "type": "object",
    "properties": {},
}


class LLMAction(BaseModel):
    id: str
    name: str
    description: str | None = None
    org_id: str
    user_id: str
    team_id: str | None = None
    method: HTTPMethod
    url: str | None = None
    headers: list[AuthHeader] = []
    input_schema: dict | None = DEFAULT_JSON_SCHEMA
    status: str = 'DRAFT'
    tested: bool = False
    created_at: datetime
    updated_at: datetime

    #system actions are actions which are not defined by the user, but instead are defined by GigaML
    system_action: bool = False

    #for whether the LLM has access to this tool or not
    is_available_to_llm: bool = True

    @property
    def content_type(self) -> str | None:
        """
        Returns the value of the content type header from the headers list
        """
        return next((header.value for header in self.headers if header.key == "content-type"), None)

    @property
    def keys_to_fetch_from_store(self) -> list[str]:
        return [key for key, value in self.input_schema["properties"].items() if value.get("fetch_from_store")]

    # Convert all header keys to lowercase on initialization for consistency
    @validator('headers')
    def lowercase_header_keys(cls, headers: list[AuthHeader]) -> list[AuthHeader]:
        return [AuthHeader(key=header.key.lower(), value=header.value) for header in headers]

    # Assign empty JSON schema if input schema is not provided or empty
    @validator('input_schema')
    def ensure_input_schema(cls, v: dict | None) -> dict:
        # Handle None, empty dict {}, or invalid schemas missing required keys
        if not v or not isinstance(v, dict) or "type" not in v:
            return DEFAULT_JSON_SCHEMA
        return v

    def get_tool_information(self) -> dict:
        """
        IMPORTANT: This function does not yet handle nested objects
        """
        tool_properties = {}
        required_keys = []

        if self.input_schema.get("properties"):
            for key, value in self.input_schema["properties"].items():
                if value.get("fetch_from_store"):
                    continue

                tool_properties[key] = value

            for key, value in self.input_schema["properties"].items():
                if key in value.get("required", []) and not value.get("fetch_from_store"):
                    required_keys.append(key)
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": tool_properties,
                    "required": required_keys
                }
            }
        }

class ToolCallResponse(BaseModel):
    assistant_message: str
    store_updates: dict[str, Any]
    success: bool
    logs: list[dict[str, Any]] = []

class ClientSideTool(BaseModel):
    """Client-side tool call which AI agent can dispatch and the client must return the result."""
    name: str
    input_schema: dict = DEFAULT_JSON_SCHEMA
    description: str
    is_active: bool
    timeout_ms: int | None = None

    def get_tool_information(self) -> dict:
        """Return OpenAI-compatible tool definition.

        For standard tools: returns OpenAI function tool schema.
        For computer tool (name="computer"): returns Claude's computer_20250124 format.
        """
        # Special handling for computer tool (Claude's computer_20250124)
        # LiteLLM expects computer tools wrapped in "function" key structure
        if self.name == COMPUTER_TOOL_NAME:
            # Standardize declared display for computer tool. Keep in sync with widget mapping.
            parameters = {
                "display_width_px": COMPUTER_DISPLAY_WIDTH_PX,
                "display_height_px": COMPUTER_DISPLAY_HEIGHT_PX,
            }

            # Format that LiteLLM expects: wrap in "function" key
            tool_info = {
                "type": COMPUTER_TOOL_TYPE,
                "function": {
                    "name": COMPUTER_TOOL_NAME,
                    "parameters": parameters
                }
            }
            return tool_info

        # Standard function tool format
        tool_properties = {}
        required_keys = []

        if self.input_schema.get("properties"):
            for key, value in self.input_schema["properties"].items():
                tool_properties[key] = value
                if key in self.input_schema.get("required", []):
                    required_keys.append(key)

        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": tool_properties,
                    "required": required_keys
                }
            }
        }
