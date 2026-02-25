"""
Tests for HTTP session lifecycle management in the jobs FastAPI app.

Verifies that HTTPClientManager sessions are properly cleaned up when the
FastAPI app shuts down via the lifespan context manager.
"""

import pytest_asyncio
from asgi_lifespan import LifespanManager
from shared.utils.http_client import HTTPClientManager


@pytest_asyncio.fixture(autouse=True)
async def reset_http_manager():
    """Ensure clean state before and after each test."""
    await HTTPClientManager.reset()
    yield
    await HTTPClientManager.reset()


class TestFastAPILifespanPattern:
    """Tests for the FastAPI lifespan pattern used in jobs/main.py.

    These tests verify that the lifespan context manager properly handles
    startup/shutdown events and cleans up HTTP sessions.

    Note: We define the lifespan locally here rather than importing from
    main.py because main.py has Modal dependencies that require authentication.
    The pattern tested here matches main.py exactly.
    """

    def _create_fastapi_app_with_lifespan(self):
        """Create a FastAPI app with the same lifespan pattern as main.py."""
        from contextlib import asynccontextmanager

        from fastapi import FastAPI

        @asynccontextmanager
        async def lifespan(app: FastAPI):
            """Handle FastAPI lifespan events for proper resource cleanup."""
            yield
            # Cleanup on shutdown
            await HTTPClientManager.close_all()

        return FastAPI(lifespan=lifespan)

    async def test_lifespan_closes_sessions_on_shutdown(self):
        """Verify FastAPI lifespan calls HTTPClientManager.close_all() on shutdown.

        This test creates a FastAPI app with the same lifespan pattern used in
        main.py, then verifies sessions are cleaned up when the app shuts down.
        """
        app = self._create_fastapi_app_with_lifespan()

        # Verify clean state
        assert not HTTPClientManager.is_initialized("default")
        assert len(HTTPClientManager._sessions) == 0

        async with LifespanManager(app):
            # Create HTTP sessions during the app lifetime
            session = await HTTPClientManager.get_session()
            assert session is not None
            assert not session.closed
            assert HTTPClientManager.is_initialized("default")

            named_session = await HTTPClientManager.get_session("test_named")
            assert named_session is not None
            assert not named_session.closed

        # After LifespanManager exits, lifespan.shutdown should have been sent,
        # triggering cleanup in the lifespan context manager
        assert not HTTPClientManager.is_initialized("default")
        assert not HTTPClientManager.is_initialized("test_named")
        assert len(HTTPClientManager._sessions) == 0

    async def test_multiple_sessions_cleaned_up_on_shutdown(self):
        """Verify all named sessions are closed when app shuts down."""
        app = self._create_fastapi_app_with_lifespan()
        session_names = ["session_a", "session_b", "session_c"]

        async with LifespanManager(app):
            # Create multiple named sessions
            for name in session_names:
                session = await HTTPClientManager.get_session(name)
                assert session is not None
                assert not session.closed

            # Verify all are initialized
            for name in session_names:
                assert HTTPClientManager.is_initialized(name)

        # All sessions should be closed after shutdown
        for name in session_names:
            assert not HTTPClientManager.is_initialized(name)
        assert len(HTTPClientManager._sessions) == 0

    async def test_app_shutdown_with_no_sessions(self):
        """Verify app shuts down cleanly even with no HTTP sessions created."""
        app = self._create_fastapi_app_with_lifespan()

        assert len(HTTPClientManager._sessions) == 0

        async with LifespanManager(app):
            # Don't create any sessions - just verify startup/shutdown works
            pass

        # Should still be empty and no errors
        assert len(HTTPClientManager._sessions) == 0


class TestFastAPIEndpointsWithLifespan:
    """Tests that verify HTTP endpoints work correctly with the lifespan pattern."""

    def _create_fastapi_app_with_lifespan(self):
        """Create a FastAPI app with lifespan and a test endpoint."""
        from contextlib import asynccontextmanager

        from fastapi import FastAPI

        @asynccontextmanager
        async def lifespan(app: FastAPI):
            yield
            await HTTPClientManager.close_all()

        app = FastAPI(lifespan=lifespan)

        @app.get("/health")
        async def health():
            return {"status": "ok"}

        @app.get("/create-session")
        async def create_session():
            session = await HTTPClientManager.get_session("endpoint_session")
            return {"session_created": not session.closed}

        return app

    async def test_endpoint_requests_with_session_cleanup(self):
        """Verify endpoints can use HTTPClientManager and cleanup happens on shutdown."""
        from httpx import ASGITransport, AsyncClient

        app = self._create_fastapi_app_with_lifespan()

        assert len(HTTPClientManager._sessions) == 0

        async with LifespanManager(app) as manager:
            async with AsyncClient(
                transport=ASGITransport(app=manager.app),
                base_url="http://testserver"
            ) as client:
                # Make a health check request
                response = await client.get("/health")
                assert response.status_code == 200
                assert response.json() == {"status": "ok"}

                # Make a request that creates a session
                response = await client.get("/create-session")
                assert response.status_code == 200
                assert response.json() == {"session_created": True}

                # Verify session was created
                assert HTTPClientManager.is_initialized("endpoint_session")

        # Sessions should be cleaned up after shutdown
        assert not HTTPClientManager.is_initialized("endpoint_session")
        assert len(HTTPClientManager._sessions) == 0
