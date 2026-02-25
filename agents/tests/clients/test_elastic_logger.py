import datetime as dt
import json
import sys
import types
from unittest.mock import AsyncMock

import pytest

dummy_secrets = types.ModuleType("gigaml_secrets")


class DummySecretsManager:
    def __init__(self, *args, **kwargs):
        pass

    def get_secret(self, secret_name: str) -> str:
        if secret_name == "LOGS_ELASTIC_ENDPOINT":
            return "http://localhost:9200"
        if secret_name == "LOGS_ELASTIC_API_KEY":
            return "dummy-api-key"
        return f"dummy-{secret_name}"

    def upload_secret(self, secret_name: str, secret_value: str) -> None:
        pass


dummy_secrets.CachedSecretsManager = DummySecretsManager
sys.modules["gigaml_secrets"] = dummy_secrets

from clients.elastic_logger import ElasticsearchLogger  # noqa: E402


class DummyChoice:
    def __init__(self, payload):
        self._payload = payload

    def model_dump(self, mode="json"):
        return self._payload


class DummyResponse:
    def __init__(self, model, choices):
        self.model = model
        self.choices = choices


@pytest.mark.asyncio
async def test_async_log_success_event_promotes_agent_id(monkeypatch):
    mock_es = AsyncMock()
    monkeypatch.setattr("clients.elastic_logger.es", mock_es)

    logger = ElasticsearchLogger()
    start_time = dt.datetime(2024, 1, 1, tzinfo=dt.UTC)
    end_time = start_time + dt.timedelta(seconds=2)

    metadata = {
        "agent_id": "agent-123",
        "call_id": "call-456",
    }

    kwargs = {
        "total_tokens": 10,
        "prompt_tokens": 6,
        "completion_tokens": 4,
        "response_cost": 0.1,
        "messages": [{"role": "user", "content": "Hi"}],
        "litellm_params": {"metadata": metadata},
    }
    response_obj = DummyResponse("gpt-test", [DummyChoice({"ok": True})])

    await logger.async_log_success_event(kwargs, response_obj, start_time, end_time)

    mock_es.index.assert_awaited_once()
    _, call_kwargs = mock_es.index.call_args
    document = call_kwargs["document"]

    assert document["agent_id"] == "agent-123"
    assert document["call_id"] == "call-456"
    assert document["metadata"] == json.dumps(metadata)
