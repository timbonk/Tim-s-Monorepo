"""Validation utilities for Litmus requests."""

from typing import Any

from fastapi import HTTPException

from logger import GlobalLogger


def validate_tools_exist_on_agent(
    requested_tools: list[str],
    agent_config: dict[str, Any]
) -> None:
    """
    Verify that all tools in real_tool_allow_list actually exist on the agent.
    Checks both regular APIs and executable code blocks.

    Args:
        requested_tools: Tools in real_tool_allow_list from request
        agent_config: Agent configuration

    Raises:
        HTTPException: If requested tools don't exist on agent
    """
    # Collect all available tool names from agent config
    available_tools = set()

    # 1. Executable code blocks (exposed as tools ONLY if is_active=True)
    if "executable_code_blocks" in agent_config:
        for code_block in agent_config["executable_code_blocks"]:
            if isinstance(code_block, dict):
                # Only include active code blocks (matches ToolManager behavior)
                if code_block.get("is_active", False):
                    code_name = code_block.get("name")
                    if code_name:
                        available_tools.add(code_name)

    # 2. Actions/LLM Actions (become tools if is_available_to_llm=True)
    if "actions" in agent_config:
        for action in agent_config["actions"]:
            if isinstance(action, dict):
                if action.get("is_available_to_llm", False):
                    action_name = action.get("name")
                    if action_name:
                        available_tools.add(action_name)

    # Check if all requested tools are available
    requested_set = set(requested_tools)
    invalid_tools = requested_set - available_tools

    if invalid_tools:
        GlobalLogger.warning(
            "Requested tools not found on agent",
            extra={
                "invalid_tools": list(invalid_tools),
                "requested_tools": requested_tools,
                "available_tools": list(available_tools)
            }
        )
        raise HTTPException(
            400,
            f"The following tools are not configured on the agent: {list(invalid_tools)}"
        )

