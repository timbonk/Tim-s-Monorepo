"""
Tests for HTTP session lifecycle management in giga_support.

Verifies that HTTPClientManager sessions are properly cleaned up when the
app shuts down, for both WSGI (production) and ASGI deployments.
"""

import asyncio
import sys
from unittest.mock import MagicMock

import pytest
import pytest_asyncio
from asgi_lifespan import LifespanManager

from shared.utils.http_client import HTTPClientManager


@pytest_asyncio.fixture(autouse=True)
async def reset_http_manager():
    """Ensure clean state before and after each test."""
    await HTTPClientManager.reset()
    yield
    await HTTPClientManager.reset()


@pytest.fixture
def mock_chat_for_asgi():
    """Mock the chat module to allow importing giga_support.asgi.

    The asgi.py module imports 'from chat import routing' at module level,
    which may not be available in the test environment. This fixture provides
    a mock that allows asgi.py to be imported successfully.
    """
    # Store original state
    original_modules = {}
    for mod in ['chat', 'chat.routing', 'giga_support.asgi']:
        original_modules[mod] = sys.modules.get(mod)

    # Create and install mock
    mock_routing = MagicMock()
    mock_routing.websocket_urlpatterns = []
    mock_chat = MagicMock()
    mock_chat.routing = mock_routing

    sys.modules['chat'] = mock_chat
    sys.modules['chat.routing'] = mock_routing

    # Clear cached asgi module to force reimport with mock
    if 'giga_support.asgi' in sys.modules:
        del sys.modules['giga_support.asgi']

    yield

    # Restore original state
    for mod, original in original_modules.items():
        if original is not None:
            sys.modules[mod] = original
        elif mod in sys.modules:
            del sys.modules[mod]


class TestWSGILifecycle:
    """Tests for WSGI cleanup via atexit handler.

    In production, giga_support runs as WSGI (gunicorn). The wsgi.py module
    registers an atexit handler that calls HTTPClientManager.close_all()
    when the process exits.
    """

    async def test_wsgi_cleanup_function_closes_sessions(self):
        """Verify the cleanup pattern used in wsgi.py works correctly.

        wsgi.py registers: atexit.register(lambda: asyncio.run(HTTPClientManager.close_all()))
        This test verifies that calling asyncio.run(close_all()) properly cleans up sessions.
        """
        # Create sessions
        session1 = await HTTPClientManager.get_session("wsgi_test_1")
        session2 = await HTTPClientManager.get_session("wsgi_test_2")

        assert not session1.closed
        assert not session2.closed
        assert HTTPClientManager.is_initialized("wsgi_test_1")
        assert HTTPClientManager.is_initialized("wsgi_test_2")

        # Simulate what the atexit handler does (but we're already in async context,
        # so just call close_all directly)
        await HTTPClientManager.close_all()

        # Verify cleanup
        assert not HTTPClientManager.is_initialized("wsgi_test_1")
        assert not HTTPClientManager.is_initialized("wsgi_test_2")
        assert len(HTTPClientManager._sessions) == 0

    def test_wsgi_module_can_be_imported(self):
        """Verify wsgi.py can be imported without errors.

        Importing wsgi.py triggers atexit.register() for cleanup.
        We can't easily inspect registered handlers in Python 3, but we can
        verify the module loads correctly and the application is created.
        """
        from giga_support.wsgi import application

        # Verify the WSGI application was created
        assert application is not None
        assert callable(application)

    def test_wsgi_cleanup_with_sync_wrapper(self):
        """Test the exact cleanup pattern from wsgi.py works from sync context.

        wsgi.py uses: asyncio.run(HTTPClientManager.close_all())
        This test verifies that pattern works correctly when called from
        a synchronous context (as atexit handlers are).
        """
        # Create a session using asyncio.run (simulating sync context)
        session = asyncio.run(HTTPClientManager.get_session("sync_cleanup_test"))
        assert not session.closed
        assert HTTPClientManager.is_initialized("sync_cleanup_test")

        # Define and run the cleanup function exactly as wsgi.py does
        def sync_cleanup():
            asyncio.run(HTTPClientManager.close_all())

        sync_cleanup()

        # Verify cleanup
        assert not HTTPClientManager.is_initialized("sync_cleanup_test")
        assert len(HTTPClientManager._sessions) == 0


