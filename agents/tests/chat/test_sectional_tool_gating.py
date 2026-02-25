from __future__ import annotations

import importlib
import sys
import types
from datetime import datetime
from types import SimpleNamespace

from tools.types import LLMAction


class DummyExecutableCode:
    def __init__(self, name: str, is_active: bool = True) -> None:
        self.name = name
        self.is_active = is_active

    def get_tool_information(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": "dummy executable code block",
                "parameters": {"type": "object", "properties": {}, "required": []},
            },
        }


def _make_action(name: str) -> LLMAction:
    now = datetime.now()
    return LLMAction(
        id=f"action_{name}",
        name=name,
        description=f"Action {name}",
        org_id="org_test",
        user_id="user_test",
        method="GET",
        url="https://example.com",
        input_schema={"type": "object", "properties": {}, "required": []},
        created_at=now,
        updated_at=now,
        is_available_to_llm=True,
    )


def _import_tool_manager():
    """
    Import ToolManager while stubbing code_executor to avoid Modal/AWS side effects.

    This test exercises tool gating only (ToolManager.tools + sectional exposure), so
    CodeExecutor functionality is irrelevant and intentionally stubbed.
    """
    fake_code_executor = types.ModuleType("code_executor")
    fake_code_executor.__path__ = []  # mark as package for submodule imports
    fake_code_executor.CodeExecutor = type("CodeExecutor", (), {})

    fake_modal_sandbox_executor = types.ModuleType("code_executor.modal_sandbox_executor")
    fake_modal_sandbox_executor.ModalSandboxExecutor = type(
        "ModalSandboxExecutor", (), {}
    )
    fake_reasoning_agent = types.ModuleType("agents.reasoning.reasoning_agent")
    fake_reasoning_agent.ReasoningAgent = type("ReasoningAgent", (), {})
    fake_mcp_client = types.ModuleType("integrations.mcp.client")
    fake_mcp_client.MCPClient = type("MCPClient", (), {"__init__": lambda self, *a, **k: None})

    sys.modules.setdefault("code_executor", fake_code_executor)
    sys.modules.setdefault("code_executor.modal_sandbox_executor", fake_modal_sandbox_executor)
    sys.modules.setdefault("agents.reasoning.reasoning_agent", fake_reasoning_agent)
    sys.modules.setdefault("integrations.mcp.client", fake_mcp_client)

    return importlib.import_module("tools.tool_manager").ToolManager


def _build_tool_manager(
    *,
    close_enabled: bool,
    transfer_enabled: bool = False,
    action_names: tuple[str, ...] = ("lookup_order",),
    code_block_names: tuple[str, ...] = ("navigate",),
):
    ToolManager = _import_tool_manager()
    config = SimpleNamespace(
        actions=[_make_action(name) for name in action_names],
        reasoning_actions=[],
        executable_code_blocks=[DummyExecutableCode(name) for name in code_block_names],
        client_side_tools=[],
        human_transfer_config=SimpleNamespace(
            enabled=transfer_enabled,
            transfer_reasons=[SimpleNamespace(name="needs_human", description="needs human support")],
        ),
        close_ticket_config=SimpleNamespace(
            enabled=close_enabled,
            close_reasons=[SimpleNamespace(name="resolved", description="issue resolved")],
        ),
        mcp_config=SimpleNamespace(enabled=False, servers=[], namespace_prefix="mcp"),
    )

    async def _transfer_callable(reason: str):  # pragma: no cover - not used in these tests
        raise RuntimeError(reason)

    async def _end_ticket_callable(reason: str):  # pragma: no cover - not used in these tests
        raise RuntimeError(reason)

    return ToolManager(
        config=config,
        transfer_callable=_transfer_callable,
        end_ticket_callable=_end_ticket_callable,
        sectional_mode=True,
    )


def _tool_names(tool_manager) -> set[str]:
    return {
        t["function"]["name"]
        for t in (tool_manager.tools or [])
        if isinstance(t, dict) and t.get("function", {}).get("name")
    }


def test_sectional_mode_without_exposed_tools_keeps_all_baseline_tools():
    """Safety baseline: empty exposed set should keep all tools."""
    manager = _build_tool_manager(close_enabled=False)
    manager.configure_sectional_mode(True)

    assert _tool_names(manager) == {"lookup_order", "navigate"}


def test_sectional_mode_with_close_ticket_enabled_keeps_baseline_tools():
    """Expected voice-parity behavior: close-ticket seeding should not hide baseline tools."""
    manager = _build_tool_manager(close_enabled=True)
    manager.configure_sectional_mode(True)

    # Mirror chat setup: no scenarios + empty always_on_tools + close tool explicitly exposed.
    manager.add_tools(["end_conversation"])

    # Expected parity target (matches voice deny-list semantics):
    # baseline tools remain available when no inactive scenario rules remove them.
    assert _tool_names(manager) == {"lookup_order", "navigate", "end_conversation"}


def test_sectional_mode_with_transfer_enabled_keeps_baseline_tools():
    """Transfer seeding should not reduce tool availability to transfer-only."""
    manager = _build_tool_manager(close_enabled=False, transfer_enabled=True)
    manager.configure_sectional_mode(True)

    # Mirror chat setup when transfer is enabled and no scenarios/always_on tools exist.
    manager.add_tools(["transfer_conversation"])

    assert _tool_names(manager) == {
        "lookup_order",
        "navigate",
        "transfer_conversation",
    }


def test_sectional_mode_with_transfer_and_close_enabled_keeps_baseline_tools():
    """Seeding terminal tools together should still preserve baseline tools."""
    manager = _build_tool_manager(close_enabled=True, transfer_enabled=True)
    manager.configure_sectional_mode(True)
    manager.add_tools(["transfer_conversation", "end_conversation"])

    assert _tool_names(manager) == {
        "lookup_order",
        "navigate",
        "transfer_conversation",
        "end_conversation",
    }


def test_sectional_mode_active_inactive_overlap_keeps_baseline_tools():
    """
    Voice-parity target:
    keep baseline + active + always_on tools, remove only inactive-exclusive names.
    """
    manager = _build_tool_manager(
        close_enabled=True,
        transfer_enabled=False,
        action_names=(
            "lookup_order",
            "process_refund",   # active scenario
            "check_shipping",   # always-on tool
            "cancel_order",     # inactive-only scenario tool
        ),
        code_block_names=("navigate",),
    )
    manager.configure_sectional_mode(True, scenarios=[
        SimpleNamespace(allowed_tools=["process_refund", "check_shipping", "cancel_order"]),
    ])

    # Simulate chat seeding for this turn:
    # - essentials
    # - active scenario allowed_tools
    # - always_on_tools
    manager.add_tools(["end_conversation", "process_refund", "check_shipping"])

    assert _tool_names(manager) == {
        "lookup_order",
        "navigate",
        "process_refund",
        "check_shipping",
        "end_conversation",
    }


def test_sectional_mode_hides_inactive_scenario_only_tools():
    """Scenario-only tools should be hidden until exposed by always_on/active scenarios."""
    manager = _build_tool_manager(
        close_enabled=False,
        transfer_enabled=False,
        action_names=("lookup_order", "process_refund", "cancel_order"),
        code_block_names=("navigate",),
    )
    manager.configure_sectional_mode(True, scenarios=[
        SimpleNamespace(allowed_tools=["process_refund", "cancel_order"]),
    ])

    # No active scenarios yet; only baseline tools should remain.
    assert _tool_names(manager) == {"lookup_order", "navigate"}
