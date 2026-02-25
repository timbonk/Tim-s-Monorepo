from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, field_validator, validator
from shared.enums.tools import HTTPMethod
from shared.schemas.model_config import ModelConfig
from shared.schemas.tools import AuthHeader, ExecutableCode

# Separator used to flatten nested JSON schema properties into a single namespace
SCHEMA_FLATTEN_SEPARATOR = "__"

DEFAULT_JSON_SCHEMA = {
    "type": "object",
    "properties": {},
}

class LLMAction(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    org_id: str
    user_id: str
    team_id: Optional[str] = None
    method: HTTPMethod
    url: Optional[str] = None
    headers: List[AuthHeader] = []
    input_schema: Optional[dict] = DEFAULT_JSON_SCHEMA
    status: str = 'DRAFT'
    code_to_extract: Optional[str] = None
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
    def keys_to_fetch_from_store(self) -> List[str]:
        return [key for key, value in self.input_schema["properties"].items() if value.get("fetch_from_store")]

    # Convert all header keys to lowercase on initialization for consistency
    @validator('headers')
    def lowercase_header_keys(cls, headers: List[AuthHeader]) -> List[AuthHeader]:
        return [AuthHeader(key=header.key.lower(), value=header.value) for header in headers]

    # Assign empty JSON schema if input schema is not provided
    @validator('input_schema')
    def ensure_input_schema(cls, v: Optional[dict]) -> dict:
        return v if v is not None else DEFAULT_JSON_SCHEMA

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
    store_updates: Dict[str, Any]

class TransferReason(BaseModel):
    name: str 
    description: str = ""
    phone_number: str = "" # Chat agents do not need a phone number

class HumanTransferConfig(BaseModel):
    """Config for transfer to humans"""
    enabled: bool = False
    instructions: str = ""
    transfer_reasons: List[TransferReason] = []

class CloseReason(BaseModel):
    """Reason for closing the conversation"""
    name: str
    description: str = ""

class CloseConfig(BaseModel):
    """Config for closing conversations"""
    enabled: bool = False
    instructions: str = ""
    close_reasons: List[CloseReason] = []


class BaseAgentConfig(BaseModel):
    """Base agent config to run the tests"""

    system_prompt: str
    llm_model: ModelConfig
    actions: List[LLMAction]

    #transfers, default tool calls 
    human_transfer_config: HumanTransferConfig
    allow_keypad_input_tool: bool = False
    allow_send_sms_tool: bool = False
    
    close_ticket_config: CloseConfig

    # add support for executable code blocks
    executable_code_blocks: List[ExecutableCode] = []

    # Normalize priority models to non-priority versions for tests
    # Tests don't need the extra latency that priority processing provides
    # This can be easily removed/reversed in the future if we want to test with priority models
    @field_validator('llm_model', mode='before')
    def normalize_priority_models(cls, v):
        """Strip -priority suffix from model names for test runs before ModelConfig validation.
        
        With mode='before', v is the raw input (dict from JSON/API) before Pydantic 
        validates it against the ModelConfig type.
        
        Expects ModelConfig format: {"model": "gpt-5.2-priority", "reasoning_effort": "medium"}
        """
        if isinstance(v, dict):
            # Normalize the model field by removing -priority suffix
            model_str = v.get("model", "")
            if isinstance(model_str, str) and model_str.endswith("-priority"):
                v["model"] = model_str.removesuffix("-priority")
        return v

    # Allow extra/unknown fields so that agent configs coming from the Agents
    # backend are preserved so that we can convert back to a ChatAgentConfig
    class Config:
        extra = "allow"
