"""
Unified embedding utilities for all services.

Provides embedding functions for various providers (Gemini, OpenAI, Voyage,
Cohere) with batch support. Uses HTTPClientManager for session management.

Usage:
    from utils.embedding_utils import (
        get_embedding,
        get_embeddings,
        EmbeddingModel,
    )

Session lifecycle is managed by the application:
    - FastAPI: HTTPClientManager.close_all() in lifespan shutdown
    - Modal jobs: Use HTTPClientManager.scoped_session() context manager
"""

import asyncio
import logging
import os
from enum import StrEnum
from typing import List
from urllib.parse import urlencode

import litellm

from .http_client import HTTPClientManager


logger = logging.getLogger(__name__)


class EmbeddingModel(StrEnum):
    """Embedding models available across all services."""
    OPENAI_LARGE = "text-embedding-3-large"
    OPENAI_SMALL = "text-embedding-3-small"
    VOYAGE_3 = "voyage/voyage-3"
    VOYAGE_3_LITE = "voyage/voyage-3-lite"
    VOYAGE_3_5_LITE = "voyage/voyage-3.5-lite"
    VOYAGE_3_5 = "voyage/voyage-3.5"
    EMBED_4 = "cohere/embed-v4.0"
    GEMINI_001 = "gemini/gemini-embedding-001"


MODEL_DIMENSIONS = {
    EmbeddingModel.OPENAI_LARGE: 3072,
    EmbeddingModel.OPENAI_SMALL: 1536,
    EmbeddingModel.VOYAGE_3: 1024,
    EmbeddingModel.VOYAGE_3_LITE: 512,
    EmbeddingModel.VOYAGE_3_5_LITE: 1024,
    EmbeddingModel.VOYAGE_3_5: 1024,
    EmbeddingModel.EMBED_4: 1536,
    EmbeddingModel.GEMINI_001: 3072,
}


# ---------------------------------------------------------------------------
# API Key Setup
# ---------------------------------------------------------------------------

from .vault import get_secret


def _ensure_api_keys() -> None:
    """Ensure required API keys are available in environment."""
    keys = ["GEMINI_API_KEY", "OPENAI_API_KEY", "VOYAGE_API_KEY", "COHERE_API_KEY"]
    for key in keys:
        if key not in os.environ:
            try:
                secret = get_secret(key)
                if secret:
                    os.environ[key] = secret
            except Exception as e:
                logger.warning(f"Failed to get {key} from vault: {e}")


_ensure_api_keys()


# ---------------------------------------------------------------------------
# Batch Embedding Implementation
# ---------------------------------------------------------------------------

async def _get_gemini_embeddings(
    texts: List[str],
    max_batch_size: int = 100,
    max_retries: int = 2,
    backoff_seconds: float = 1.0,
) -> List[List[float]]:
    """Get embeddings using Gemini's batchEmbedContents endpoint."""
    if not texts:
        return []

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY environment variable not set")

    model_name = "gemini-embedding-001"

    async def _embed_chunk(chunk: List[str]) -> List[List[float]]:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:batchEmbedContents?"
            + urlencode({"key": api_key})
        )
        data = {
            "requests": [
                {
                    "model": f"models/{model_name}",
                    "content": {"parts": [{"text": text}]}
                }
                for text in chunk
            ],
        }

        session = await HTTPClientManager.get_session()
        async with session.post(url, headers={"Content-Type": "application/json"}, json=data) as response:
            if response.status != 200:
                error_text = await response.text()
                raise Exception(f"Gemini API error: {response.status} - {error_text}")
            result = await response.json()
            return [e.get("values", []) for e in result.get("embeddings", [])]

    results: List[List[float]] = []
    for i in range(0, len(texts), max_batch_size):
        chunk = texts[i:i + max_batch_size]
        last_err: Exception | None = None

        for attempt in range(max_retries + 1):
            try:
                results.extend(await _embed_chunk(chunk))
                break
            except Exception as e:
                last_err = e
                if attempt < max_retries:
                    delay = backoff_seconds * (2 ** attempt)
                    logger.warning(f"Gemini batch failed (attempt {attempt + 1}), retrying in {delay}s: {e}")
                    await asyncio.sleep(delay)
                else:
                    raise last_err  # type: ignore[misc]

    return results


async def _get_litellm_embeddings(
    texts: List[str],
    model: EmbeddingModel,
    max_batch_size: int = 100,
) -> List[List[float]]:
    """Get embeddings using LiteLLM (OpenAI, Voyage, Cohere, etc.)."""
    if not texts:
        return []

    results: List[List[float]] = []
    for i in range(0, len(texts), max_batch_size):
        chunk = texts[i:i + max_batch_size]
        response = await litellm.aembedding(model=model.value, input=chunk)

        # Handle both dict and object response formats
        if isinstance(response, dict):
            results.extend([item['embedding'] for item in response['data']])
        else:
            results.extend([item["embedding"] for item in response.data])

    return results


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

async def get_embeddings(
    texts: List[str],
    model: EmbeddingModel = EmbeddingModel.GEMINI_001,
    max_batch_size: int = 100,
) -> List[List[float]]:
    """
    Get embeddings for a list of texts.

    Args:
        texts: List of texts to embed
        model: Embedding model to use
        max_batch_size: Maximum texts per API call

    Returns:
        List of embedding vectors in same order as input
    """
    if not texts:
        return []

    logger.info(f"Getting embeddings for {len(texts)} texts using {model.value}")

    if model == EmbeddingModel.GEMINI_001:
        return await _get_gemini_embeddings(texts, max_batch_size=max_batch_size)
    else:
        return await _get_litellm_embeddings(texts, model, max_batch_size=max_batch_size)


async def get_embedding(
    text: str,
    model: EmbeddingModel = EmbeddingModel.GEMINI_001,
) -> List[float]:
    """
    Get embedding for a single text.

    Args:
        text: Text to embed
        model: Embedding model to use

    Returns:
        Embedding vector
    """
    results = await get_embeddings([text], model)
    return results[0]


# Backwards compatibility alias
get_batched_gemini = _get_gemini_embeddings
