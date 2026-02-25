"""Session manager for Litmus-driven tests.

Placed inside `agents/utils` so we avoid a single-use sub-package.
"""

from __future__ import annotations

import json
from typing import Any

from shared.schemas import OpenAIMessage

from clients.redis_client import RedisClient
from logger import GlobalLogger

_LITMUS_SESSION_PREFIX = "litmus:session:"
_DEFAULT_TTL_SECONDS = 30 * 60  # 30 minutes


class LitmusSessionManager:
    """Persist session metadata in Redis and keep an optional in-memory agent."""

    def __init__(self) -> None:
        self.redis = RedisClient()

    # ------------------------------------------------------------------
    # Key helper
    # ------------------------------------------------------------------
    @staticmethod
    def _key(session_id: str) -> str:
        return f"{_LITMUS_SESSION_PREFIX}{session_id}"

    # ------------------------------------------------------------------
    # Session lifecycle
    # ------------------------------------------------------------------
    async def create(
        self,
        sid: str,
        agent_type: str,
        agent_config: dict[str, Any],
        transcript: list[OpenAIMessage],
        variable_store: dict[str, Any],
        tool_response_map: dict[str, dict[str, Any]],
        real_tool_allow_list: list[str],
        run_initialization_code: bool,
        initialization_values: dict[str, Any] | None = None,
        sectional_injected_ids: list[str] | None = None,
        sectional_prompt: str | None = None,
        ttl_seconds: int = _DEFAULT_TTL_SECONDS,
    ) -> str:
        key = self._key(sid)

        payload = {
            "agent_type": agent_type,
            "agent_config": json.dumps(agent_config),
            "transcript": json.dumps([m.model_dump(mode="json") for m in transcript]),
            "variable_store": json.dumps(variable_store),
            "tool_response_map": json.dumps(tool_response_map),
            "real_tool_allow_list": json.dumps(real_tool_allow_list),
            "run_initialization_code": json.dumps(run_initialization_code),
            "initialization_values": json.dumps(initialization_values or {}),
        }
        # Optional sectional snapshot for sectional-mode persistence
        if sectional_injected_ids is not None:
            payload["sectional_injected_ids"] = json.dumps(sectional_injected_ids)
        if sectional_prompt is not None:
            payload["sectional_prompt"] = sectional_prompt
        await self.redis.client.hset(key, mapping=payload)
        await self.redis.client.expire(key, ttl_seconds)
        GlobalLogger.info(f"Created Litmus session {sid}")
        return sid

    async def delete(self, sid: str) -> None:
        """Remove Redis entry for the session."""
        await self.redis.client.delete(self._key(sid))
        GlobalLogger.info(f"Deleted Litmus session {sid}")

    # ------------------------------------------------------------------
    # Accessors
    # ------------------------------------------------------------------
    async def get_meta(self, sid: str) -> dict[str, Any] | None:
        data = await self.redis.client.hgetall(self._key(sid))
        if not data:
            return None
        return {
            "agent_type": data.get("agent_type"),
            "agent_config": json.loads(data["agent_config"]),
            "transcript": [OpenAIMessage(**m) for m in json.loads(data["transcript"])],
            "variable_store": json.loads(data["variable_store"]),
            "tool_response_map": json.loads(data["tool_response_map"]),
            "real_tool_allow_list": json.loads(data["real_tool_allow_list"]),
            "run_initialization_code": json.loads(data["run_initialization_code"]),
            "initialization_values": json.loads(data.get("initialization_values", "{}")),
            # Sectional snapshot with safe defaults
            "sectional_injected_ids": (
                json.loads(data["sectional_injected_ids"])
                if "sectional_injected_ids" in data
                else []
            ),
            "sectional_prompt": data.get("sectional_prompt"),
        }

    async def update_transcript_and_store(
        self,
        sid: str,
        transcript: list[OpenAIMessage],
        variable_store: dict[str, Any],
        sectional_injected_ids: list[str] | None = None,
        sectional_prompt: str | None = None,
        tool_response_map: dict[str, dict[str, Any]] | None = None,
        ttl_seconds: int = _DEFAULT_TTL_SECONDS,
    ) -> None:
        mapping: dict[str, Any] = {
            "transcript": json.dumps([m.model_dump(mode="json") for m in transcript]),
            "variable_store": json.dumps(variable_store),
        }
        if sectional_injected_ids is not None:
            mapping["sectional_injected_ids"] = json.dumps(sectional_injected_ids)
        if sectional_prompt is not None:
            mapping["sectional_prompt"] = sectional_prompt
        if tool_response_map is not None:
            mapping["tool_response_map"] = json.dumps(tool_response_map)

        await self.redis.client.hset(self._key(sid), mapping=mapping)
        await self.redis.client.expire(self._key(sid), ttl_seconds)
