import pytest
import pytest_asyncio

from clients.redis_client import RedisClient


class DummyStore:
    """Simple in-memory stand-in for redis.asyncio.Redis."""

    def __init__(self):
        self.store: dict[str, str] = {}
        self.calls = 0  # helper counter used by tests

    # Minimal subset of Redis API used by RedisClient.get_or_fetch
    async def get(self, key: str):
        return self.store.get(key)

    async def set(self, key: str, value: str, ex: int | None = None, nx: bool = False):
        if nx and key in self.store:
            return False
        self.store[key] = value
        return True

    async def expire(self, key: str, ttl: int):
        # TTL behaviour not needed for logic under test
        pass


@pytest_asyncio.fixture
async def redis_client_instance():
    """RedisClient wired to DummyStore instead of real Redis connection."""
    client = object.__new__(RedisClient)  # bypass __init__ to avoid real network
    client.client = DummyStore()
    return client


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_or_fetch_hit_and_miss(redis_client_instance):
    store = redis_client_instance.client

    async def fetcher():
        store.calls += 1
        return {"val": 42}

    key = "test:key"
    ttl = 5

    # First call – cache miss triggers fetcher
    result1 = await redis_client_instance.get_or_fetch(key, ttl, fetcher)
    assert result1 == {"val": 42}
    assert store.calls == 1

    # Second call – should hit cache, no additional fetch
    result2 = await redis_client_instance.get_or_fetch(key, ttl, fetcher)
    assert result2 == {"val": 42}
    assert store.calls == 1  # unchanged


@pytest.mark.asyncio
async def test_get_or_fetch_backup_fallback(redis_client_instance):
    store = redis_client_instance.client

    async def fetcher():
        return {"v": 2}

    key = "bk"
    await redis_client_instance.get_or_fetch(key, 1, fetcher)
    # simulate primary eviction
    del store.store[key]

    async def boom():
        raise RuntimeError

    result = await redis_client_instance.get_or_fetch(key, 1, boom, raise_on_error=False)
    assert result == {"v": 2}


@pytest.mark.asyncio
async def test_get_or_fetch_raise_on_error(redis_client_instance):
    async def boom():
        raise RuntimeError("fail")

    with pytest.raises(RuntimeError):
        await redis_client_instance.get_or_fetch("k", 5, boom, raise_on_error=True)


@pytest.mark.asyncio
async def test_get_or_fetch_default_value(redis_client_instance):
    default_val = {"fallback": True}

    async def boom():
        raise RuntimeError("fail")

    result = await redis_client_instance.get_or_fetch(
        "k2", 5, boom, raise_on_error=False, default_value=default_val
    )
    assert result is default_val
