from enum import StrEnum
from typing import Any

from pydantic import BaseModel

from shared.schemas import OpenAIMessage
from shared.schemas.litmus import TestCase as BaseTestCase


class TestType(StrEnum):
    LLM_AS_JUDGE = "llm_as_judge"

class TestResultStatus(StrEnum):
    PASSED = "passed"
    FAILED = "failed"

    # if the generated conversation deviates from the sample conversation
    DEVIATED = "deviated"
    CANCELLED = "cancelled"

class TestSuiteRunStatus(StrEnum):
    NOT_STARTED = "not_started"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

# Pydantic representation of a TestCase stored in the DB
class TestCase(BaseTestCase):
    """Extends base TestCase schema with stricter typing and runtime-specific fields.

    Overrides:
    - id: Required (not optional)
    - description: Required (not optional)
    - sample_conversation: list[OpenAIMessage] instead of list[dict]

    Additional fields (not in Django model, used at runtime):
    - policy_snapshot: Snapshot of policy markdown for traceability
    - assignment_defaults: Default values for LLM-generated assignments
    """

    # Override to make required
    id: str
    description: str

    # Override with stricter type
    sample_conversation: list[OpenAIMessage]

    # Override with different default
    metadata: dict | None = None
    when_to_fail: list[str] = ["Never"]
    tags: list[str] = []

    # Runtime-specific fields (not in Django model)
    policy_snapshot: str | None = None
    assignment_defaults: dict[str, Any] | None = None

class SimulationResult(BaseModel):
    # the generated conversation
    generated_conversation: list[OpenAIMessage]

    # the status of the simulation
    status: TestResultStatus

    # the reasoning for the status
    status_reasoning: str

    # agents conversation/session identifier for this simulation
    session_id: str | None = None
