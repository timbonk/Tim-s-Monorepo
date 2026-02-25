"""
Async Elasticsearch cache client for storing per-ticket summaries and embeddings
for Insight runs on the dedicated cache cluster.

This module manages per-org indices behind a stable alias and provides a
batch upsert API keyed by (insight_id, ticket_id, summarization_prompt_hash).
"""

import hashlib
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List

from elasticsearch import AsyncElasticsearch, helpers
from shared.utils.vault import get_secret

logger = logging.getLogger("insights.cache")


# Single async client targeting the cache cluster
cache_es = AsyncElasticsearch(
    get_secret("CACHE_ELASTIC_ENDPOINT"),
    api_key=get_secret("CACHE_ELASTIC_API_KEY"),
    request_timeout=120,
    max_retries=3,
    retry_on_timeout=True,
    retry_on_status=[502, 503, 504],
)


def _concrete_index_name(org_id: str) -> str:
    # v2: Uses Gemini embeddings (3072-dim) instead of Voyage (512-dim)
    return f"insights_cache_{org_id}_v2"


def _mapping() -> Dict[str, Any]:
    return {
        "mappings": {
            "dynamic": False,
            "properties": {
                "ticket_id": {"type": "keyword"},
                "insight_id": {"type": "keyword"},
                "insight_run_id": {"type": "keyword"},
                "summarization_prompt": {"type": "text", "index": False},
                "summarization_prompt_hash": {"type": "keyword"},
                "summary": {"type": "text"},
                # Store embeddings as numeric arrays (no vector ops in ES needed)
                "embedding": {"type": "float"},
                "created_at": {"type": "date"},
            }
        },
    }


async def ensure_cache_index_and_alias(org_id: str) -> None:
    """Ensure the per-org concrete index exists (no alias used)."""
    index = _concrete_index_name(org_id)

    try:
        # Create concrete index if missing
        if not await cache_es.indices.exists(index=index):
            await cache_es.indices.create(index=index, body=_mapping())
            logger.info("Created cache index %s", index)
    except Exception as exc:  # pragma: no cover
        logger.error("Failed to ensure cache index for org %s: %s", org_id, exc)
        raise


def _prompt_hash(summarization_prompt: str) -> str:
    return hashlib.sha256(summarization_prompt.encode("utf-8")).hexdigest()


async def store_insight_ticket_cache_batch(
    *,
    org_id: str,
    insight_id: str,
    insight_run_id: str,
    summarization_prompt: str,
    ticket_ids: List[str],
    summaries: List[str],
    embeddings: List[List[float]],
    created_at_iso: str | None = None,
) -> int:
    """Bulk upsert per-ticket cache docs for a specific run.

    Doc _id is deterministic to guarantee uniqueness:
        {insight_id}:{ticket_id}:{summarization_prompt_hash}
    """
    await ensure_cache_index_and_alias(org_id)

    index = _concrete_index_name(org_id)
    prompt_hash = _prompt_hash(summarization_prompt)
    created_at = created_at_iso or datetime.now(tz=timezone.utc).isoformat()

    # Log write context including prompt hash
    try:
        logger.info(
            "[cache.write] index=%s insight_id=%s run_id=%s prompt_hash=%s tickets=%s",
            index,
            insight_id,
            insight_run_id,
            prompt_hash,
            len(ticket_ids),
        )
    except Exception:
        pass

    operations: List[Dict[str, Any]] = []
    for ticket_id, summary, embedding in zip(ticket_ids, summaries, embeddings):
        doc_id = f"{insight_id}:{ticket_id}:{prompt_hash}"
        operations.append(
            {
                "_op_type": "index",  # idempotent replace
                "_index": index,
                "_id": doc_id,
                "_source": {
                    "ticket_id": ticket_id,
                    "insight_id": insight_id,
                    "insight_run_id": insight_run_id,
                    "summarization_prompt": summarization_prompt,
                    "summarization_prompt_hash": prompt_hash,
                    "summary": summary,
                    "embedding": embedding,
                    "created_at": created_at,
                },
            }
        )

    try:
        success, errors = await helpers.async_bulk(
            cache_es, operations, raise_on_error=False, stats_only=False
        )
        if errors:
            # errors is a list of error items; log the first few for visibility
            logger.error("Cache bulk had %d error items. Sample: %s", len(errors), errors[:3])
        logger.info("Cached %d/%d docs for org %s insight %s", success, len(operations), org_id, insight_id)
        return int(success)
    except Exception as exc:  # pragma: no cover
        logger.error("Cache bulk upsert failed: %s", exc)
        return 0


# -----------------------------------------------------------------------------
# Cache reads
# -----------------------------------------------------------------------------
async def fetch_cached_summaries_embeddings(
    *,
    org_id: str,
    insight_id: str,
    summarization_prompt: str,
    ticket_ids: List[str],
) -> Dict[str, Dict[str, Any]]:
    """Return a map of ticket_id -> { summary, embedding } for cached entries.

    Uses deterministic doc ids to perform a single mget against the alias.
    """
    if not ticket_ids:
        return {}

    await ensure_cache_index_and_alias(org_id)

    index = _concrete_index_name(org_id)
    prompt_hash = _prompt_hash(summarization_prompt)

    doc_ids = [f"{insight_id}:{tid}:{prompt_hash}" for tid in ticket_ids]
    # Log read context including prompt hash
    try:
        sample_doc = doc_ids[0] if doc_ids else ""
        logger.info(
            "[cache.read] index=%s insight_id=%s prompt_hash=%s requested=%s sample_doc_id=%s",
            index,
            insight_id,
            prompt_hash,
            len(ticket_ids),
            sample_doc,
        )
    except Exception:
        pass
    try:
        # Strict field search: match insight_id, prompt hash and requested ticket_ids
        body = {
            "size": len(ticket_ids),
            "query": {
                "bool": {
                    "filter": [
                        {"term": {"insight_id": insight_id}},
                        {"term": {"summarization_prompt_hash": prompt_hash}},
                        {"terms": {"ticket_id": ticket_ids}},
                    ]
                }
            },
            "_source": ["ticket_id", "summary", "embedding"],
        }
        res = await cache_es.search(index=index, body=body)
        hits = res.get("hits", {}).get("hits", [])

        result: Dict[str, Dict[str, Any]] = {}
        for h in hits:
            src = h.get("_source", {})
            tid = src.get("ticket_id")
            if not tid:
                continue
            result[tid] = {
                "summary": src.get("summary", ""),
                "embedding": src.get("embedding"),
            }
        logger.info(
            "[cache] search hits=%s, requested=%s",
            len(result),
            len(ticket_ids),
        )
        return result
    except Exception as exc:
        logger.error("Cache mget failed: %s", exc)
        return {}

