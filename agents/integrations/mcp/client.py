import json
from contextlib import AsyncExitStack
from shutil import which
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from agents.base.base_config import MCPConfig
from logger import GlobalLogger


def _to_openai_tool_schema(namespace_prefix: str, server_id: str, tool: Any) -> dict[str, Any]:
    name = f"{namespace_prefix}__{server_id}__{tool.name}"
    description = getattr(tool, "description", "") or ""
    input_schema = getattr(tool, "inputSchema", None)
    parameters = input_schema if isinstance(input_schema, dict) else {"type": "object", "properties": {}}
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": parameters,
        },
    }


class MCPClient:
    """Single, simple client that connects to configured MCP stdio servers, lists tools, and runs tool calls."""

    def __init__(self, cfg: MCPConfig):
        self.cfg = cfg
        self._sessions: dict[str, tuple[AsyncExitStack, ClientSession]] = {}
        self._tool_index: dict[str, tuple[str, str]] = {}

    async def init(self) -> None:
        for srv in self.cfg.servers or []:
            if srv.id in self._sessions:
                continue

            # Determine how to launch the MCP server over stdio.
            # - Python scripts: run with 'python <script> ...'
            # - Node scripts: run with 'node <script> ...'
            # - NPX-based servers: run with 'npx ...' (script_path == 'npx')
            cmd: str | None
            args: list[str]
            if srv.script_path.endswith(".py"):
                cmd = "python"
                args = [srv.script_path] + (srv.args or [])
            elif srv.script_path.endswith(".js"):
                cmd = "node"
                args = [srv.script_path] + (srv.args or [])
            elif srv.script_path == "npx":
                # Prefer npx if present; otherwise gracefully fall back to other DLX runners
                if which("npx"):
                    cmd = "npx"
                    args = srv.args or []
                else:
                    raise RuntimeError(
                        "No DLX runner found. Install Node.js/npm for 'npx', or provide 'pnpm', 'bun', or 'yarn'."
                    )
            else:
                raise ValueError("Unsupported MCP server script; must be .py, .js, or 'npx'")

            stack = AsyncExitStack()
            params = StdioServerParameters(command=cmd, args=args, env=srv.env or None)
            stdio_transport = await stack.enter_async_context(stdio_client(params))
            stdio, write = stdio_transport
            session: ClientSession = await stack.enter_async_context(ClientSession(stdio, write))
            await session.initialize()
            self._sessions[srv.id] = (stack, session)
            GlobalLogger.info(f"MCP connected: {srv.id}")

    async def list_openai_tools(self) -> list[dict[str, Any]]:
        tools_out: list[dict[str, Any]] = []
        self._tool_index.clear()
        for srv in self.cfg.servers or []:
            pair = self._sessions.get(srv.id)
            if not pair:
                continue
            _, session = pair
            try:
                resp = await session.list_tools()
                for tool in resp.tools:
                    original_name = tool.name
                    if srv.include_tools and original_name not in srv.include_tools:
                        continue
                    if srv.exclude_tools and original_name in srv.exclude_tools:
                        continue
                    spec = _to_openai_tool_schema(self.cfg.namespace_prefix, srv.id, tool)
                    tools_out.append(spec)
                    namespaced = spec["function"]["name"]
                    self._tool_index[namespaced] = (srv.id, original_name)
            except Exception as e:
                GlobalLogger.error(f"Failed listing tools from {srv.id}: {e}")
        return tools_out

    async def call_tool(self, namespaced_tool_name: str, arguments_json: str) -> str:
        server_id, original = self._tool_index.get(namespaced_tool_name, (None, None))
        if not server_id or not original:
            raise ValueError(f"Unknown MCP tool: {namespaced_tool_name}")
        pair = self._sessions.get(server_id)
        if not pair:
            raise RuntimeError(f"MCP session not available: {server_id}")
        _, session = pair
        args_obj = json.loads(arguments_json or "{}")
        result = await session.call_tool(original, args_obj)
        # aggregate text parts
        parts = getattr(result, "content", None) or getattr(result, "contents", None) or []
        texts = []
        for p in parts:
            t = getattr(p, "text", None)
            if t:
                texts.append(t)
        return "\n".join(texts)

    async def close(self) -> None:
        for server_id, (stack, _) in list(self._sessions.items()):
            try:
                await stack.aclose()
            except Exception as e:
                GlobalLogger.error(f"Failed closing MCP session {server_id}: {e}")
            finally:
                self._sessions.pop(server_id, None)
