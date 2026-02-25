"""
Tests for HTTP session lifecycle management.

Verifies that HTTPClientManager sessions are properly cleaned up when the
FastAPI app shuts down through the lifespan context manager.
"""

import pytest
import pytest_asyncio
from asgi_lifespan import LifespanManager
from httpx import ASGITransport, AsyncClient
from shared.utils.http_client import HTTPClientManager


@pytest_asyncio.fixture(autouse=True)
async def reset_http_manager():
    """Ensure clean state before and after each test."""
    await HTTPClientManager.reset()
    yield
    await HTTPClientManager.reset()


class TestEndToEndLifecycle:
    """End-to-end tests using asgi-lifespan to send real ASGI lifespan events."""

    @pytest.mark.asyncio
    async def test_http_sessions_closed_on_app_shutdown(self):
        """Verify HTTP sessions are cleaned up when app receives shutdown event.

        This is a true end-to-end test that:
        1. Wraps the app with LifespanManager (sends ASGI lifespan.startup)
        2. Makes HTTP requests through the app
        3. Creates HTTP sessions via HTTPClientManager
        4. Exits the context (sends ASGI lifespan.shutdown)
        5. Verifies all sessions were closed by the app's lifespan handler
        """
        from main import app

        # Verify clean state
        assert not HTTPClientManager.is_initialized("default")
        assert len(HTTPClientManager._sessions) == 0

        # LifespanManager sends proper ASGI lifespan events to the app
        async with LifespanManager(app) as manager:
            async with AsyncClient(
                transport=ASGITransport(app=manager.app),
                base_url="http://test"
            ) as client:
                # Create HTTP sessions (simulating real app usage)
                session = await HTTPClientManager.get_session()
                assert session is not None
                assert not session.closed
                assert HTTPClientManager.is_initialized("default")

                named_session = await HTTPClientManager.get_session("test_named")
                assert named_session is not None
                assert not named_session.closed

                # Make requests to verify app is functional
                response = await client.get("/healthz")
                assert response.status_code == 200

        # After LifespanManager exits, it sends lifespan.shutdown to the app,
        # which triggers our cleanup in main.py's lifespan context manager
        assert not HTTPClientManager.is_initialized("default")
        assert not HTTPClientManager.is_initialized("test_named")
        assert len(HTTPClientManager._sessions) == 0

    @pytest.mark.asyncio
    async def test_multiple_sessions_cleaned_up_on_shutdown(self):
        """Verify all named sessions are closed when app shuts down."""
        from main import app

        session_names = ["session_a", "session_b", "session_c"]

        async with LifespanManager(app) as manager:
            async with AsyncClient(
                transport=ASGITransport(app=manager.app),
                base_url="http://test"
            ) as client:
                # Create multiple named sessions
                for name in session_names:
                    session = await HTTPClientManager.get_session(name)
                    assert session is not None
                    assert not session.closed

                # Verify all are initialized
                for name in session_names:
                    assert HTTPClientManager.is_initialized(name)

                await client.get("/healthz")

        # All sessions should be closed after shutdown
        for name in session_names:
            assert not HTTPClientManager.is_initialized(name)
        assert len(HTTPClientManager._sessions) == 0

    @pytest.mark.asyncio
    async def test_app_shutdown_with_no_sessions(self):
        """Verify app shuts down cleanly even with no HTTP sessions created."""
        from main import app

        assert len(HTTPClientManager._sessions) == 0

        async with LifespanManager(app) as manager:
            async with AsyncClient(
                transport=ASGITransport(app=manager.app),
                base_url="http://test"
            ) as client:
                response = await client.get("/healthz")
                assert response.status_code == 200

        # Should still be empty and no errors
        assert len(HTTPClientManager._sessions) == 0


class TestLifespanContextManager:
    """Unit tests that directly test the lifespan context manager."""

    @pytest.mark.asyncio
    async def test_lifespan_closes_sessions(self):
        """Verify the lifespan context manager closes sessions on exit."""
        from main import app, lifespan

        async with lifespan(app):
            session = await HTTPClientManager.get_session()
            assert not session.closed
            assert HTTPClientManager.is_initialized("default")

        # Lifespan __aexit__ should have called close_all()
        assert not HTTPClientManager.is_initialized("default")
        assert len(HTTPClientManager._sessions) == 0
