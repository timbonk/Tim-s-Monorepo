"""Pydantic schemas for test cases.

These schemas are used across multiple services:
- giga_support: Django model representation, API contracts
- jobs: Test execution, LLM-as-judge evaluation
- git_sync: Export/import of test cases to/from git repositories

Note: Test case assignments are managed in the Giga Support UI only,
not synced via git.
"""

from typing import Any

from pydantic import BaseModel, Field

__all__ = [
    "TestCase",
    "TestCaseAssignment",
]


class TestCaseAssignment(BaseModel):
    """Per-agent overrides for a test case or session.

    These fields configure how a test case runs against a specific agent,
    including variable store seeding, initialization code, and tool permissions.

    Note: Assignments are managed in Giga Support UI only, not synced via git.
    """

    variable_store_overrides: dict[str, Any] = Field(default_factory=dict)
    initialization_values: dict[str, Any] = Field(default_factory=dict)
    real_tool_allow_list: list[str] = Field(default_factory=list)
    run_initialization_code: bool = False


class TestCase(BaseModel):
    """Test case schema with fields common to all test case representations.

    Uses generic types (dict instead of OpenAIMessage) for cross-service compatibility.
    Services can extend this with stricter types (e.g., list[OpenAIMessage]).

    Excluded fields (managed by system): team, created_at, updated_at
    """

    id: str | None = None
    name: str
    git_name: str = ""
    description: str = ""
    user_scenario_guide: str = ""
    when_to_fail: list[str] = Field(default_factory=list)
    max_steps: int = 20
    simulations_per_run: int = Field(default=3, ge=1, le=20)
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    sample_conversation: list[dict[str, Any]] = Field(default_factory=list)
