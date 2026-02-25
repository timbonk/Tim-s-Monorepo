"""Tests for search_documents() in rag/index/elastic_helper.py.

Verifies:
1. Tag-based searches run concurrently (not sequentially)
2. Results from multiple tags are correctly merged
3. Correct Elasticsearch query structure per tag
4. Fallback to simple kNN when no tag_distribution
5. Empty results from some tags don't break aggregation
"""

import asyncio
import time
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from rag.index.elastic_helper import search_documents
from rag.index.models import ElasticIndex
from rag.retrieval.config import TagDistribution


def _make_es_hit(doc_id: str, tag: str, content: str = "test content", score: float = 0.9):
    """Helper to create an Elasticsearch hit dict matching production format."""
    return {
        "_id": doc_id,
        "_score": score,
        "_source": {
            "content": content,
            "title": f"Doc {doc_id}",
            "tags": [tag],
        }
    }


def _make_es_response(hits: list):
    """Wrap hits in Elasticsearch response structure."""
    return {"hits": {"hits": hits}}


@pytest.fixture
def mock_index():
    index = MagicMock(spec=ElasticIndex)
    index.index_name = "test-index"
    return index


@pytest.fixture
def dummy_embedding():
    return [0.1] * 768


class TestTagBasedSearchConcurrency:
    """Verify tag-based searches execute concurrently, not sequentially."""

    @pytest.mark.asyncio
    async def test_concurrent_execution_is_faster_than_sequential(self, mock_index, dummy_embedding):
        """With 5 tags, wall-clock time should be ~1 sleep, not ~5x.

        If someone regresses to a sequential loop, this test will fail
        because total time would be >= 5 * delay instead of ~1 * delay.
        """
        delay_per_query = 0.1  # 100ms per ES query

        async def slow_search(**kwargs):
            await asyncio.sleep(delay_per_query)
            tag = kwargs["body"]["query"]["bool"]["must"][0]["knn"]["filter"]["term"]["tags"]
            return _make_es_response([_make_es_hit(f"doc-{tag}", tag)])

        tags = [TagDistribution(tag=f"kb-{i}", count=1) for i in range(5)]

        with patch("rag.index.elastic_helper.client") as mock_client:
            mock_client.search = AsyncMock(side_effect=slow_search)

            start = time.monotonic()
            docs = await search_documents(
                index=mock_index,
                vector_embedding=dummy_embedding,
                top_k=5,
                minimum_similarity=0.2,
                tag_distribution=tags,
            )
            elapsed = time.monotonic() - start

        # Concurrent: ~0.1s. Sequential would be ~0.5s.
        # Use 0.3s as threshold to allow for overhead without being flaky.
        assert elapsed < 0.3, (
            f"Tag-based searches took {elapsed:.2f}s — likely running sequentially. "
            f"Expected <0.3s for 5 concurrent queries with {delay_per_query}s each."
        )
        assert len(docs) == 5


