from __future__ import annotations

import os

from redis.asyncio import Redis
from shared.utils.vault import get_secret

from logger import GlobalLogger


def _is_cluster_enabled() -> bool:
    value = os.environ.get("TRANSLATION_REDIS_USE_CLUSTER", "false").strip().lower()
    return value not in {"0", "false", "no"}


def _is_ssl_enabled() -> bool:
    value = os.environ.get("TRANSLATION_REDIS_USE_SSL", "true").strip().lower()
    return value not in {"0", "false", "no"}


def _get_redis_value(name: str) -> str:
    """Allow explicit env overrides for tests; otherwise fall back to secrets manager."""
    if name in os.environ:
        return os.environ[name]
    return get_secret(name)


def create_translation_redis_client():
    """Create a Redis client for translation state/queues.

    Uses existing US_EAST credentials in this codebase.
    """
    host = _get_redis_value("REDIS_ENDPOINT_US_EAST")
    port = int(_get_redis_value("REDIS_PORT_US_EAST"))
    password = _get_redis_value("REDIS_PRIMARY_KEY_US_EAST") or None
    use_ssl = _is_ssl_enabled()

    if _is_cluster_enabled():
        try:
            from redis.asyncio.cluster import RedisCluster
        except Exception as exc:  # pragma: no cover - defensive import guard
            raise RuntimeError(
                "Redis cluster mode is enabled but RedisCluster client is unavailable"
            ) from exc

        GlobalLogger.info(
            "Translation Redis client initialized in cluster mode",
            extra={"redis_ssl_enabled": use_ssl},
        )
        return RedisCluster(
            host=host,
            port=port,
            password=password,
            ssl=use_ssl,
            decode_responses=False,
            socket_timeout=10,
            socket_connect_timeout=30,
        )

    GlobalLogger.warning(
        "Translation Redis cluster mode disabled, using standalone Redis client",
        extra={"redis_ssl_enabled": use_ssl},
    )
    return Redis(
        host=host,
        port=port,
        password=password,
        ssl=use_ssl,
        decode_responses=False,
        socket_timeout=10,
        socket_connect_timeout=30,
    )
