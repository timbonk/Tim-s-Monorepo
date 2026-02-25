"""
Tests for the shared Elasticsearch scroll utilities.
"""
from unittest.mock import AsyncMock, MagicMock

import pytest


class TestFetchDocumentsWithScroll:
    """Tests for fetch_documents_with_scroll function."""

    @pytest.mark.asyncio
    async def test_returns_empty_list_on_no_results(self):
        """Should return empty list when no documents found."""
        mock_es_client = MagicMock()
        mock_es_client.client.search = AsyncMock(return_value={
            "_scroll_id": "scroll_123",
            "hits": {"hits": []}
        })
        mock_es_client.client.clear_scroll = AsyncMock()
        
        from elastic.scroll_utils import fetch_documents_with_scroll
        
        result = await fetch_documents_with_scroll(
            es_client=mock_es_client,
            index="test_index",
            query={"query": {"match_all": {}}},
        )
        
        assert result == []
        mock_es_client.client.clear_scroll.assert_called_once()

    @pytest.mark.asyncio
    async def test_returns_documents_with_metadata(self):
        """Should return documents with _index and _id metadata."""
        mock_es_client = MagicMock()
        mock_es_client.client.search = AsyncMock(return_value={
            "_scroll_id": "scroll_123",
            "hits": {
                "hits": [
                    {"_index": "test_index", "_id": "doc1", "_source": {"field": "value1"}},
                    {"_index": "test_index", "_id": "doc2", "_source": {"field": "value2"}},
                ]
            }
        })
        mock_es_client.client.scroll = AsyncMock(return_value={
            "_scroll_id": "scroll_123",
            "hits": {"hits": []}
        })
        mock_es_client.client.clear_scroll = AsyncMock()
        
        from elastic.scroll_utils import fetch_documents_with_scroll
        
        result = await fetch_documents_with_scroll(
            es_client=mock_es_client,
            index="test_index",
            query={"query": {"match_all": {}}},
        )
        
        assert len(result) == 2
        assert result[0]["field"] == "value1"
        assert result[0]["_index"] == "test_index"
        assert result[0]["_id"] == "doc1"
        assert result[1]["field"] == "value2"

    @pytest.mark.asyncio
    async def test_scrolls_through_multiple_batches(self):
        """Should scroll through multiple batches to get all results."""
        mock_es_client = MagicMock()
        
        # First search returns batch 1
        mock_es_client.client.search = AsyncMock(return_value={
            "_scroll_id": "scroll_123",
            "hits": {"hits": [
                {"_index": "idx", "_id": f"doc{i}", "_source": {"id": i}}
                for i in range(3)
            ]}
        })
        
        # Scroll returns batch 2, then empty
        mock_es_client.client.scroll = AsyncMock(side_effect=[
            {"_scroll_id": "scroll_123", "hits": {"hits": [
                {"_index": "idx", "_id": f"doc{i}", "_source": {"id": i}}
                for i in range(3, 5)
            ]}},
            {"_scroll_id": "scroll_123", "hits": {"hits": []}},
        ])
        mock_es_client.client.clear_scroll = AsyncMock()
        
        from elastic.scroll_utils import fetch_documents_with_scroll
        
        result = await fetch_documents_with_scroll(
            es_client=mock_es_client,
            index="test_index",
            query={"query": {"match_all": {}}},
        )
        
        assert len(result) == 5
        assert mock_es_client.client.scroll.call_count == 2

    @pytest.mark.asyncio
    async def test_respects_max_docs_limit(self):
        """Should stop fetching when max_docs is reached."""
        mock_es_client = MagicMock()
        
        # First search returns 10 docs
        mock_es_client.client.search = AsyncMock(return_value={
            "_scroll_id": "scroll_123",
            "hits": {"hits": [
                {"_index": "idx", "_id": f"doc{i}", "_source": {"id": i}}
                for i in range(10)
            ]}
        })
        mock_es_client.client.scroll = AsyncMock()  # Should not be called
        mock_es_client.client.clear_scroll = AsyncMock()
        
        from elastic.scroll_utils import fetch_documents_with_scroll
        
        result = await fetch_documents_with_scroll(
            es_client=mock_es_client,
            index="test_index",
            query={"query": {"match_all": {}}},
            max_docs=5,
        )
        
        assert len(result) == 5
        # Should not scroll since we already have enough
        mock_es_client.client.scroll.assert_not_called()

    @pytest.mark.asyncio
    async def test_fetches_all_when_max_docs_is_none(self):
        """Should fetch all documents when max_docs is None."""
        mock_es_client = MagicMock()
        
        # Return 1000 docs across 2 batches
        batch1 = [{"_index": "idx", "_id": f"doc{i}", "_source": {"id": i}} for i in range(500)]
        batch2 = [{"_index": "idx", "_id": f"doc{i}", "_source": {"id": i}} for i in range(500, 1000)]
        
        mock_es_client.client.search = AsyncMock(return_value={
            "_scroll_id": "scroll_123",
            "hits": {"hits": batch1}
        })
        mock_es_client.client.scroll = AsyncMock(side_effect=[
            {"_scroll_id": "scroll_123", "hits": {"hits": batch2}},
            {"_scroll_id": "scroll_123", "hits": {"hits": []}},
        ])
        mock_es_client.client.clear_scroll = AsyncMock()
        
        from elastic.scroll_utils import fetch_documents_with_scroll
        
        result = await fetch_documents_with_scroll(
            es_client=mock_es_client,
            index="test_index",
            query={"query": {"match_all": {}}},
            max_docs=None,  # Fetch all
        )
        
        assert len(result) == 1000

    @pytest.mark.asyncio
    async def test_uses_custom_batch_size(self):
        """Should use custom batch_size in search."""
        mock_es_client = MagicMock()
        mock_es_client.client.search = AsyncMock(return_value={
            "_scroll_id": "scroll_123",
            "hits": {"hits": []}
        })
        mock_es_client.client.clear_scroll = AsyncMock()
        
        from elastic.scroll_utils import fetch_documents_with_scroll
        
        await fetch_documents_with_scroll(
            es_client=mock_es_client,
            index="test_index",
            query={"query": {"match_all": {}}},
            batch_size=100,
        )
        
        call_kwargs = mock_es_client.client.search.call_args.kwargs
        assert call_kwargs["body"]["size"] == 100

    @pytest.mark.asyncio
    async def test_uses_custom_scroll_timeout(self):
        """Should use custom scroll_timeout."""
        mock_es_client = MagicMock()
        mock_es_client.client.search = AsyncMock(return_value={
            "_scroll_id": "scroll_123",
            "hits": {"hits": []}
        })
        mock_es_client.client.clear_scroll = AsyncMock()
        
        from elastic.scroll_utils import fetch_documents_with_scroll
        
        await fetch_documents_with_scroll(
            es_client=mock_es_client,
            index="test_index",
            query={"query": {"match_all": {}}},
            scroll_timeout="10m",
        )
        
        call_kwargs = mock_es_client.client.search.call_args.kwargs
        assert call_kwargs["scroll"] == "10m"

    @pytest.mark.asyncio
    async def test_uses_source_fields_filter(self):
        """Should filter _source fields when specified."""
        mock_es_client = MagicMock()
        mock_es_client.client.search = AsyncMock(return_value={
            "_scroll_id": "scroll_123",
            "hits": {"hits": []}
        })
        mock_es_client.client.clear_scroll = AsyncMock()
        
        from elastic.scroll_utils import fetch_documents_with_scroll
        
        await fetch_documents_with_scroll(
            es_client=mock_es_client,
            index="test_index",
            query={"query": {"match_all": {}}},
            source_fields=["id", "name"],
        )
        
        call_kwargs = mock_es_client.client.search.call_args.kwargs
        assert call_kwargs["body"]["_source"] == ["id", "name"]

    @pytest.mark.asyncio
    async def test_clears_scroll_on_success(self):
        """Should clear scroll context after successful fetch."""
        mock_es_client = MagicMock()
        mock_es_client.client.search = AsyncMock(return_value={
            "_scroll_id": "scroll_abc",
            "hits": {"hits": []}
        })
        mock_es_client.client.clear_scroll = AsyncMock()
        
        from elastic.scroll_utils import fetch_documents_with_scroll
        
        await fetch_documents_with_scroll(
            es_client=mock_es_client,
            index="test_index",
            query={"query": {"match_all": {}}},
        )
        
        mock_es_client.client.clear_scroll.assert_called_once_with(scroll_id="scroll_abc")

    @pytest.mark.asyncio
    async def test_clears_scroll_on_error(self):
        """Should clear scroll context even on error."""
        mock_es_client = MagicMock()
        mock_es_client.client.search = AsyncMock(return_value={
            "_scroll_id": "scroll_error",
            "hits": {"hits": [{"_index": "idx", "_id": "1", "_source": {"id": 1}}]}
        })
        mock_es_client.client.scroll = AsyncMock(side_effect=Exception("Scroll failed"))
        mock_es_client.client.clear_scroll = AsyncMock()
        
        from elastic.scroll_utils import fetch_documents_with_scroll
        
        with pytest.raises(Exception, match="Scroll failed"):
            await fetch_documents_with_scroll(
                es_client=mock_es_client,
                index="test_index",
                query={"query": {"match_all": {}}},
            )
        
        # Should still attempt to clear scroll
        mock_es_client.client.clear_scroll.assert_called_once_with(scroll_id="scroll_error")

    @pytest.mark.asyncio
    async def test_raises_on_search_error(self):
        """Should raise exception on search error."""
        mock_es_client = MagicMock()
        mock_es_client.client.search = AsyncMock(side_effect=Exception("Search failed"))
        
        from elastic.scroll_utils import fetch_documents_with_scroll
        
        with pytest.raises(Exception, match="Search failed"):
            await fetch_documents_with_scroll(
                es_client=mock_es_client,
                index="test_index",
                query={"query": {"match_all": {}}},
            )