class TestTagBasedSearchCorrectness:
    """Verify results from multiple tags are correctly merged."""

    @pytest.mark.asyncio
    async def test_returns_docs_from_all_tags(self, mock_index, dummy_embedding):
        """Each tag should contribute its requested count of docs."""
        tags = [
            TagDistribution(tag="kb-hotel", count=3),
            TagDistribution(tag="kb-casino", count=2),
        ]

        async def tag_aware_search(**kwargs):
            tag = kwargs["body"]["query"]["bool"]["must"][0]["knn"]["filter"]["term"]["tags"]
            size = kwargs["body"]["size"]
            hits = [_make_es_hit(f"{tag}-doc-{i}", tag) for i in range(size)]
            return _make_es_response(hits)

        with patch("rag.index.elastic_helper.client") as mock_client:
            mock_client.search = AsyncMock(side_effect=tag_aware_search)

            docs = await search_documents(
                index=mock_index,
                vector_embedding=dummy_embedding,
                top_k=5,
                minimum_similarity=0.2,
                tag_distribution=tags,
            )

        assert len(docs) == 5
        # Verify docs came from both tags
        hotel_docs = [d for d in docs if "kb-hotel" in (d.tags or [])]
        casino_docs = [d for d in docs if "kb-casino" in (d.tags or [])]
        assert len(hotel_docs) == 3
        assert len(casino_docs) == 2

    @pytest.mark.asyncio
    async def test_empty_results_from_some_tags(self, mock_index, dummy_embedding):
        """Tags returning 0 docs should not break aggregation."""
        tags = [
            TagDistribution(tag="kb-empty-1", count=2),
            TagDistribution(tag="kb-has-docs", count=3),
            TagDistribution(tag="kb-empty-2", count=1),
        ]

        async def mixed_search(**kwargs):
            tag = kwargs["body"]["query"]["bool"]["must"][0]["knn"]["filter"]["term"]["tags"]
            if "empty" in tag:
                return _make_es_response([])
            size = kwargs["body"]["size"]
            return _make_es_response([_make_es_hit(f"{tag}-{i}", tag) for i in range(size)])

        with patch("rag.index.elastic_helper.client") as mock_client:
            mock_client.search = AsyncMock(side_effect=mixed_search)

            docs = await search_documents(
                index=mock_index,
                vector_embedding=dummy_embedding,
                top_k=6,
                minimum_similarity=0.2,
                tag_distribution=tags,
            )

        # Only kb-has-docs returned results
        assert len(docs) == 3
        assert all("kb-has-docs" in (d.tags or []) for d in docs)


class TestQueryStructure:
    """Verify correct Elasticsearch query structure is sent per tag."""

    @pytest.mark.asyncio
    async def test_each_tag_gets_correct_filter_and_size(self, mock_index, dummy_embedding):
        """Each ES query must filter by the correct tag and request the correct size."""
        tags = [
            TagDistribution(tag="kb-alpha", count=4),
            TagDistribution(tag="kb-beta", count=2),
            TagDistribution(tag="kb-gamma", count=1),
        ]

        with patch("rag.index.elastic_helper.client") as mock_client:
            mock_client.search = AsyncMock(return_value=_make_es_response([]))

            await search_documents(
                index=mock_index,
                vector_embedding=dummy_embedding,
                top_k=7,
                minimum_similarity=0.3,
                tag_distribution=tags,
            )

        # Should have 3 calls, one per tag
        assert mock_client.search.call_count == 3

        # Collect all queries sent
        queries_sent = {}
        for call in mock_client.search.call_args_list:
            body = call.kwargs["body"]
            knn = body["query"]["bool"]["must"][0]["knn"]
            tag = knn["filter"]["term"]["tags"]
            queries_sent[tag] = {
                "size": body["size"],
                "similarity": knn["similarity"],
                "field": knn["field"],
            }

        # Verify each tag's query
        assert queries_sent["kb-alpha"]["size"] == 4
        assert queries_sent["kb-beta"]["size"] == 2
        assert queries_sent["kb-gamma"]["size"] == 1

        # All should use the same similarity and field
        for tag_query in queries_sent.values():
            assert tag_query["similarity"] == 0.3
            assert tag_query["field"] == "vector_embedding"


class TestSimpleKnnFallback:
    """Verify no-tag path uses simple kNN without tag filtering."""

    @pytest.mark.asyncio
    async def test_no_tag_distribution_uses_simple_knn(self, mock_index, dummy_embedding):
        """When tag_distribution is None, should make one query without tag filter."""
        with patch("rag.index.elastic_helper.client") as mock_client:
            mock_client.search = AsyncMock(return_value=_make_es_response([
                _make_es_hit("doc-1", "any-tag"),
                _make_es_hit("doc-2", "any-tag"),
            ]))

            docs = await search_documents(
                index=mock_index,
                vector_embedding=dummy_embedding,
                top_k=5,
                minimum_similarity=0.2,
                tag_distribution=None,
            )

        assert mock_client.search.call_count == 1
        body = mock_client.search.call_args.kwargs["body"]
        # Simple kNN — no bool/must wrapper, no filter
        assert "knn" in body["query"]
        assert "filter" not in body["query"]["knn"]
        assert len(docs) == 2
