from typing import Any, Literal

from shared.enums import Models

from agents.base.base_config import BaseAgentConfig, MCPConfig
from agents.base.types import (
    AgentType,
    CloseConfig,
    HumanTransferConfig,
    InactivityConfig,
    RAGConfig,
)
from agents.chat.types import Guardrail
from agents.reasoning.reasoning_config import ReasoningAgentConfig
from constants import (
    COMPUTER_TOOL_NAME,
)
from tools.types import DEFAULT_JSON_SCHEMA, ClientSideTool


class ChatAgentConfig(BaseAgentConfig):
    """Chat agents have reasoning agents as actions"""
    rag_config: RAGConfig | None = None

    agent_type: Literal[AgentType.CHAT] = AgentType.CHAT
    reasoning_actions: list[ReasoningAgentConfig] = []
    mcp_config: MCPConfig | None = None

    # Typed runtime chat config (add future chat config here)
    realtime_variable_sync: bool = False

    """Guardrails"""
    guardrails: list[Guardrail] | None

    #delay configs
    min_delay_after_user: int
    min_delay_after_agent: int

    """Transfer config and close config"""
    human_transfer_config: HumanTransferConfig
    close_ticket_config: CloseConfig

    """Inactivity config"""
    inactivity_config: InactivityConfig


def create_chat_agent_config(agent_details: dict[str, Any]) -> ChatAgentConfig:
    """Build ChatAgentConfig from server payload by merging nested chat_config like voice.

    - Drops nested chat_config keys that would conflict (e.g., id, agent)
    - Adds computer tool to client_side_tools if computer_use is enabled
    """
    data = dict(agent_details) if agent_details else {}
    nested = data.pop("chat_config", {}) or {}
    # Avoid overriding top-level agent fields with nested ChatConfig metadata
    if isinstance(nested, dict):
        nested.pop("id", None)
        nested.pop("agent", None)

    # WebSocket chat calls this twice in one lifecycle:
    # 1) /initialize with raw backend payload (agent_template.id),
    # 2) connect() with Redis-stored model_dump payload (top-level agent_template_id).
    # Handle both shapes to keep agent_template_id stable across both stages.
    agent_template_id = data.get("agent_template_id")
    if agent_template_id is None:
        agent_template = data.get("agent_template")
        if isinstance(agent_template, dict):
            agent_template_id = agent_template.get("id")
    data.pop("agent_template", None)

    merged = {**data, **nested}
    merged["agent_template_id"] = agent_template_id

    config = ChatAgentConfig(**merged)

    # Add computer tool to client_side_tools if computer_use is enabled and model is Claude 4.5 Sonnet
    # Computer tool currently only works with Claude 4.5 Sonnet
    if config.computer_use and config.llm_model.model in [
        Models.CLAUDE_4_5_SONNET,
        Models.CLAUDE_4_5_OPUS,
        Models.CLAUDE_4_SONNET,
    ]:
        # Check if computer tool already exists
        computer_tool_exists = any(tool.name == COMPUTER_TOOL_NAME for tool in config.client_side_tools)
        if not computer_tool_exists:
            computer_tool = ClientSideTool(
                name=COMPUTER_TOOL_NAME,
                description="Claude's computer use tool for interacting with the screen, keyboard, and mouse",
                input_schema=DEFAULT_JSON_SCHEMA,
                is_active=True,
                timeout_ms=30000,  # 30 second timeout
            )
            config.client_side_tools.append(computer_tool)

    return config
