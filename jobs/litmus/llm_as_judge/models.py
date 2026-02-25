from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field
from shared.schemas import OpenAIMessage, TestCaseAssignment


class SimulatedUserResponse(BaseModel):
    """
    A response from the simulated user.
    """

    conversation_deviated: bool = False
    reason: Optional[str] = None
    messages: list[OpenAIMessage]


class RunStepResult(BaseModel):
    """Result from agent_session_client.run_step()"""

    assistant_messages: List[OpenAIMessage]
    variable_store_updates: Dict[str, Any]
    conversation_terminated: bool


class StartSessionResult(BaseModel):
    """Result from agent_session_client.start_session()"""

    session_id: str


class EndSessionResult(BaseModel):
    """Result from agent_session_client.end_session()"""

    transcript: List[OpenAIMessage]
    variable_store: Dict[str, Any]


class StartSessionRequest(BaseModel):
    """Request parameters for agent_session_client.start_session()"""

    agent_config: Dict[str, Any]
    tool_response_map: Dict[str, Dict[str, Any]]
    transcript: List[OpenAIMessage] = []
    # Per-agent assignment with overrides (variable store, init code, tool permissions)
    assignment: TestCaseAssignment = Field(default_factory=TestCaseAssignment)


class ScenarioOption(BaseModel):
    """A single user scenario option with its simulation count."""
    scenario_text: str
    simulation_count: int


class ScenarioDistribution(BaseModel):
    """Result from preprocessing user scenarios to distribute across simulations."""
    has_multiple_options: bool
    options: List[ScenarioOption]
