"""
Tests for utils/embedding_utils.py
"""

import os
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio


import shared.utils.embedding_utils as embedding_utils_module
from shared.utils.embedding_utils import (
    EmbeddingModel,
    MODEL_DIMENSIONS,
    get_embedding,
    get_embeddings,
)
from shared.utils.http_client import HTTPClientManager


@pytest_asyncio.fixture(autouse=True)
async def reset_session():
    """Reset HTTPClientManager state before and after each test."""
    await HTTPClientManager.reset()
    yield
    await HTTPClientManager.reset()


@pytest.fixture
def mock_gemini_api_key():
    """Ensure GEMINI_API_KEY is set for tests."""
    original = os.environ.get("GEMINI_API_KEY")
    os.environ["GEMINI_API_KEY"] = "test-api-key"
    yield
    if original:
        os.environ["GEMINI_API_KEY"] = original
    else:
        os.environ.pop("GEMINI_API_KEY", None)


@pytest.fixture
def sample_embedding():
    """Return a sample embedding vector."""
    return [0.1] * 100


def make_mock_response(status, json_data=None, text_data=None):
    """Create a mock aiohttp response."""
    mock_resp = AsyncMock()
    mock_resp.status = status
    mock_resp.json = AsyncMock(return_value=json_data)
    mock_resp.text = AsyncMock(return_value=text_data)
    return mock_resp


def make_mock_session(responses):
    """Create a mock session that returns responses in order.

    Args:
        responses: List of mock responses to return in order
    """
    mock_session = MagicMock()
    call_idx = [0]  # Use list to allow mutation in closure

    def mock_post(*args, **kwargs):
        ctx = AsyncMock()
        idx = min(call_idx[0], len(responses) - 1)
        ctx.__aenter__ = AsyncMock(return_value=responses[idx])
        ctx.__aexit__ = AsyncMock(return_value=None)
        call_idx[0] += 1
        return ctx

    mock_session.post = mock_post
    mock_session.call_count = lambda: call_idx[0]
    return mock_session


# ---------------------------------------------------------------------------
# EmbeddingModel Tests
# ---------------------------------------------------------------------------

class TestEmbeddingModel:
    def test_all_models_have_dimensions(self):
        for model in EmbeddingModel:
            assert model in MODEL_DIMENSIONS

    def test_model_values(self):
        assert EmbeddingModel.GEMINI_001.value == "gemini/gemini-embedding-001"
        assert EmbeddingModel.OPENAI_LARGE.value == "text-embedding-3-large"
        assert EmbeddingModel.EMBED_4.value == "cohere/embed-v4.0"


# ---------------------------------------------------------------------------
# get_embeddings Tests (Gemini)
# ---------------------------------------------------------------------------

