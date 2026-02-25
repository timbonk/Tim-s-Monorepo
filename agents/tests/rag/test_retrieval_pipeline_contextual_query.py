from types import SimpleNamespace

import pytest
from shared.schemas import OpenAIMessage, TextInput

import rag.retrieval.pipeline as pipeline_module
from rag.retrieval.config import RetrievalConfig
from rag.retrieval.pipeline import RetrievalPipeline


@pytest.mark.asyncio
async def test_get_contextual_query_uses_textinput_text(monkeypatch):
    captured = {}

    async def fake_acompletion(*, model, messages, temperature, max_tokens):
        captured["messages"] = messages
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="query"))]
        )

    monkeypatch.setattr(pipeline_module.litellm, "acompletion", fake_acompletion)

    config = RetrievalConfig(index_name="test_index")
    pipeline = RetrievalPipeline(config)

    conv_history = [
        OpenAIMessage(role="system", content="sys prompt"),
        OpenAIMessage(role="user", content=[TextInput(text="Hello"), TextInput(text="world")]),
        OpenAIMessage(role="assistant", content=[TextInput(text="Hi there")]),
        OpenAIMessage(role="user", content=[TextInput(text="Next question")]),
    ]

    await pipeline.get_contextual_query(conv_history)

    user_prompt = captured["messages"][1]["content"]
    assert "user: Hello world" in user_prompt
    assert "assistant: Hi there" in user_prompt
    assert "user: Next question" in user_prompt
    assert "TextInput(" not in user_prompt
    assert "system:" not in user_prompt
