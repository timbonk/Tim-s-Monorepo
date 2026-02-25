from enum import StrEnum

from pydantic import BaseModel, Field
from shared.schemas import OpenAIMessage, TestCaseAssignment

from litmus.base_agent_config import BaseAgentConfig


class TestType(StrEnum):
    LLM_AS_JUDGE = "llm_as_judge"

class FailureConditionResponse(BaseModel):
    reasoning: list[str] = Field(
        description="Detailed step-by-step reasoning of your analysis",
    )

    verdict: bool = Field(
        description="Whether the failure condition has been reached in this step",
    )

class TestResultStatus(StrEnum):
    PASSED = "passed"
    FAILED = "failed"

    # if the generated conversation deviates from the sample conversation
    DEVIATED = "deviated"

class SimulationResult(BaseModel):
    """Result of a single simulation run within a test case"""
    # the generated conversation
    generated_conversation: list[OpenAIMessage]
    
    # the status of the simulation
    status: TestResultStatus
    
    # the reasoning for the status
    status_reasoning: str

    # agents conversation/session identifier for this simulation
    session_id: str | None = None


class TestCase(BaseModel):
    # Unique ID for the test case
    id: str

    # Description of the test case
    description: str

    # Expected user messages and assistant responses
    sample_conversation: list[OpenAIMessage]

    # Keyword arguments to pass to the agent
    metadata: dict | None = None

    # when to fail, for evaluation
    when_to_fail: list[str] = ["Never"]

    # max steps for the conversation
    max_steps: int

    # user scenario guidelines extra
    user_scenario_guide: str

    # Controls how many simulations to run per test case
    simulations_per_run: int = Field(default=3, ge=1, le=20)

    # Per-agent assignment with overrides (variable store, init code, tool permissions)
    assignment: TestCaseAssignment = Field(default_factory=TestCaseAssignment)

    @staticmethod
    def conv_to_str(messages: list[OpenAIMessage]) -> str:
        return OpenAIMessage.get_conv_history_str(messages)

class TestResult(BaseModel):
    # ID of the test case used to generate this result
    id: str
    
    # Description of the test case
    description: str

    # Keyword arguments to pass to the agent
    metadata: dict | None = None

    # New field that contains multiple simulation results
    simulation_results: list[SimulationResult] = Field(default_factory=list)

#run a test case request 
class RunTestsRequest(BaseModel):
    agent_config: BaseAgentConfig
    test_cases: list[TestCase]
    agent_template_id: str
    agent_id: str
    test_suite_run_id: str
    run_initialization_code: bool = False
