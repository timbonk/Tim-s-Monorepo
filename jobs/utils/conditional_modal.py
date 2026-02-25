import asyncio
import os
import uuid
from functools import wraps

from shared.utils.http_client import HTTPClientManager


class LocalFunctionCall:
    """Mock FunctionCall for local execution, mimicking Modal's FunctionCall."""

    def __init__(self, task: asyncio.Task):
        self.object_id = f"local-{uuid.uuid4()}"
        self._task = task

    def get(self, timeout: float = None):
        """Get the result of the function call (blocking)."""
        return asyncio.get_event_loop().run_until_complete(
            asyncio.wait_for(self._task, timeout=timeout)
        )


class LocalModalFunction:
    """
    Wrapper that provides Modal-like .remote() and .spawn() methods for local execution.

    This allows code that calls function.remote() or function.spawn() to work
    in local/preview environments without modification.
    """

    def __init__(self, func, cleanup_func):
        self._func = func
        self._cleanup_func = cleanup_func
        # Preserve function metadata
        self.__name__ = func.__name__
        self.__doc__ = func.__doc__
        self.__wrapped__ = func

    def __call__(self, *args, **kwargs):
        """Direct call - same as Modal function direct invocation."""
        return self._cleanup_func(*args, **kwargs)

    async def remote(self, *args, **kwargs):
        """Execute the function directly, mimicking Modal's .remote() method."""
        return await self._cleanup_func(*args, **kwargs)

    def spawn(self, *args, **kwargs):
        """
        Spawn the function as a background task, mimicking Modal's .spawn() method.

        Returns a LocalFunctionCall with an object_id for tracking.
        Note: In local mode, this runs as an asyncio task, not in a separate container.
        """
        task = asyncio.create_task(self._cleanup_func(*args, **kwargs))
        return LocalFunctionCall(task)


def conditional_modal(
    app,
    image=None,
    secrets=None,
    timeout=None,
    schedule=None,
    proxy=None
):
    """
    Decorator for Modal functions that handles environment-based execution
    and automatic HTTP session cleanup.

    In non-local environments, wraps the function as a Modal function.
    In local/preview environments, wraps with a LocalModalFunction that provides
    .remote() and .spawn() methods for API compatibility.

    All async functions are automatically wrapped to clean up HTTP sessions
    on exit (similar to FastAPI's lifespan pattern).
    """
    def decorator(f):
        @wraps(f)
        async def with_cleanup(*args, **kwargs):
            try:
                return await f(*args, **kwargs)
            finally:
                await HTTPClientManager.close_all()

        if os.environ.get('ENV') != 'local' and os.environ.get('ENV') != 'preview':
            return app.function(
                image=image,
                secrets=secrets,
                timeout=timeout,
                schedule=schedule,
                proxy=proxy
            )(with_cleanup)

        # Local/preview: return a wrapper with Modal-compatible .remote()/.spawn()
        return LocalModalFunction(f, with_cleanup)
    return decorator
