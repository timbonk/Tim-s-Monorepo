import datetime as dt
import json
from typing import Any, Dict

from elasticsearch import AsyncElasticsearch
from litellm.integrations.custom_logger import CustomLogger
from pydantic import BaseModel
from shared.utils.vault import get_secret

from logger import GlobalLogger

# ---------- elasticsearch client & constants ---------------------------
ES_HOST         = get_secret("LOGS_ELASTIC_ENDPOINT")
WRITE_ALIAS     = "llm-logs-write"

es = AsyncElasticsearch(ES_HOST, api_key=get_secret("LOGS_ELASTIC_API_KEY"), request_timeout=10)


# ---------- LiteLLM → Elasticsearch callback ---------------------------
class ElasticsearchLogger(CustomLogger):
    """
    LiteLLM fires this once per completed request (streaming or not).
    The record layout matches the strings-first mapping & ILM rollover
    we set up earlier.
    """

    async def async_log_success_event(
        self,
        kwargs: Dict[str, Any],
        response_obj: Any,
        start_time: dt.datetime,
        end_time: dt.datetime,
    ):
        try:
            # Extract optional per-call metadata passed via LiteLLM (e.g. pipeline name)
            metadata = kwargs.get('litellm_params', {}).get('metadata')
            if isinstance(metadata, dict):
                metadata.pop("hidden_params", None)

            # Extract token usage from response_obj.usage (standard LiteLLM response)
            usage = getattr(response_obj, "usage", None)
            prompt_tokens = getattr(usage, "prompt_tokens", None) if usage else None
            completion_tokens = getattr(usage, "completion_tokens", None) if usage else None
            total_tokens = getattr(usage, "total_tokens", None) if usage else None

            record = {
                "@timestamp": int(start_time.timestamp() * 1000),   # epoch-ms
                "service": "jobs",
                "model": response_obj.model,                        # keyword
                "total_tokens": total_tokens,
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "response_time": (end_time - start_time).total_seconds(),
                "response_cost": kwargs.get("response_cost"),
                "messages": json.dumps(kwargs.get("messages", [])),
            }

            # Only log response if choices are available (e.g., not for embeddings)
            if hasattr(response_obj, "choices") and response_obj.choices:
                record["response"] = json.dumps(response_obj.choices[0].model_dump(mode="json"))

            # Correlation metadata
            if isinstance(metadata, dict):
                for key in (
                    "call_id",
                    "conversation_id",
                    "message_id",
                    "agent_id",
                    "org_id",
                    "speech_id",
                    "pipeline",
                ):
                    if metadata.get(key) is not None:
                        record[key] = metadata.get(key)
            # Preserve full metadata payload (stringified) for debugging
            record["metadata"] = json.dumps(metadata)

            # --- robust serialisation for response_format ----------------
            rf = kwargs.get("response_format")
            if rf is None:
                rf_serialized = None
            elif isinstance(rf, dict):
                rf_serialized = json.dumps(rf)
            elif isinstance(rf, type) and issubclass(rf, BaseModel):
                try:
                    schema_dict = rf.model_json_schema()
                except AttributeError:
                    schema_dict = rf.schema()
                rf_serialized = json.dumps(schema_dict)
            else:
                rf_serialized = str(rf)

            record.update(
                {
                    "temperature": kwargs.get("temperature"),
                    "response_format": rf_serialized,
                    "tools": json.dumps(kwargs.get("tools"))
                    if kwargs.get("tools") is not None
                    else None,
                    "reasoning_effort": str(kwargs.get("reasoning_effort"))
                    if kwargs.get("reasoning_effort") is not None
                    else None,
                    "verbosity": str(kwargs.get("extra_body", {}).get("verbosity"))
                    if kwargs.get("extra_body", {}).get("verbosity") is not None
                    else None,
                }
            )

            # Remove keys whose value is still None (was not present in kwargs)
            record = {k: v for k, v in record.items() if v is not None}

            await es.index(index=WRITE_ALIAS, document=record, refresh=False)
        except Exception as e:
            GlobalLogger.warning(
                f"ElasticsearchLogger: failed to index success record: {str(e)}"
            )

    async def async_log_failure_event(
        self,
        kwargs: Dict[str, Any],
        response_obj: Any,
        start_time: dt.datetime,
        end_time: dt.datetime,
    ):
        """Optional: capture exceptions so ops can search for them."""
        try:
            record = {
                "@timestamp": int(end_time.timestamp() * 1000),
                "model": kwargs.get("model"),
                "status": "error",
                "exception": str(response_obj),
                "request_args": json.dumps(kwargs, default=str),
            }
            await es.index(index=WRITE_ALIAS, document=record, refresh=False)
        except Exception as e:
            GlobalLogger.warning(
                f"ElasticsearchLogger: failed to index failure record: {str(e)}"
            )