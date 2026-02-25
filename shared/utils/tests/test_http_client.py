"""
Tests for utils/http_client.py
"""


import pytest
import pytest_asyncio


from shared.utils.http_client import HTTPClientManager


@pytest_asyncio.fixture(autouse=True)
async def reset_manager():
    """Reset HTTPClientManager state before and after each test."""
    await HTTPClientManager.reset()
    yield
    await HTTPClientManager.reset()


class TestGetSession:
    @pytest.mark.asyncio
    async def test_creates_session_on_first_call(self):
        assert not HTTPClientManager.is_initialized()
        session = await HTTPClientManager.get_session()
        assert session is not None
        assert HTTPClientManager.is_initialized()

    @pytest.mark.asyncio
    async def test_returns_same_session_on_subsequent_calls(self):
        session1 = await HTTPClientManager.get_session()
        session2 = await HTTPClientManager.get_session()
        assert session1 is session2

    @pytest.mark.asyncio
    async def test_named_sessions_are_independent(self):
        default_session = await HTTPClientManager.get_session()
        named_session = await HTTPClientManager.get_session("other")

        assert default_session is not named_session
        assert HTTPClientManager.is_initialized("default")
        assert HTTPClientManager.is_initialized("other")

    @pytest.mark.asyncio
    async def test_recreates_session_if_closed(self):
        session1 = await HTTPClientManager.get_session()
        await session1.close()

        session2 = await HTTPClientManager.get_session()
        assert session2 is not session1
        assert not session2.closed


class TestCloseSession:
    @pytest.mark.asyncio
    async def test_closes_and_removes_session(self):
        session = await HTTPClientManager.get_session()
        assert HTTPClientManager.is_initialized()

        await HTTPClientManager.close_session()

        assert not HTTPClientManager.is_initialized()
        assert session.closed

    @pytest.mark.asyncio
    async def test_closes_named_session(self):
        await HTTPClientManager.get_session("foo")
        assert HTTPClientManager.is_initialized("foo")

        await HTTPClientManager.close_session("foo")

        assert not HTTPClientManager.is_initialized("foo")

    @pytest.mark.asyncio
    async def test_noop_if_session_does_not_exist(self):
        await HTTPClientManager.close_session("nonexistent")  # Should not raise


class TestCloseAll:
    @pytest.mark.asyncio
    async def test_closes_all_sessions(self):
        session1 = await HTTPClientManager.get_session("a")
        session2 = await HTTPClientManager.get_session("b")
        session3 = await HTTPClientManager.get_session("c")

        await HTTPClientManager.close_all()

        assert session1.closed
        assert session2.closed
        assert session3.closed
        assert not HTTPClientManager.is_initialized("a")
        assert not HTTPClientManager.is_initialized("b")
        assert not HTTPClientManager.is_initialized("c")

    @pytest.mark.asyncio
    async def test_noop_if_no_sessions(self):
        await HTTPClientManager.close_all()  # Should not raise


class TestIsInitialized:
    @pytest.mark.asyncio
    async def test_false_when_no_session(self):
        assert not HTTPClientManager.is_initialized()

    @pytest.mark.asyncio
    async def test_true_when_session_exists(self):
        await HTTPClientManager.get_session()
        assert HTTPClientManager.is_initialized()

    @pytest.mark.asyncio
    async def test_false_after_session_closed(self):
        session = await HTTPClientManager.get_session()
        await session.close()
        assert not HTTPClientManager.is_initialized()

    @pytest.mark.asyncio
    async def test_checks_correct_name(self):
        await HTTPClientManager.get_session("foo")
        assert not HTTPClientManager.is_initialized("default")
        assert HTTPClientManager.is_initialized("foo")


class TestConfigure:
    @pytest.mark.asyncio
    async def test_preconfigures_session(self):
        from aiohttp import ClientTimeout

        HTTPClientManager.configure("slow", timeout=ClientTimeout(total=120))
        session = await HTTPClientManager.get_session("slow")

        assert session.timeout.total == 120

    @pytest.mark.asyncio
    async def test_kwargs_override_config(self):
        from aiohttp import ClientTimeout

        HTTPClientManager.configure("test", timeout=ClientTimeout(total=10))
        session = await HTTPClientManager.get_session("test", timeout=ClientTimeout(total=99))

        assert session.timeout.total == 99


class TestScopedSession:
    @pytest.mark.asyncio
    async def test_requires_non_default_name(self):
        with pytest.raises(ValueError, match="non-default name"):
            async with HTTPClientManager.scoped_session("default"):
                pass

    @pytest.mark.asyncio
    async def test_creates_and_yields_session(self):
        async with HTTPClientManager.scoped_session("isolated") as session:
            assert session is not None
            assert not session.closed
            assert HTTPClientManager.is_initialized("isolated")

    @pytest.mark.asyncio
    async def test_cleans_up_on_exit(self):
        async with HTTPClientManager.scoped_session("isolated") as session:
            pass

        assert session.closed
        assert not HTTPClientManager.is_initialized("isolated")

    @pytest.mark.asyncio
    async def test_cleans_up_on_exception(self):
        session = None
        with pytest.raises(RuntimeError):
            async with HTTPClientManager.scoped_session("isolated") as s:
                session = s
                raise RuntimeError("test error")

        assert session.closed
        assert not HTTPClientManager.is_initialized("isolated")

    @pytest.mark.asyncio
    async def test_does_not_affect_default_session(self):
        default_session = await HTTPClientManager.get_session()

        async with HTTPClientManager.scoped_session("isolated"):
            pass

        assert HTTPClientManager.is_initialized("default")
        assert not default_session.closed


class TestReset:
    @pytest.mark.asyncio
    async def test_closes_sessions_and_clears_config(self):
        HTTPClientManager.configure("test", timeout=10)
        session = await HTTPClientManager.get_session()

        await HTTPClientManager.reset()

        assert session.closed
        assert not HTTPClientManager.is_initialized()
        assert HTTPClientManager._configs == {}
