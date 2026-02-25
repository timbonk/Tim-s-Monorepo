
from pydantic import BaseModel
from shared.schemas import OpenAIMessage


class AvailableAgentsRequest(BaseModel):
    company_name: str

class AgentDetailsRequest(BaseModel):
    company_name: str
    agent_name: str

class ChatInitializeRequest(BaseModel):
    agent_id: str | None = None
    agent_template_id: str | None = None
    initialization_values: dict

    #if we are not getting a chat which is fresh, prepopulate the conversation history
    initial_conversation_history: list[OpenAIMessage] = []

    #headers for auth
    headers: dict | None = None

class MakeCallRequest(BaseModel):
    to_number: str
    from_number: str
    agent_id: str | None = None
    agent_template_id: str | None = None
    initialization_values: dict | None = None
    parent_call_id: str | None = None

class CallInitializeRequest(BaseModel):
    from_number: str | None = None
    # Optional agent targeting for rolling number flow
    agent_id: str | None = None
    agent_template_id: str | None = None
    initialization_values: dict | None = None

# -------- Reasoning API models --------

class ReasoningRunRequest(BaseModel):
    """Run a reasoning agent by template ID.

    - agent_template_id: Required identifier of the reasoning agent template
    - messages: Conversation context/messages to evaluate
    - initialization_values: Optional variables used in system prompt templating
    """
    agent_template_id: str
    messages: list[OpenAIMessage]
    initialization_values: dict = {}


class ReasoningRunResponse(BaseModel):
    result: dict
