import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any, Optional

import aiohttp

from shared.utils.http_client import HTTPClientManager
from shared.utils.agent_version import to_pg_agent_version
from shared.utils.vault import get_secret

logger = logging.getLogger(__name__)

_TIMEOUT = aiohttp.ClientTimeout(total=5)
_ANALYTICS_SERVICE_URL = get_secret("ANALYTICS_SERVICE_URL")
_ANALYTICS_SERVICE_TOKEN = get_secret("ANALYTICS_SERVICE_TOKEN")

# ---------------------------------------------------------------------------
# Enum maps — identical values to the backfill PR #801
# ---------------------------------------------------------------------------

MEDIUM_MAP = {"voice": 1, "chat": 2, "email": 3}

CHANNEL_MAP = {
    "phone": 1, "web_voice": 2, "sip": 3,
    "web_widget": 11, "websocket": 11, "sms": 12, "whatsapp": 13,
    "slack": 14, "teams": 15, "telegram": 17, "api": 18,
    "email": 21,
}

STATUS_MAP = {
    "started": 1, "processing": 1,
    "awaiting_customer": 2, "user_ended": 3,
    "agent_ended": 4, "transferred": 5, "failed": 6, "unreachable": 7,
    "voicemail": 8, "expired": 10,
}

ROLE_MAP = {"user": 1, "assistant": 2, "system": 3, "tool": 4, "human_agent": 5, "human": 5}

ENVIRONMENT_MAP = {"production": 0, "prod": 0, "development": 1, "dev": 1, "staging": 2, "test": 3}

SENTIMENT_MAP = {"very_happy": 1, "happy": 2, "neutral": 3, "unhappy": 4}

RESOLUTION_STATUS_MAP = {"resolved": 1, "abandoned": 2, "not_applicable": 3, "transferred": 4}

TOOL_TYPE_MAP = {"llm_action": 1, "code_block": 2, "system": 3, "unknown": 0}

TOOL_STATUS_MAP = {"success": 1, "failure": 2, "timeout": 3, "unknown": 0}

HALLUCINATION_SEVERITY_MAP = {"none": 0, "low": 1, "high": 2}

HALLUCINATION_TYPE_MAP = {"tool_mismatch": 1, "false_information": 2, "resolution_fabrication": 3, "other": 4}

# ---------------------------------------------------------------------------
# Transform helpers
# ---------------------------------------------------------------------------

_CONVERSATION_ENUM_FIELDS: dict[str, dict[str, int]] = {
    "medium": MEDIUM_MAP,
    "channel": CHANNEL_MAP,
    "status": STATUS_MAP,
    "environment": ENVIRONMENT_MAP,
}


def _map_enum(value: Any, mapping: dict[str, int], default: int = 0) -> int:
    if value is None:
        return default
    mapped = mapping.get(str(value).lower())
    if mapped is None:
        logger.debug("Unmapped enum value: %s", value)
        return default
    return mapped


def _strip_agent_prefix(val: Optional[str]) -> Optional[str]:
    if val is None:
        return None
    if val.startswith("agent_template_"):
        return val[len("agent_template_"):]
    if val.startswith("agent_"):
        return val[len("agent_"):]
    return val


def _epoch_ms_to_iso(ts: Any) -> Optional[str]:
    if ts is None:
        return None
    return datetime.fromtimestamp(ts / 1000, tz=timezone.utc).isoformat()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _extract_text_content(content: Any) -> Optional[str]:
    if content is None:
        return None
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        texts = [
            part["text"]
            for part in content
            if isinstance(part, dict) and part.get("type") == "text" and isinstance(part.get("text"), str)
        ]
        joined = "\n".join(texts)
        return joined if joined else None
    return None


