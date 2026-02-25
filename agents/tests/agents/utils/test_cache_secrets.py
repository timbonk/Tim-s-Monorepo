"""Unit tests for team secrets caching behavior."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio

from utils.cache import TEAM_SECRETS_PREFIX, TEAM_SECRETS_TTL


class FakeRedisClient:
    """Fake Redis client for testing cache behavior."""

    def __init__(self):
        self.store = {}
        self.call_count = 0

    async def get_or_fetch(
        self,
        *,
        key,
        ttl,
        fetcher,
        raise_on_error=True,
        default_value=None,
        skip_read=False,
    ):
        """Simulate Redis get_or_fetch with caching."""
        if not skip_read and key in self.store:
            return self.store[key]

        try:
            value = await fetcher()
        except Exception:
            if raise_on_error:
                raise
            return default_value

        self.store[key] = value
        return value

    def clear(self):
        """Clear the cache store."""
        self.store.clear()


@pytest_asyncio.fixture
async def patched_cache(monkeypatch):
    """Patch the Redis client with a fake implementation."""
    from utils import cache as cache_module

    fake = FakeRedisClient()
    monkeypatch.setattr(cache_module, "_REDIS_CLIENT", fake)
    return fake


@pytest.fixture
def mock_http_session():
    """Mock the HTTP session for GigaSupportClient."""
    mock_response = AsyncMock()
    mock_response.status = 200
    mock_response.json = AsyncMock(return_value={"secrets": {"API_KEY": "sk-12345"}})
    mock_response.raise_for_status = MagicMock()

    mock_session = MagicMock()
    mock_session.post = MagicMock(return_value=AsyncMock(__aenter__=AsyncMock(return_value=mock_response), __aexit__=AsyncMock()))

    return mock_session


class TestResolveAllTeamSecretsCaching:
    """Tests for caching behavior of resolve_all_team_secrets."""

    @pytest.mark.asyncio
    async def test_resolve_all_team_secrets_caches_result(self, patched_cache):
        """Second call within TTL uses cached value (verify via call counter)."""
        from clients.giga_support_client import GigaSupportClient

        # Track how many times the actual fetcher is called
        call_count = {"count": 0}

        async def mock_fetcher():
            call_count["count"] += 1
            # Response format must match what the backend returns
            return {"secrets": {"API_KEY": "sk-12345", "DB_PASS": "secret123"}}

        # Patch the actual HTTP call to use our mock fetcher
        with patch.object(GigaSupportClient, "is_local", False):
            with patch(
                "shared.utils.http_client.HTTPClientManager.get_session"
            ) as mock_get_session:
                mock_response = AsyncMock()
                mock_response.status = 200
                mock_response.json = mock_fetcher
                mock_response.raise_for_status = MagicMock()

                mock_session = MagicMock()
                mock_session.post = MagicMock(
                    return_value=AsyncMock(
                        __aenter__=AsyncMock(return_value=mock_response),
                        __aexit__=AsyncMock(),
                    )
                )
                mock_get_session.return_value = mock_session

                # First call - should hit the backend
                result1 = await GigaSupportClient.resolve_all_team_secrets("team-123")
                assert call_count["count"] == 1
                assert result1 == {"API_KEY": "sk-12345", "DB_PASS": "secret123"}

                # Second call - should use cache
                result2 = await GigaSupportClient.resolve_all_team_secrets("team-123")
                assert call_count["count"] == 1  # Still 1, cache hit
                assert result2 == result1

    @pytest.mark.asyncio
    async def test_resolve_all_team_secrets_different_teams_cached_separately(
        self, patched_cache
    ):
        """Different team_ids have separate cache entries."""
        from clients.giga_support_client import GigaSupportClient

        call_count = {"count": 0}

        async def mock_fetcher():
            call_count["count"] += 1
            # Return different secrets based on call count to verify separate caching
            if call_count["count"] == 1:
                return {"secrets": {"API_KEY": "team1-key"}}
            else:
                return {"secrets": {"API_KEY": "team2-key"}}

        with patch.object(GigaSupportClient, "is_local", False):
            with patch(
                "shared.utils.http_client.HTTPClientManager.get_session"
            ) as mock_get_session:
                mock_response = AsyncMock()
                mock_response.status = 200
                mock_response.json = mock_fetcher
                mock_response.raise_for_status = MagicMock()

                mock_session = MagicMock()
                mock_session.post = MagicMock(
                    return_value=AsyncMock(
                        __aenter__=AsyncMock(return_value=mock_response),
                        __aexit__=AsyncMock(),
                    )
                )
                mock_get_session.return_value = mock_session

                # Call for team-1
                result1 = await GigaSupportClient.resolve_all_team_secrets("team-1")
                assert call_count["count"] == 1
                assert result1 == {"API_KEY": "team1-key"}

                # Call for team-2 - should fetch again (different cache key)
                result2 = await GigaSupportClient.resolve_all_team_secrets("team-2")
                assert call_count["count"] == 2
                assert result2 == {"API_KEY": "team2-key"}

                # Call for team-1 again - should use cache
                result3 = await GigaSupportClient.resolve_all_team_secrets("team-1")
                assert call_count["count"] == 2  # Still 2, cache hit for team-1
                assert result3 == {"API_KEY": "team1-key"}

    def test_cache_key_format(self):
        """Cache key follows team_secrets:{team_id}:__all__ pattern."""
        team_id = "team-abc-123"
        expected_key = f"{TEAM_SECRETS_PREFIX}{team_id}:__all__"

        assert expected_key == "team_secrets:team-abc-123:__all__"

    def test_team_secrets_ttl_is_two_minutes(self):
        """Team secrets TTL is set to 2 minutes (120 seconds)."""
        assert TEAM_SECRETS_TTL == 60 * 2  # 2 minutes

    @pytest.mark.asyncio
    async def test_resolve_all_team_secrets_returns_empty_dict_on_404(
        self, patched_cache
    ):
        """When backend returns 404, return empty dict."""
        from clients.giga_support_client import GigaSupportClient

        with patch.object(GigaSupportClient, "is_local", False):
            with patch(
                "shared.utils.http_client.HTTPClientManager.get_session"
            ) as mock_get_session:
                mock_response = AsyncMock()
                mock_response.status = 404

                mock_session = MagicMock()
                mock_session.post = MagicMock(
                    return_value=AsyncMock(
                        __aenter__=AsyncMock(return_value=mock_response),
                        __aexit__=AsyncMock(),
                    )
                )
                mock_get_session.return_value = mock_session

                result = await GigaSupportClient.resolve_all_team_secrets(
                    "nonexistent-team"
                )
                assert result == {}

    @pytest.mark.asyncio
    async def test_resolve_all_team_secrets_bypasses_cache_in_local_mode(self):
        """In local mode (is_local=True), caching is bypassed."""
        from clients.giga_support_client import GigaSupportClient

        call_count = {"count": 0}

        async def mock_fetcher():
            call_count["count"] += 1
            return {"secrets": {"API_KEY": f"key-{call_count['count']}"}}

        with patch.object(GigaSupportClient, "is_local", True):
            with patch(
                "shared.utils.http_client.HTTPClientManager.get_session"
            ) as mock_get_session:
                mock_response = AsyncMock()
                mock_response.status = 200
                mock_response.json = mock_fetcher
                mock_response.raise_for_status = MagicMock()

                mock_session = MagicMock()
                mock_session.post = MagicMock(
                    return_value=AsyncMock(
                        __aenter__=AsyncMock(return_value=mock_response),
                        __aexit__=AsyncMock(),
                    )
                )
                mock_get_session.return_value = mock_session

                # First call
                result1 = await GigaSupportClient.resolve_all_team_secrets("team-123")
                assert call_count["count"] == 1

                # Second call - should NOT use cache in local mode
                result2 = await GigaSupportClient.resolve_all_team_secrets("team-123")
                assert call_count["count"] == 2  # Fetched again

                # Values should be different since we're not caching
                assert result1 == {"API_KEY": "key-1"}
                assert result2 == {"API_KEY": "key-2"}
