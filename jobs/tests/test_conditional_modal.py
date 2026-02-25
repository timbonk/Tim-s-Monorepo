"""
Tests for the conditional_modal decorator's HTTP session cleanup behavior.

Verifies that HTTPClientManager sessions are properly cleaned up after
each Modal function execution, both on success and on failure.
"""

import asyncio
from unittest.mock import MagicMock

import pytest
import pytest_asyncio
from shared.utils.http_client import HTTPClientManager

from utils.conditional_modal import LocalFunctionCall, conditional_modal


@pytest_asyncio.fixture(autouse=True)
async def reset_http_manager():
    """Ensure clean state before and after each test."""
    await HTTPClientManager.reset()
    yield
    await HTTPClientManager.reset()


@pytest.fixture
def mock_modal_app():
    """Create a mock Modal app for testing."""
    return MagicMock()


@pytest.fixture
def set_local_env(monkeypatch):
    """Set ENV=local so decorator runs functions directly."""
    monkeypatch.setenv("ENV", "local")


class TestConditionalModalCleanup:
    """Tests for HTTP session cleanup in the conditional_modal decorator."""

    async def test_cleanup_on_successful_execution(self, mock_modal_app, set_local_env):
        """Verify sessions are cleaned up after successful function execution."""
        @conditional_modal(mock_modal_app)
        async def my_job():
            # Create a session during job execution
            session = await HTTPClientManager.get_session("job_session")
            assert session is not None
            assert not session.closed
            return "success"

        # Verify clean state before
        assert len(HTTPClientManager._sessions) == 0

        # Run the decorated function
        result = await my_job()

        assert result == "success"
        # Sessions should be cleaned up after execution
        assert len(HTTPClientManager._sessions) == 0

    async def test_cleanup_on_exception(self, mock_modal_app, set_local_env):
        """Verify sessions are cleaned up even when function raises an exception."""
        @conditional_modal(mock_modal_app)
        async def failing_job():
            # Create a session before failing
            session = await HTTPClientManager.get_session("failing_session")
            assert session is not None
            raise ValueError("Job failed!")

        # Verify clean state before
        assert len(HTTPClientManager._sessions) == 0

        # Run the decorated function - should raise but still clean up
        with pytest.raises(ValueError, match="Job failed!"):
            await failing_job()

        # Sessions should still be cleaned up despite the exception
        assert len(HTTPClientManager._sessions) == 0

    async def test_multiple_sessions_cleaned_up(self, mock_modal_app, set_local_env):
        """Verify all named sessions are cleaned up after execution."""
        session_names = ["session_a", "session_b", "session_c"]

        @conditional_modal(mock_modal_app)
        async def multi_session_job():
            for name in session_names:
                session = await HTTPClientManager.get_session(name)
                assert session is not None
                assert not session.closed
            return len(session_names)

        result = await multi_session_job()

        assert result == 3
        # All sessions should be cleaned up
        for name in session_names:
            assert not HTTPClientManager.is_initialized(name)
        assert len(HTTPClientManager._sessions) == 0

    async def test_cleanup_preserves_return_value(self, mock_modal_app, set_local_env):
        """Verify the decorated function's return value is preserved."""
        expected_result = {"data": [1, 2, 3], "status": "complete"}

        @conditional_modal(mock_modal_app)
        async def job_with_return():
            await HTTPClientManager.get_session()
            return expected_result

        result = await job_with_return()

        assert result == expected_result
        assert len(HTTPClientManager._sessions) == 0

    async def test_decorator_with_all_parameters(self, mock_modal_app, set_local_env):
        """Verify decorator works with all optional parameters."""
        @conditional_modal(
            mock_modal_app,
            image=MagicMock(),
            secrets=[MagicMock()],
            timeout=3600,
            schedule=None,
            proxy=None
        )
        async def configured_job():
            session = await HTTPClientManager.get_session()
            assert session is not None
            return "configured"

        result = await configured_job()

        assert result == "configured"
        assert len(HTTPClientManager._sessions) == 0


class TestConditionalModalNonLocalEnv:
    """Tests for conditional_modal behavior in non-local environments."""

    async def test_wraps_with_modal_function_in_prod(self, mock_modal_app, monkeypatch):
        """Verify decorator wraps function with Modal in non-local env."""
        # Clear ENV to simulate production
        monkeypatch.delenv("ENV", raising=False)

        # Track if Modal's app.function was called
        mock_modal_function = MagicMock()
        mock_modal_app.function.return_value = lambda f: f
        mock_modal_app.function.return_value = mock_modal_function

        @conditional_modal(mock_modal_app, timeout=1800)
        async def prod_job():
            return "prod"

        # In non-local env, app.function should have been called
        mock_modal_app.function.assert_called_once_with(
            image=None,
            secrets=None,
            timeout=1800,
            schedule=None,
            proxy=None
        )


