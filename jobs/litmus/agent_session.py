"""Async client for interacting with the Agents-service Litmus session HTTP API.

Located in :pymod:`jobs.litmus` under the name ``agent_session``.

Endpoints
~~~~~~~~~
- ``POST /litmus/start-session`` – start a new agent session
- ``POST /litmus/run-step`` – run one conversation turn
- ``POST /litmus/end-session`` – terminate the session and fetch results

Example
-------
```python
from jobs.litmus.agent_session import agent_session_client
from jobs.models import OpenAIMessage

session_id = await agent_session_client.start_session(
    StartSessionRequest(
        agent_config=cfg.model_dump(mode="json"),
        tool_response_map={},
    )
)

result = await agent_session_client.run_step(
    session_id=session_id,
    user_messages=[OpenAIMessage(role="user", content="Hello")],
)
assistant_msgs = result.assistant_messages
store = result.variable_store_updates
terminated = result.conversation_terminated

end_result = await agent_session_client.end_session(session_id)
transcript = end_result.transcript
final_store = end_result.variable_store
```
"""

from __future__ import annotations

import asyncio
import random
from typing import Dict, List

import aiohttp
from shared.schemas import OpenAIMessage
from shared.utils.http_client import HTTPClientManager
from shared.utils.vault import get_secret

from litmus.llm_as_judge.models import (
    EndSessionResult,
    RunStepResult,
    StartSessionRequest,
    StartSessionResult,
)

__all__ = [
    "AgentSessionClient",
    "agent_session_client",
]

AGENTS_BACKEND_URL = get_secret("AGENTS_INTERNAL_URL")
AUTH_TOKEN = get_secret("LITMUS_SHARED_TOKEN")


class AgentSessionClient:
    """Async HTTP client for Agents-service Litmus session endpoints."""

    _START_ENDPOINT = "/litmus/start-session"
    _RUN_STEP_ENDPOINT = "/litmus/run-step"
    _END_SESSION_ENDPOINT = "/litmus/end-session"

    def __init__(self):
        """Create client; if *auth_token* not provided attempt to load from secrets."""
        # Base URL for agents backend fetched from secrets manager
        self.base_url: str = AGENTS_BACKEND_URL

        # Prepare default headers
        self.headers: Dict[str, str] = {
            "Content-Type": "application/json",
            "X-Litmus-Auth": AUTH_TOKEN,
        }

        # Retry policy (excludes 400/500 by request)
        self._max_retries: int = 3
        self._backoff_base: float = 0.5  # seconds
        # Treat these as transient – retry with backoff
        self._retry_statuses = {408, 502, 503, 504}

    async def _post_json_with_retries(
        self,
        url: str,
        body: Dict,
        *,
        expect_status: int = 200,
    ) -> Dict:
        """POST JSON with retries on transient failures.

        Retries on network errors and HTTP statuses in `_retry_statuses`.
        Intentionally does not retry 400 or 500 as requested.
        """
        session = await HTTPClientManager.get_session()
        attempt = 0
        while True:
            try:
                async with session.post(url, headers=self.headers, json=body) as resp:
                    if resp.status == expect_status:
                        return await resp.json()

                    # Retry for configured transient statuses only
                    if resp.status in self._retry_statuses and attempt < self._max_retries:
                        attempt += 1
                        backoff = self._backoff_base * (2 ** (attempt - 1))
                        # add small jitter
                        backoff += random.uniform(0, self._backoff_base)
                        await asyncio.sleep(backoff)
                        continue

                    # Do not retry 400/500 per requirement, or anything else not marked transient
                    raise Exception(
                        f"POST {url} failed. Status: {resp.status}. Resp: {await resp.text()}"
                    )
            except (aiohttp.ClientError, asyncio.TimeoutError) as e:
                # Network-level error – retry if we have attempts left
                if attempt < self._max_retries:
                    attempt += 1
                    backoff = self._backoff_base * (2 ** (attempt - 1))
                    backoff += random.uniform(0, self._backoff_base)
                    await asyncio.sleep(backoff)
                    continue
                raise Exception(f"POST {url} network error after retries: {e}")

    # ------------------------------------------------------------------
    # Session lifecycle helpers
    # ------------------------------------------------------------------

    async def start_session(
        self,
        request: StartSessionRequest,
    ) -> StartSessionResult:
        """Start a new Litmus session and return session metadata."""
        body = request.model_dump(mode="json")
        # Convert OpenAIMessage objects to dicts for JSON serialization
        body["transcript"] = [m.model_dump(mode="json") for m in request.transcript]

        url = f"{self.base_url}{self._START_ENDPOINT}"
        res_json = await self._post_json_with_retries(url, body, expect_status=200)
        return StartSessionResult(session_id=res_json["session_id"])

    async def run_step(
        self,
        *,
        session_id: str,
        user_messages: List[OpenAIMessage],
    ) -> RunStepResult:
        """Run a single conversation turn and return assistant messages, variable store updates, and termination flag."""
        body = {
            "session_id": session_id,
            "user_messages": [m.model_dump(mode="json") for m in user_messages],
        }

        url = f"{self.base_url}{self._RUN_STEP_ENDPOINT}"
        res_json = await self._post_json_with_retries(url, body, expect_status=200)
        assistant_msgs = [
            OpenAIMessage(**m) for m in res_json["assistant_messages"]
        ]
        variable_store_updates = res_json.get("variable_store_updates", {})
        terminated = res_json.get("conversation_terminated", False)
        return RunStepResult(
            assistant_messages=assistant_msgs,
            variable_store_updates=variable_store_updates,
            conversation_terminated=terminated,
        )

    async def end_session(
        self,
        *,
        session_id: str,
    ) -> EndSessionResult:
        """Terminate a Litmus session and return the final transcript and variable store."""
        body = {"session_id": session_id}

        url = f"{self.base_url}{self._END_SESSION_ENDPOINT}"
        res_json = await self._post_json_with_retries(url, body, expect_status=200)
        transcript = [OpenAIMessage(**m) for m in res_json["transcript"]]
        variable_store = res_json.get("variable_store", {})
        return EndSessionResult(
            transcript=transcript,
            variable_store=variable_store,
        )


# ----------------------------------------------------------
# Module-level singleton (mirrors pattern used in other clients)
# ----------------------------------------------------------
agent_session_client = AgentSessionClient()
