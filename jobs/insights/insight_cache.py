"""Utility providing a decorator that caches function inputs/outputs to a JSON file when
running in a local environment (ENV == "local").

Usage:

    from jobs.insights.insight_cache import local_cache

    @local_cache
    async def expensive_call(a: int, b: str) -> dict[str, Any]:
        ...

If ENV is not "local", the decorator is a no-op.
"""

from __future__ import annotations

import functools
import hashlib
import inspect
import json
import os
from pathlib import Path
from typing import Any, Callable, Dict

__all__ = ["local_cache"]

# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

ENV = os.getenv("ENV", "").lower()

_CACHE_ENABLED: bool = ENV == "local"

# The cache file lives next to this module for convenience
_CACHE_FILE_PATH = Path(__file__).with_name("cache.json")

# In-memory cache representation. Keys are SHA-256 hashes, values are the
# return values of cached calls.
_cache: Dict[str, Any] = {}


def _serialize(obj: Any) -> str:
    """Fallback serializer for objects not natively JSON serializable."""
    try:
        # Many pydantic models / dataclasses expose a dict-like representation
        if hasattr(obj, "model_dump"):  # pydantic v2
            return obj.model_dump()
        if hasattr(obj, "dict"):
            return obj.dict()
    except Exception:  # pragma: no cover – best-effort serialisation
        pass
    # Fallback to string representation – ensures JSON dumping never fails
    return str(obj)


def _load_cache_from_disk() -> None:
    global _cache
    if not _CACHE_ENABLED:
        return
    if _CACHE_FILE_PATH.exists():
        try:
            _cache = json.loads(_CACHE_FILE_PATH.read_text())
        except Exception:
            # Corrupted cache – start fresh
            _cache = {}


def _persist_cache() -> None:
    if not _CACHE_ENABLED:
        return
    try:
        with _CACHE_FILE_PATH.open("w") as fh:
            json.dump(_cache, fh, indent=2, default=_serialize, sort_keys=True)
    except Exception:
        # We deliberately swallow persistence errors in local dev – they should
        # never break the runtime behaviour of the wrapped function.
        pass


# Load cache once on import
_load_cache_from_disk()


def _make_cache_key(func: Callable[..., Any], args: tuple[Any, ...], kwargs: dict[str, Any]) -> str:
    """Create a deterministic hash key for the function call."""
    key_data = {
        "func": f"{func.__module__}.{func.__qualname__}",
        "args": args,
        "kwargs": kwargs,
    }
    # We create a stable JSON string of the call signature and hash it – this
    # avoids extremely long keys while preserving uniqueness.
    key_json = json.dumps(key_data, default=_serialize, sort_keys=True)
    return hashlib.sha256(key_json.encode()).hexdigest()


# ---------------------------------------------------------------------------
# Public decorator
# ---------------------------------------------------------------------------

def local_cache(func: Callable[..., Any]) -> Callable[..., Any]:
    """Decorate *func* so that its local invocations are memoised on disk.

    The decorator is *transparent* when not running in a local environment, so
    behaviour in prod/dev remains unchanged.
    """

    if not _CACHE_ENABLED:
        # No-op – simply return the original function.
        return func

    if inspect.iscoroutinefunction(func):

        @functools.wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any):  # type: ignore[override]
            key = _make_cache_key(func, args, kwargs)
            if key in _cache:
                return _cache[key]

            result = await func(*args, **kwargs)
            _cache[key] = result
            _persist_cache()
            return result

        return async_wrapper  # type: ignore[return-value]

    else:

        @functools.wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any):  # type: ignore[override]
            key = _make_cache_key(func, args, kwargs)
            if key in _cache:
                return _cache[key]

            result = func(*args, **kwargs)
            _cache[key] = result
            _persist_cache()
            return result

        return sync_wrapper  # type: ignore[return-value]
