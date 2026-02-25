"""
Framework-agnostic HTTP session manager.

Provides singleton aiohttp.ClientSession management with support for:
- Named sessions for different configurations
- Lazy initialization (created on first use)
- Explicit lifecycle control (frameworks call close_all() at shutdown)

Usage:
    # Most code just does this:
    session = await HTTPClientManager.get_session()
    async with session.get("https://api.example.com") as resp:
        data = await resp.json()

    # FastAPI: close_all() in lifespan shutdown
    # Modal jobs: close_all() handled by @conditional_modal decorator

    # For isolated sessions with independent lifecycle:
    async with HTTPClientManager.scoped_session("my_isolated_session") as session:
        ...
"""

from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

import aiohttp


class HTTPClientManager:
    """
    Manages named aiohttp.ClientSession instances.

    Sessions are created lazily on first access and should be closed
    explicitly by the application (via close_all or scoped_session).
    """

    _sessions: dict[str, aiohttp.ClientSession] = {}
    _configs: dict[str, dict[str, Any]] = {}

    @classmethod
    def configure(cls, name: str = "default", **kwargs: Any) -> None:
        """
        Pre-configure a named session before first use.

        Args:
            name: Session name (default: "default")
            **kwargs: Arguments passed to aiohttp.ClientSession()
        """
        cls._configs[name] = kwargs

    @classmethod
    async def get_session(
        cls,
        name: str = "default",
        **kwargs: Any,
    ) -> aiohttp.ClientSession:
        """
        Get or create a named session.

        Args:
            name: Session name (default: "default")
            **kwargs: Override configured settings for this session

        Returns:
            aiohttp.ClientSession instance
        """
        if name not in cls._sessions or cls._sessions[name].closed:
            config = {**cls._configs.get(name, {}), **kwargs}
            cls._sessions[name] = aiohttp.ClientSession(**config)
        return cls._sessions[name]

    @classmethod
    async def close_session(cls, name: str = "default") -> None:
        """
        Close a specific named session.

        Args:
            name: Session name to close
        """
        session = cls._sessions.pop(name, None)
        if session is not None and not session.closed:
            await session.close()

    @classmethod
    async def close_all(cls) -> None:
        """
        Close all sessions.

        Call this from application shutdown hooks (e.g., FastAPI lifespan).
        """
        sessions = list(cls._sessions.items())
        cls._sessions.clear()
        for _name, session in sessions:
            if not session.closed:
                await session.close()

    @classmethod
    def is_initialized(cls, name: str = "default") -> bool:
        """Check if a session exists and is open."""
        return name in cls._sessions and not cls._sessions[name].closed

    @classmethod
    @asynccontextmanager
    async def scoped_session(
        cls,
        name: str,
        **kwargs: Any,
    ) -> AsyncIterator[aiohttp.ClientSession]:
        """
        Context manager that guarantees session cleanup on exit.

        Use this for isolated sessions that need independent lifecycle
        management. Requires an explicit name to avoid conflicting with
        the default session (which is managed by FastAPI lifespan or
        conditional_modal).

        Args:
            name: Session name (required, cannot be "default")
            **kwargs: Arguments passed to aiohttp.ClientSession()

        Yields:
            aiohttp.ClientSession instance
        """
        if name == "default":
            raise ValueError(
                "scoped_session requires a non-default name. "
                "The default session is managed by the application lifecycle."
            )
        session = await cls.get_session(name, **kwargs)
        try:
            yield session
        finally:
            await cls.close_session(name)

    @classmethod
    async def reset(cls) -> None:
        """
        Reset all state (close sessions and clear configs).

        Primarily for testing.
        """
        await cls.close_all()
        cls._configs.clear()
