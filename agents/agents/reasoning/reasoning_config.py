from typing import Literal

from agents.base.base_config import AgentType, BaseAgentConfig


class ReasoningAgentConfig(BaseAgentConfig):
    """Reasoning agents only for specific type of reasoning"""

    agent_type: Literal[AgentType.REASONING] = AgentType.REASONING

    """Output schema and LLM Reasoning schema for Reasoning agents - for Reasoning agents"""
    output_schema: dict
    llm_reasoning_schema: dict
