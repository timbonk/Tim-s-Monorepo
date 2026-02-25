"""
Shared Redis connection utilities for communication managers.
"""

import os
import socket

from redis.asyncio import Redis
from redis.asyncio.retry import Retry
from redis.backoff import ExponentialBackoff
from redis.exceptions import BusyLoadingError, ConnectionError
from shared.utils.vault import get_secret

from logger import GlobalLogger

TEN_MINUTES_IN_SECONDS = 60 * 10


def create_redis_client(
    socket_timeout: int = TEN_MINUTES_IN_SECONDS,
) -> Redis:
    """
    Create a Redis client with standard configuration.

    Args:
        channel: Channel name for logging context
        socket_timeout: Socket timeout in seconds

    Returns:
        Configured Redis client instance
    """
    retry = Retry(ExponentialBackoff(), 3)

    # Use US_EAST region
    redis_suffix = "_US_EAST"

    # Get connection parameters from secrets
    host = get_secret(f"REDIS_ENDPOINT{redis_suffix}")
    port = int(get_secret(f"REDIS_PORT{redis_suffix}"))
    password = get_secret(f"REDIS_PRIMARY_KEY{redis_suffix}") or None
    ssl_enabled = os.getenv(f"REDIS_SSL{redis_suffix}", "true").lower() in {"1", "true", "yes"}

    client = Redis(
        host=host,
        port=port,
        password=password,
        decode_responses=True,
        ssl=ssl_enabled,
        socket_timeout=socket_timeout,
        socket_connect_timeout=30,
        max_connections=500,
        socket_keepalive=True,
        retry=retry,
        retry_on_error=[BusyLoadingError, ConnectionError, socket.timeout],
        retry_on_timeout=True,
    )

    GlobalLogger.info(
        "Redis client initialized"
    )
    return client

