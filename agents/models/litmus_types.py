from typing import Any

from pydantic import BaseModel, Field, model_validator
from shared.schemas import OpenAIMessage, TestCaseAssignment


class StartSessionRequest(BaseModel):
    # Option 1: Provide agent/template ID (for external callers)
    agent_id: str | None = None
    agent_template_id: str | None = None

    # Option 2: Provide full config (for internal jobs service)
    agent_config: dict[str, Any] | None = None

    # Common fields
    tool_response_map: dict[str, dict[str, Any]] = {}
    transcript: list[OpenAIMessage] = []
    # Per-agent assignment with overrides (variable store, init code, tool permissions)
    assignment: TestCaseAssignment = Field(default_factory=TestCaseAssignment)

    @model_validator(mode='after')
    def check_mutually_exclusive(self):
        """Ensure either agent_id/agent_template_id OR agent_config is provided."""
        has_id = self.agent_id or self.agent_template_id
        has_config = self.agent_config

        if not has_id and not has_config:
            raise ValueError("Must provide either agent_id/agent_template_id or agent_config")

        if has_id and has_config:
            raise ValueError("Cannot provide both agent_id and agent_config")

        return self


class StartSessionResponse(BaseModel):
    session_id: str


class RunStepRequest(BaseModel):
    session_id: str
    user_messages: list[OpenAIMessage]
    tool_response_map_updates: dict[str, dict[str, Any]] = {}


class RunStepResponse(BaseModel):
    assistant_messages: list[OpenAIMessage]
    variable_store_updates: dict[str, Any]
    conversation_terminated: bool


class EndSessionRequest(BaseModel):
    session_id: str


class EndSessionResponse(BaseModel):
    transcript: list[OpenAIMessage]
    variable_store: dict[str, Any]