class TestASGILifespanManagerPattern:
    """Tests for the ASGI LifespanManager pattern.

    These tests verify that the LifespanManager middleware pattern (as defined
    in asgi.py) properly handles ASGI lifespan events and cleans up HTTP sessions.

    Note: We define the LifespanManager locally here rather than importing from
    asgi.py because asgi.py has dependencies (chat.routing) that aren't available
    in the test environment. The pattern tested here matches asgi.py exactly.
    """

    def _create_lifespan_manager(self):
        """Create a LifespanManager matching the pattern in asgi.py."""
        class TestLifespanManager:
            """ASGI middleware that handles lifespan protocol for proper cleanup."""

            def __init__(self, app):
                self.app = app

            async def __call__(self, scope, receive, send):
                if scope["type"] == "lifespan":
                    while True:
                        message = await receive()
                        if message["type"] == "lifespan.startup":
                            await send({"type": "lifespan.startup.complete"})
                        elif message["type"] == "lifespan.shutdown":
                            await HTTPClientManager.close_all()
                            await send({"type": "lifespan.shutdown.complete"})
                            return
                else:
                    await self.app(scope, receive, send)

        return TestLifespanManager

    async def test_lifespan_manager_closes_sessions_on_shutdown(self):
        """Verify LifespanManager calls HTTPClientManager.close_all() on shutdown.

        This test creates a minimal ASGI app wrapped with the LifespanManager
        pattern used in asgi.py, then verifies sessions are cleaned up.
        """
        TestLifespanManager = self._create_lifespan_manager()

        # Create a minimal ASGI app for testing
        async def minimal_app(scope, receive, send):
            if scope["type"] == "http":
                await send({
                    "type": "http.response.start",
                    "status": 200,
                    "headers": [[b"content-type", b"text/plain"]],
                })
                await send({
                    "type": "http.response.body",
                    "body": b"OK",
                })

        # Wrap with the LifespanManager
        app = TestLifespanManager(minimal_app)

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
        # triggering cleanup in our LifespanManager middleware
        assert not HTTPClientManager.is_initialized("default")
        assert not HTTPClientManager.is_initialized("test_named")
        assert len(HTTPClientManager._sessions) == 0

    async def test_multiple_sessions_cleaned_up_on_shutdown(self):
        """Verify all named sessions are closed when app shuts down."""
        TestLifespanManager = self._create_lifespan_manager()

        async def minimal_app(scope, receive, send):
            pass

        app = TestLifespanManager(minimal_app)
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
        TestLifespanManager = self._create_lifespan_manager()

        async def minimal_app(scope, receive, send):
            pass

        app = TestLifespanManager(minimal_app)

        assert len(HTTPClientManager._sessions) == 0

        async with LifespanManager(app):
            # Don't create any sessions - just verify startup/shutdown works
            pass

        # Should still be empty and no errors
        assert len(HTTPClientManager._sessions) == 0


@pytest.mark.django_db
class TestFullASGIAppLifecycle:
    """End-to-end tests using the full Django ASGI application.

    These tests verify the complete integration including Django's
    request handling through the ASGI interface. Uses mock_chat_for_asgi
    fixture to handle the chat.routing dependency.
    """

    async def test_full_asgi_app_cleans_up_sessions(self, mock_chat_for_asgi):
        """Verify the full ASGI application cleans up sessions on shutdown.

        This is the most comprehensive test - it imports the actual production
        ASGI application and verifies that HTTP sessions are cleaned up when
        the app receives the lifespan.shutdown event.
        """
        from httpx import ASGITransport, AsyncClient

        from giga_support.asgi import application

        # Verify clean state
        assert len(HTTPClientManager._sessions) == 0

        async with LifespanManager(application) as manager:
            async with AsyncClient(
                transport=ASGITransport(app=manager.app),
                base_url="http://testserver"  # Django's standard test hostname
            ) as client:
                # Create sessions during app lifetime
                session = await HTTPClientManager.get_session()
                assert session is not None
                assert not session.closed

                named_session = await HTTPClientManager.get_session("test_named")
                assert named_session is not None
                assert not named_session.closed

                # Make a request to verify the app is functional
                response = await client.get("/health")
                assert response.status_code == 200

        # Sessions should be cleaned up after shutdown
        assert not HTTPClientManager.is_initialized("default")
        assert not HTTPClientManager.is_initialized("test_named")
        assert len(HTTPClientManager._sessions) == 0

    async def test_full_asgi_app_multiple_sessions(self, mock_chat_for_asgi):
        """Verify multiple sessions are cleaned up with the full ASGI app."""
        from giga_support.asgi import application

        session_names = ["full_test_a", "full_test_b", "full_test_c"]

        async with LifespanManager(application):
            for name in session_names:
                session = await HTTPClientManager.get_session(name)
                assert session is not None
                assert not session.closed
                assert HTTPClientManager.is_initialized(name)

        # All sessions should be closed after shutdown
        for name in session_names:
            assert not HTTPClientManager.is_initialized(name)
        assert len(HTTPClientManager._sessions) == 0
