"""
Shared fixtures for LLM parity tests.

These fixtures are automatically discovered by pytest and available to all test files
in the tests/parity/ directory.
"""

from datetime import datetime
from unittest.mock import MagicMock

import pytest


@pytest.fixture
def sample_system_prompt():
    """Base system prompt used by both pipelines."""
    return """You are a helpful customer service agent for Acme Corp.

Your role is to assist customers with their inquiries about orders, returns, and products.

Guidelines:
- Be polite and professional
- Ask clarifying questions when needed
- Use available tools to look up information"""


@pytest.fixture
def sample_spc_config():
    """Sectional Prompt Config for testing SPC injection parity."""
    from agents.scenario_classifier.types import ScenarioSection, SystemPromptConfig

    return SystemPromptConfig(
        enabled=True,
        base_prompt="You are a helpful assistant.",
        always_on_tools=["lookup_order"],
        scenarios=[
            ScenarioSection(
                id="refund_scenario",
                name="Refund Request",
                scenario_prompt="When handling refunds, always verify the order first.",
                allowed_tools=["process_refund"],
                summary="Handle refund requests"
            ),
            ScenarioSection(
                id="shipping_scenario",
                name="Shipping Inquiry",
                scenario_prompt="For shipping questions, check tracking status.",
                allowed_tools=["check_shipping"],
                summary="Handle shipping questions"
            ),
        ],
    )


@pytest.fixture
def sample_llm_action():
    """Sample LLMAction that should be available in both pipelines."""
    from tools.types import LLMAction

    return LLMAction(
        id="lookup_order",
        name="lookup_order",
        description="Look up an order by order ID",
        code="return {'order_id': inputs['order_id'], 'status': 'shipped'}",
        input_schema={
            "type": "object",
            "properties": {
                "order_id": {
                    "type": "string",
                    "description": "The order ID to look up"
                }
            },
            "required": ["order_id"]
        },
        is_available_to_llm=True,
        org_id="test_org",
        user_id="test_user",
        method="GET",
        created_at=datetime.now(),
        updated_at=datetime.now(),
    )


@pytest.fixture
def sample_chat_history():
    """Sample conversation history as OpenAIMessage list."""
    from shared.schemas import OpenAIMessage

    return [
        OpenAIMessage(role="system", content="You are a helpful assistant."),
        OpenAIMessage(role="user", content="Hi, I need help with my order"),
        OpenAIMessage(role="assistant", content="Of course! What's your order number?"),
        OpenAIMessage(role="user", content="It's #12345"),
    ]


@pytest.fixture
def mock_llm_response():
    """Standard mock LLM response."""
    response = MagicMock()
    response.choices = [MagicMock()]
    response.choices[0].message = MagicMock()
    response.choices[0].message.content = "I'd be happy to help you with that!"
    response.choices[0].message.tool_calls = None
    return response


@pytest.fixture
def mock_chat_agent(sample_spc_config, sample_system_prompt):
    """
    Create a mock ChatAgent with SPC state initialized.

    Used for testing _compose_dynamic_prompt() without full ChatAgent setup.
    """
    from unittest.mock import patch

    from agents.chat.chat_agent import ChatAgent

    with patch.object(ChatAgent, '__init__', lambda self: None):
        agent = ChatAgent()
        agent._spc = sample_spc_config
        agent._scenario_by_id = {scn.id: scn for scn in sample_spc_config.scenarios}
        agent._injected_scenarios_order = []
        agent._injected_scenarios_set = set()
        agent._dynamic_system_prompt_cached = None
        agent.system_prompt = sample_system_prompt

    return agent


@pytest.fixture
def mock_voice_agent(sample_spc_config):
    """
    Create a mock CustomAgent (Voice) with SPC state initialized.

    Used for testing _compose_dynamic_prompt() without full voice pipeline setup.
    """
    from livekit.agents import llm

    from voice.pipeline.custom_agent.custom_agent import CustomAgent

    chat_ctx = llm.ChatContext()
    chat_ctx.items.append(llm.ChatMessage(role="system", content=["placeholder"]))

    agent = CustomAgent(
        instructions=sample_spc_config.base_prompt,
        chat_ctx=chat_ctx,
        tools=[],
        tool_ctx=MagicMock(),
        rag_pipeline=None,
        get_context_variables=dict,
        emit_data_to_client=lambda data, topic: None,
        system_prompt_config=sample_spc_config,
    )

    return agent

