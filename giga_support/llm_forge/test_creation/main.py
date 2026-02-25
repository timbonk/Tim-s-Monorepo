import litellm
from typing import List, Optional
import json
from uuid import uuid4

# Import the TestCase dataclass used across the giga_support codebase
from agents.types import TestCase
from llm_forge.test_creation.models import TestCases, TestCase as TestCaseTemplate
from llm_forge.test_creation.prompts.test_case_creation import SYSTEM_PROMPT


def generate_test_cases(
    policy_text: str,
    variable_store_schema: Optional[dict] = None,
) -> List[TestCase]:
    # generate test cases based on the policy text

    messages = [
        {
            "role": "system",
            "content": SYSTEM_PROMPT,
        },
        {
            "role": "user",
            "content": f"Here is the policy text: {policy_text}",
        },
    ]

    if variable_store_schema:
        messages.append({
            "role": "user",
            "content": "Here is the agent's variable store schema (JSON):\n" + json.dumps(variable_store_schema, indent=2),
        })

    response = litellm.completion(
        model="o3",
        messages=messages,
        reasoning_effort="high",
        response_format=TestCases,
    )

    parsed_response = TestCases.model_validate_json(response.choices[0].message.content)

    # Convert the template test cases into the TestCase objects expected by the agents package
    test_cases: list[TestCase] = []

    for tc in parsed_response.test_cases:
        # Extract assignment_defaults from LLM output (contains variable_store_overrides)
        assignment_defaults = None
        if tc.assignment_defaults:
            assignment_defaults = tc.assignment_defaults.model_dump(exclude_none=True)
            # If empty after excluding None values, set to None
            if not assignment_defaults:
                assignment_defaults = None

        test_cases.append(
            TestCase(
                id=f"test_case_{str(uuid4())}",  # generate a unique id for each test case
                name=tc.name,
                description=tc.description,
                sample_conversation=[],
                metadata=None,
                when_to_fail=tc.when_to_fail,
                user_scenario_guide=tc.user_scenario_guide,
                max_steps=getattr(tc, "max_steps", 20),
                simulations_per_run=getattr(tc, "simulations_per_run", 5),
                policy_snapshot=tc.policy_snapshot,
                assignment_defaults=assignment_defaults,
            )
        )

    return test_cases
    