class TestGeminiEmbeddings:
    @pytest.mark.asyncio
    async def test_empty_input(self, mock_gemini_api_key):
        result = await get_embeddings([])
        assert result == []

    @pytest.mark.asyncio
    async def test_missing_api_key(self):
        original = os.environ.pop("GEMINI_API_KEY", None)
        try:
            with pytest.raises(ValueError, match="GEMINI_API_KEY"):
                await get_embeddings(["test"])
        finally:
            if original:
                os.environ["GEMINI_API_KEY"] = original

    @pytest.mark.asyncio
    async def test_single_text(self, mock_gemini_api_key, sample_embedding):
        response = make_mock_response(200, {"embeddings": [{"values": sample_embedding}]})
        mock_session = make_mock_session([response])

        with patch.object(HTTPClientManager, "get_session", new_callable=AsyncMock, return_value=mock_session):
            result = await get_embeddings(["test"])

        assert result == [sample_embedding]

    @pytest.mark.asyncio
    async def test_batch_texts(self, mock_gemini_api_key, sample_embedding):
        response = make_mock_response(200, {"embeddings": [{"values": sample_embedding}] * 3})
        mock_session = make_mock_session([response])

        with patch.object(HTTPClientManager, "get_session", new_callable=AsyncMock, return_value=mock_session):
            result = await get_embeddings(["a", "b", "c"])

        assert len(result) == 3

    @pytest.mark.asyncio
    async def test_chunking(self, mock_gemini_api_key, sample_embedding):
        """Should chunk large batches into multiple API calls."""
        # First call returns 100 embeddings, second returns 50
        resp1 = make_mock_response(200, {"embeddings": [{"values": sample_embedding}] * 100})
        resp2 = make_mock_response(200, {"embeddings": [{"values": sample_embedding}] * 50})
        mock_session = make_mock_session([resp1, resp2])

        with patch.object(HTTPClientManager, "get_session", new_callable=AsyncMock, return_value=mock_session):
            result = await get_embeddings(["t"] * 150, max_batch_size=100)

        assert mock_session.call_count() == 2
        assert len(result) == 150

    @pytest.mark.asyncio
    async def test_retry_on_failure(self, mock_gemini_api_key, sample_embedding):
        """Should retry failed requests."""
        fail_resp = make_mock_response(500, text_data="Server error")
        success_resp = make_mock_response(200, {"embeddings": [{"values": sample_embedding}]})
        mock_session = make_mock_session([fail_resp, success_resp])

        with patch.object(HTTPClientManager, "get_session", new_callable=AsyncMock, return_value=mock_session):
            with patch("asyncio.sleep", new_callable=AsyncMock):
                result = await get_embeddings(["test"])

        assert mock_session.call_count() == 2
        assert result == [sample_embedding]

    @pytest.mark.asyncio
    async def test_raises_after_max_retries(self, mock_gemini_api_key):
        """Should raise after exhausting retries."""
        fail_resp = make_mock_response(500, text_data="Server error")
        mock_session = make_mock_session([fail_resp, fail_resp, fail_resp, fail_resp])

        with patch.object(HTTPClientManager, "get_session", new_callable=AsyncMock, return_value=mock_session):
            with patch("asyncio.sleep", new_callable=AsyncMock):
                with pytest.raises(Exception, match="Gemini API error"):
                    await get_embeddings(["test"])


# ---------------------------------------------------------------------------
# get_embeddings Tests (LiteLLM)
# ---------------------------------------------------------------------------

class TestLiteLLMEmbeddings:
    @pytest.mark.asyncio
    async def test_openai_batch(self, sample_embedding):
        mock_response = MagicMock()
        mock_response.data = [
            {"embedding": sample_embedding},
            {"embedding": sample_embedding},
        ]

        with patch("litellm.aembedding", new_callable=AsyncMock) as mock:
            mock.return_value = mock_response
            result = await get_embeddings(["a", "b"], model=EmbeddingModel.OPENAI_LARGE)

        mock.assert_called_once_with(model="text-embedding-3-large", input=["a", "b"])
        assert len(result) == 2

    @pytest.mark.asyncio
    async def test_handles_dict_response(self, sample_embedding):
        mock_response = {"data": [{"embedding": sample_embedding}]}

        with patch("litellm.aembedding", new_callable=AsyncMock) as mock:
            mock.return_value = mock_response
            result = await get_embeddings(["test"], model=EmbeddingModel.VOYAGE_3)

        assert result == [sample_embedding]


# ---------------------------------------------------------------------------
# get_embedding Tests (Single text convenience)
# ---------------------------------------------------------------------------

class TestGetEmbedding:
    @pytest.mark.asyncio
    async def test_single_embedding(self, sample_embedding):
        with patch.object(embedding_utils_module, "get_embeddings", new_callable=AsyncMock) as mock:
            mock.return_value = [sample_embedding]
            result = await get_embedding("test")

        mock.assert_called_once_with(["test"], EmbeddingModel.GEMINI_001)
        assert result == sample_embedding