class TestLocalModalFunctionAPI:
    """Tests for LocalModalFunction's Modal-compatible .remote() and .spawn() methods."""

    async def test_remote_executes_function(self, mock_modal_app, set_local_env):
        """Verify .remote() executes the function and returns result."""
        @conditional_modal(mock_modal_app)
        async def my_job(x, y):
            return x + y

        # Call via .remote() like Modal code would
        result = await my_job.remote(2, 3)

        assert result == 5

    async def test_remote_cleans_up_sessions(self, mock_modal_app, set_local_env):
        """Verify .remote() cleans up HTTP sessions after execution."""
        @conditional_modal(mock_modal_app)
        async def job_with_session():
            session = await HTTPClientManager.get_session("remote_session")
            assert session is not None
            return "done"

        assert len(HTTPClientManager._sessions) == 0

        result = await job_with_session.remote()

        assert result == "done"
        assert len(HTTPClientManager._sessions) == 0

    async def test_remote_propagates_exceptions(self, mock_modal_app, set_local_env):
        """Verify .remote() propagates exceptions and still cleans up."""
        @conditional_modal(mock_modal_app)
        async def failing_job():
            await HTTPClientManager.get_session("fail_session")
            raise RuntimeError("Remote failed!")

        with pytest.raises(RuntimeError, match="Remote failed!"):
            await failing_job.remote()

        # Sessions should still be cleaned up
        assert len(HTTPClientManager._sessions) == 0

    async def test_spawn_returns_function_call_with_object_id(self, mock_modal_app, set_local_env):
        """Verify .spawn() returns a LocalFunctionCall with object_id."""
        @conditional_modal(mock_modal_app)
        async def spawned_job():
            return "spawned"

        call = spawned_job.spawn()

        assert isinstance(call, LocalFunctionCall)
        assert call.object_id.startswith("local-")
        # Wait for the task to complete
        await asyncio.sleep(0.1)

    async def test_spawn_executes_function_in_background(self, mock_modal_app, set_local_env):
        """Verify .spawn() actually executes the function."""
        results = []

        @conditional_modal(mock_modal_app)
        async def background_job(value):
            results.append(value)
            return value

        call = background_job.spawn("test_value")

        # Wait for the background task to complete
        await asyncio.sleep(0.1)

        assert "test_value" in results
        assert call.object_id.startswith("local-")

    async def test_spawn_cleans_up_sessions(self, mock_modal_app, set_local_env):
        """Verify .spawn() cleans up HTTP sessions after execution."""
        @conditional_modal(mock_modal_app)
        async def job_with_session():
            await HTTPClientManager.get_session("spawn_session")
            return "done"

        assert len(HTTPClientManager._sessions) == 0

        job_with_session.spawn()

        # Wait for the background task to complete
        await asyncio.sleep(0.1)

        assert len(HTTPClientManager._sessions) == 0

    async def test_multiple_spawns_get_unique_ids(self, mock_modal_app, set_local_env):
        """Verify each .spawn() call gets a unique object_id."""
        @conditional_modal(mock_modal_app)
        async def simple_job():
            return "done"

        call1 = simple_job.spawn()
        call2 = simple_job.spawn()
        call3 = simple_job.spawn()

        # All should have unique IDs
        ids = {call1.object_id, call2.object_id, call3.object_id}
        assert len(ids) == 3

        # Wait for tasks to complete
        await asyncio.sleep(0.1)

    async def test_local_function_preserves_metadata(self, mock_modal_app, set_local_env):
        """Verify LocalModalFunction preserves function name and docstring."""
        @conditional_modal(mock_modal_app)
        async def documented_job():
            """This is my docstring."""
            return "done"

        assert documented_job.__name__ == "documented_job"
        assert documented_job.__doc__ == "This is my docstring."

    async def test_direct_call_still_works(self, mock_modal_app, set_local_env):
        """Verify direct function call (not .remote()) still works."""
        @conditional_modal(mock_modal_app)
        async def direct_job():
            return "direct"

        # Direct call should work
        result = await direct_job()

        assert result == "direct"
