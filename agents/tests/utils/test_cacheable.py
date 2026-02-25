import pytest
import pytest_asyncio

from utils.cache import cacheable


class FakeRedisClient:
    def __init__(self):
        # simple in-memory kv store
        self.store = {}
        self.calls = 0

    async def get_or_fetch(
        self, *, key, ttl, fetcher, raise_on_error=True, default_value=None, skip_read=False
    ):
        if key in self.store:
            return self.store[key]
        try:
            value = await fetcher()
        except Exception:
            if raise_on_error:
                raise
            return default_value
        self.store[key] = value
        return value


@pytest_asyncio.fixture()
async def patched_cache(monkeypatch):
    from utils import cache as cache_module

    fake = FakeRedisClient()
    monkeypatch.setattr(cache_module, "_REDIS_CLIENT", fake)
    return fake


class DummyService:
    is_local = False


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_cache_hit_and_miss(patched_cache):
    call_counter = {"count": 0}

    @classmethod
    @cacheable(lambda x: f"foo:{x}", ttl=10)
    async def fetch(cls, x):
        call_counter["count"] += 1
        return {"value": x}

    DummyService.fetch = fetch  # attach dynamically

    # First call – cache miss triggers fetcher
    result1 = await DummyService.fetch(1)
    assert result1 == {"value": 1}
    assert call_counter["count"] == 1

    # Second call – should hit cache, no additional fetch
    result2 = await DummyService.fetch(1)
    assert result2 == {"value": 1}
    assert call_counter["count"] == 1  # unchanged


@pytest.mark.asyncio
async def test_raise_on_error_true(patched_cache):
    @classmethod
    @cacheable(lambda _: "err", ttl=10, raise_on_error=True)
    async def bad(cls, _):
        raise RuntimeError("boom")

    DummyService.bad = bad
    with pytest.raises(RuntimeError):
        await DummyService.bad(0)


@pytest.mark.asyncio
async def test_default_on_error(patched_cache):
    default = {"fallback": True}

    @classmethod
    @cacheable(lambda _: "err2", ttl=10, raise_on_error=False, default_value=default)
    async def bad2(cls, _):
        raise RuntimeError("boom")

    DummyService.bad2 = bad2
    result = await DummyService.bad2(0)
    assert result is default


@pytest.mark.asyncio
async def test_falsy_key_skips_cache(patched_cache):
    call_counter = {"c": 0}

    @classmethod
    @cacheable(lambda flag: None if not flag else f"key:{flag}", ttl=10)
    async def func(cls, flag):
        call_counter["c"] += 1
        return flag

    DummyService.func = func

    # flag False → key None → cache bypass, fetch called each time
    await DummyService.func(False)
    await DummyService.func(False)
    assert call_counter["c"] == 2

    # flag True → caching works
    await DummyService.func(True)
    await DummyService.func(True)
    assert call_counter["c"] == 3  # only one extra call for True flag
