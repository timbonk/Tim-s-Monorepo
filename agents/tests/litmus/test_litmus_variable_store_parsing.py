"""
Tests for variable_store parsing in _wrap_safe_run_tool.

These tests exercise the REAL _wrap_safe_run_tool and safe_run_tool functions
from litmus_endpoints.py. Only the ChatAgent object is mocked (as a minimal
container); the actual variable_store parsing logic runs unmocked.

If the fix is reverted (e.g., back to json.loads(dict_value)),
the dict test will fail because TypeError → empty store_updates.
"""

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

# Import the REAL production functions under test
from api.litmus_endpoints import _tool_call_key_static, _wrap_safe_run_tool


def _build_mock_agent():
    """Minimal mock agent — only a container. The real safe_run_tool replaces run_tool."""
    tool_manager = MagicMock()
    tool_manager.run_tool = AsyncMock()
    tool_manager._tools = []
    agent = MagicMock()
    agent.tool_manager = tool_manager
    return agent


@pytest.mark.asyncio
async def test_canned_response_dict_variable_store_returns_store_updates():
    """variable_store as dict (from OpenAIMessage.model_dump) → returned as store_updates.

    This is the primary regression test: the old code called json.loads() on
    a dict, which threw TypeError silently caught, resulting in empty store_updates.
    """
    agent = _build_mock_agent()
    tool_name = "lookup_plan"
    args = json.dumps({"user_id": "123"}, sort_keys=True)
    key = _tool_call_key_static(tool_name, args)

    tool_response_map = {
        key: {
            "role": "tool",
            "content": '{"plan": "flex"}',
            "variable_store": {"plan": "flex"},
        }
    }

    # _wrap_safe_run_tool patches agent.tool_manager.run_tool with the REAL safe_run_tool
    _wrap_safe_run_tool(agent, tool_response_map, allow_list=[])

    result = await agent.tool_manager.run_tool(tool_name, args, [], None)

    assert result.store_updates == {"plan": "flex"}
    assert result.success is True


@pytest.mark.asyncio
async def test_canned_response_none_variable_store_returns_empty():
    """variable_store=None → empty store_updates."""
    agent = _build_mock_agent()
    tool_name = "lookup_plan"
    args = json.dumps({"user_id": "789"}, sort_keys=True)
    key = _tool_call_key_static(tool_name, args)

    tool_response_map = {
        key: {
            "role": "tool",
            "content": '{"plan": "basic"}',
            "variable_store": None,
        }
    }

    _wrap_safe_run_tool(agent, tool_response_map, allow_list=[])

    result = await agent.tool_manager.run_tool(tool_name, args, [], None)

    assert result.store_updates == {}
    assert result.success is True


@pytest.mark.asyncio
async def test_canned_response_missing_variable_store_key_returns_empty():
    """No variable_store key at all → empty store_updates."""
    agent = _build_mock_agent()
    tool_name = "check_status"
    args = json.dumps({"order_id": "ORD-1"}, sort_keys=True)
    key = _tool_call_key_static(tool_name, args)

    tool_response_map = {
        key: {
            "role": "tool",
            "content": '{"status": "shipped"}',
        }
    }

    _wrap_safe_run_tool(agent, tool_response_map, allow_list=[])

    result = await agent.tool_manager.run_tool(tool_name, args, [], None)

    assert result.store_updates == {}
    assert result.success is True