class AnalyticsClient:
    """Fire-and-forget client for double-writing to the analytics service PG database.

    Does all ES->PG transformations (enum mapping, prefix stripping, timestamp conversion)
    before sending. Analytics service is a thin passthrough to PG.
    All methods swallow errors and log warnings -- PG writes must never block ES writes.
    """

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @classmethod
    async def create_conversation(cls, conversation_id: str, org_id: str, **fields: Any) -> None:
        body = cls._transform_conversation(fields)
        await cls._request("POST", "/internal/v1/ticket-ingest/conversations", conversation_id, org_id, body)

    @classmethod
    async def update_conversation(cls, conversation_id: str, org_id: str, **fields: Any) -> None:
        body = cls._transform_conversation(fields)
        await cls._request("PATCH", "/internal/v1/ticket-ingest/conversations", conversation_id, org_id, body)

    @classmethod
    async def upsert_analysis(cls, conversation_id: str, org_id: str, **fields: Any) -> None:
        body = cls._transform_analysis(fields)
        await cls._request("POST", "/internal/v1/ticket-ingest/analyses", conversation_id, org_id, body)

    @classmethod
    async def upsert_messages(
        cls, conversation_id: str, org_id: str, messages: list[Any], *, start_index: int = 0,
    ) -> None:
        """Append new messages starting at start_index. Uses same endpoint as upsert_messages."""
        try:
            body = cls._transform_messages(messages, start_index=start_index)
        except Exception:
            logger.warning(
                "Analytics double-write serialization error",
                extra={"conversation_id": conversation_id, "org_id": org_id, "path": "/internal/v1/ticket-ingest/messages"},
                exc_info=True,
            )
            return
        await cls._request("POST", "/internal/v1/ticket-ingest/messages", conversation_id, org_id, body)

    @classmethod
    async def upsert_code_executions(
        cls, conversation_id: str, org_id: str, code_executions: list[Any],
    ) -> None:
        """Upsert pre-merged code executions. Use merge_code_executions() to merge first."""
        body = cls._transform_code_executions(code_executions)
        await cls._request("POST", "/internal/v1/ticket-ingest/code-executions", conversation_id, org_id, body)

    @classmethod
    async def upsert_custom_fields(
        cls, conversation_id: str, org_id: str, custom_fields: list[dict[str, Any]],
    ) -> None:
        """Upsert conversation-level custom fields.

        Accepts to_es_doc() output (name/field_type/value keys) and transforms
        to PG format (field_name + value columns, no field_type).
        """
        body = [
            {
                "field_name": d["name"],
                "string_val": d.get("string_val"),
                "number_val": d.get("number_val"),
                "boolean_val": d.get("boolean_val"),
                "json_val": d.get("json_val"),
            }
            for d in custom_fields
        ]
        await cls._request("POST", "/internal/v1/ticket-ingest/custom-fields", conversation_id, org_id, body)

    @classmethod
    async def upsert_message_custom_fields(
        cls, conversation_id: str, org_id: str, msg_custom_fields: list[dict[str, Any]],
    ) -> None:
        """Upsert message-level custom fields.

        Accepts to_es_doc() output (field_name + results array) and flattens
        to individual rows with field_name, message_index, and value columns.
        """
        body: list[dict[str, Any]] = []
        for field in msg_custom_fields:
            field_name = field["field_name"]
            for result in field.get("results", []):
                row = {
                    "field_name": field_name,
                    "message_index": result["message_index"],
                    "string_val": result.get("string_val"),
                    "number_val": result.get("number_val"),
                    "boolean_val": result.get("boolean_val"),
                    "json_val": result.get("json_val"),
                }
                body.append(row)
        await cls._request("POST", "/internal/v1/ticket-ingest/message-custom-fields", conversation_id, org_id, body)

    @classmethod
    async def ingest(
        cls,
        conversation_id: str,
        org_id: str,
        conversation: Optional[dict[str, Any]] = None,
        messages: Optional[list[Any]] = None,
        code_executions: Optional[list[Any]] = None,
        api_metrics: Optional[list[Any]] = None,
        created_at_ms: Optional[int] = None,
    ) -> None:
        """Atomic upsert of conversation + messages + code_executions in a single transaction.

        Use this when writing conversation + child records together to avoid FK race conditions.
        Voice passes raw tool_logs as code_executions and api_metrics separately —
        they are merged 1:1 by index here before transform.
        Chat passes only code_executions (api_metrics=None).

        created_at_ms: absolute epoch ms of conversation start. Used by voice to convert
        relative message offsets into absolute timestamps for PG.
        """
        try:
            body: dict[str, Any] = {}
            if conversation is not None:
                body["conversation"] = cls._transform_conversation(conversation)
            if messages is not None:
                body["messages"] = cls._transform_messages(messages, created_at_ms=created_at_ms)
            if code_executions is not None:
                merged = cls.merge_code_executions(code_executions, api_metrics)
                body["code_executions"] = cls._transform_code_executions(merged)
        except Exception:
            logger.warning(
                "Analytics double-write serialization error",
                extra={"conversation_id": conversation_id, "org_id": org_id, "path": "/internal/v1/ticket-ingest/conversations/ingest"},
                exc_info=True,
            )
            return
        await cls._request("POST", "/internal/v1/ticket-ingest/conversations/ingest", conversation_id, org_id, body)

    @staticmethod
    def merge_code_executions(
        tool_logs: list[Any], api_metrics: Optional[list[Any]] = None,
        *, start_index: int = 0,
    ) -> list[dict[str, Any]]:
        """Merge tool_logs_v2 + api_metrics arrays 1:1 by index.

        Voice sends both arrays. Chat only sends tool_logs (api_metrics=None).
        Call this before passing to upsert_code_executions() or ingest().
        """
        if api_metrics is not None and len(api_metrics) != len(tool_logs):
            logger.warning(
                "api_metrics/tool_logs length mismatch, ignoring api_metrics",
                extra={
                    "api_metrics_length": len(api_metrics),
                    "tool_logs_length": len(tool_logs),
                    "api_metrics": api_metrics,
                    "tool_logs": tool_logs,
                },
            )
            api_metrics = None

        result: list[dict[str, Any]] = []
        for i, log in enumerate(tool_logs):
            log = log if isinstance(log, dict) else {}
            metric = api_metrics[i] if api_metrics and i < len(api_metrics) else None
            metric = metric if isinstance(metric, dict) else None

            if metric and metric.get("status"):
                status = metric["status"]
            elif log.get("success") is True:
                status = "success"
            elif log.get("success") is False:
                status = "failure"
            else:
                status = None

            result.append({
                "call_index": start_index + i,
                "message_index": None,
                "executed_at": log.get("timestamp"),
                "tool_name": (metric or {}).get("name") or log.get("name"),
                "tool_type": (metric or {}).get("type") or log.get("tool_type"),
                "status": status,
                "duration_ms": round((metric or {}).get("duration_ms") or log.get("duration_ms") or 0),
                "input": {"args": metric["args"]} if metric and metric.get("args") is not None else None,
                "output": {"result": log["output"]} if log.get("output") is not None else None,
                "error": None,
                "logs": log.get("logs"),
            })
        return result

    # ------------------------------------------------------------------
    # Transform helpers
    # ------------------------------------------------------------------

    @classmethod
    def _transform_conversation(cls, fields: dict[str, Any]) -> dict[str, Any]:
        body: dict[str, Any] = {}
        for key, value in fields.items():
            if key in ("conversation_id", "org_id"):
                continue
            if key in _CONVERSATION_ENUM_FIELDS:
                body[key] = _map_enum(value, _CONVERSATION_ENUM_FIELDS[key])
            elif key in ("agent_id", "agent_template_id"):
                body[key] = _strip_agent_prefix(value)
            elif key in ("created_at", "finished_at"):
                body[key] = _epoch_ms_to_iso(value)
            elif key == "agent_version":
                body[key] = to_pg_agent_version(value)
            else:
                body[key] = value
        return body

    @classmethod
    def _transform_analysis(cls, fields: dict[str, Any]) -> dict[str, Any]:
        body: dict[str, Any] = {}
        for key, value in fields.items():
            if key in ("conversation_id", "org_id"):
                continue
            if key == "sentiment":
                body[key] = _map_enum(value, SENTIMENT_MAP)
            elif key == "resolution_status":
                body[key] = _map_enum(value, RESOLUTION_STATUS_MAP)
            elif key == "hallucination_severity":
                body[key] = _map_enum(value, HALLUCINATION_SEVERITY_MAP) if value is not None else None
            elif key == "hallucination_type":
                body[key] = _map_enum(value, HALLUCINATION_TYPE_MAP) if value is not None else None
            elif key in ("sentiment_reasoning", "resolution_reasoning"):
                body[key] = value if value is not None else []
            else:
                body[key] = value
        return body

    # Timestamps below this are treated as relative offsets from call start,
    # not absolute epoch ms. ~year 2000 in epoch ms; a 24h call maxes at 86_400_000.
    _RELATIVE_TS_THRESHOLD = 946_684_800_000

    @classmethod
    def _transform_messages(
        cls, messages: list[Any], *, start_index: int = 0, created_at_ms: Optional[int] = None,
    ) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        for i, msg in enumerate(messages):
            raw = msg.to_elastic_format() if hasattr(msg, "to_elastic_format") else msg
            ts = raw.get("timestamp")
            # Voice stores timestamps as ms offsets from call start — convert to absolute
            if ts is not None and ts < cls._RELATIVE_TS_THRESHOLD and created_at_ms is not None:
                ts = created_at_ms + ts
            result.append({
                "message_index": start_index + i,
                "role": _map_enum(raw.get("role"), ROLE_MAP),
                "sent_at": _epoch_ms_to_iso(ts) or _now_iso(),
                "content": _extract_text_content(raw.get("content")),
                "tool_calls": raw.get("tool_calls"),
                "tool_call_id": raw.get("tool_call_id"),
                "speech_id": raw.get("speech_id"),
                "duration_ms": round(raw["duration_ms"]) if raw.get("duration_ms") is not None else None,
                "eou_delay_ms": round(raw["eou_delay_ms"]) if raw.get("eou_delay_ms") is not None else None,
                "llm_ttft_ms": round(raw["llm_ttft_ms"]) if raw.get("llm_ttft_ms") is not None else None,
                "tts_ttfb_ms": round(raw["tts_ttfb_ms"]) if raw.get("tts_ttfb_ms") is not None else None,
                "e2e_latency_ms": round(raw["e2e_latency_ms"]) if raw.get("e2e_latency_ms") is not None else None,
                "input_tokens": raw.get("input_tokens"),
                "output_tokens": raw.get("output_tokens"),
                "sources": raw.get("sources"),
                "variable_store": raw.get("variable_store"),
                "email_message_id": raw.get("message_id"),
                "cc": raw.get("cc"),
                "bcc": raw.get("bcc"),
            })
        return result

    @classmethod
    def _transform_code_executions(cls, code_executions: list[Any]) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        for i, exec_data in enumerate(code_executions):
            if not isinstance(exec_data, dict):
                continue
            result.append({
                "call_index": exec_data.get("call_index", i),
                "message_index": exec_data.get("message_index"),
                "executed_at": _epoch_ms_to_iso(exec_data.get("executed_at")) or _now_iso(),
                "tool_name": exec_data.get("tool_name", "unknown"),
                "tool_type": _map_enum(exec_data.get("tool_type"), TOOL_TYPE_MAP),
                "status": _map_enum(exec_data.get("status"), TOOL_STATUS_MAP),
                "duration_ms": exec_data.get("duration_ms", 0),
                "input": exec_data.get("input"),
                "output": exec_data.get("output"),
                "error": exec_data.get("error"),
                "logs": exec_data.get("logs"),
            })
        return result

    # ------------------------------------------------------------------
    # Infra
    # ------------------------------------------------------------------

    _background_tasks: set[asyncio.Task[None]] = set()

    @classmethod
    def fire_and_forget(cls, coro: Any) -> None:
        loop = asyncio.get_running_loop()
        task = loop.create_task(coro)
        cls._background_tasks.add(task)
        task.add_done_callback(cls._background_tasks.discard)

    @classmethod
    async def _request(cls, method: str, path: str, conversation_id: str, org_id: str, body: Any) -> None:
        try:
            session = await HTTPClientManager.get_session()
            url = f"{_ANALYTICS_SERVICE_URL}{path}"
            params = {"conversation_id": conversation_id, "org_id": org_id}
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {_ANALYTICS_SERVICE_TOKEN}",
                "X-Team-Id": org_id,
            }
            async with session.request(method, url, json=body, params=params, headers=headers, timeout=_TIMEOUT) as response:
                if response.status >= 400:
                    response_text = await response.text()
                    logger.warning(
                        "Analytics double-write failed",
                        extra={
                            "conversation_id": conversation_id,
                            "org_id": org_id,
                            "status": response.status,
                            "response_text": response_text,
                            "method": method,
                            "path": path,
                            "payload": json.dumps(body, default=str),
                        },
                    )
        except Exception:
            logger.warning(
                "Analytics double-write error",
                extra={
                    "conversation_id": conversation_id,
                    "org_id": org_id,
                    "method": method,
                    "path": path,
                    "payload": json.dumps(body, default=str),
                },
                exc_info=True,
            )
