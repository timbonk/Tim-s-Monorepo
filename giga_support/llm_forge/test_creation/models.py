from typing import List, Optional
from pydantic import BaseModel, Field


class AssignmentDefaults(BaseModel):
    """Default values for test case assignments (per-agent overrides)"""

    variable_store_overrides: Optional[dict] = Field(
        None,
        description="Overrides for the agent's variable store before the first step",
    )


class TestCase(BaseModel):
    """A single test case for an agent policy"""

    name: str = Field(..., description="Human-readable title of the test case")
    description: str = Field(..., description="Short explanation of what the test covers")
    when_to_fail: List[str] = Field(
        ...,
        description="Conditions that constitute failure - write in detail what is the failure condition for the test case is",
    )
    user_scenario_guide: str = Field(
        ...,
        description="Full end to end guideline for a user simulating the scenario",
    )
    policy_snapshot: Optional[str] = Field(
        None, description="Policy blocks relevant to this test case"
    )
    assignment_defaults: Optional[AssignmentDefaults] = Field(
        None, description="Default values to apply when assigning this test case to an agent"
    )


class TestCases(BaseModel):
    """A list of test cases for an agent policy"""
    test_cases: List[TestCase] = Field(
        ...,
        description="List of test cases for the agent policy",
    )