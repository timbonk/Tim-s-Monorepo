"""Generic caching utilities used by the Agents service.

This module currently exposes TTL (time-to-live) constants that represent how
long different kinds of data should remain valid in Redis.  These values are
derived from operational knowledge of how frequently each entity changes in
production.  They can be tuned at runtime via environment variables or
configuration management if necessary.

A generic ``@cacheable`` decorator that provides read-through caching will be
added here in the next step so that every network wrapper can opt into caching
with a single line of code.
"""

from collections.abc import Awaitable, Callable
from functools import wraps
from typing import Any

# Reuse baseline Redis client across decorators to avoid connection churn.
from clients.redis_client import RedisClient

# ---------------------------------------------------------------------------
# TTL constants (seconds)
# ---------------------------------------------------------------------------

# Agent templates and runtime config rarely change more than a few times per
# hour, so a ten-minute cache window strikes a balance between freshness and
# reduced backend load.
AGENT_DETAILS_TTL = 60 * 10  # 10 minutes

# Webhook destination configuration is even less volatile.
WEBHOOK_CONFIG_TTL = 60 * 10  # 10 minutes

# Telephony trunk SIDs are long-lived; updating them typically requires ops
# intervention.
SIP_TRUNK_TTL = 60 * 30  # 30 minutes

# End-user memories can change within the same chat or voice session, so we
# keep a short TTL.
MEMORIES_TTL = 60 * 2  # 2 minutes

# IP allow-lists almost never change. One hour is conservative.
WHITELISTED_IPS_TTL = 60 * 60  # 1 hour

# Slack route resolution (team/channel -> agent + bot credentials) changes rarely.
# Align TTL with agent details for consistency.
SLACK_ROUTE_TTL = 60 * 10  # 10 minutes

# Twilio SMS config changes rarely. One hour is conservative.
TWILIO_SMS_CONFIG_TTL = 60 * 60  # 1 hour

# Team secrets can be rotated at any time, so short TTL is appropriate.
# Matches MEMORIES_TTL for data that can change mid-session.
TEAM_SECRETS_TTL = 60 * 2  # 2 minutes

# ---------------------------------------------------------------------------
# Key prefix constants
# ---------------------------------------------------------------------------

AGENT_DETAILS_PREFIX = "agent_details:"
WEBHOOK_CONFIG_PREFIX = "webhook_config:"
SIP_TRUNK_PREFIX = "sip_trunk:"
MEMORIES_PREFIX = "memories:"
WHITELISTED_IPS_PREFIX = "whitelisted_ips:"
SLACK_ROUTE_PREFIX = "slack_route:"
TWILIO_SMS_CONFIG_PREFIX = "twilio_sms_config:"
TEAM_SECRETS_PREFIX = "team_secrets:"

# ---------------------------------------------------------------------------
# Decorator for read-through caching
# ---------------------------------------------------------------------------

_REDIS_CLIENT: RedisClient | None = None


def _get_redis_client() -> RedisClient:
    global _REDIS_CLIENT
    if _REDIS_CLIENT is None:
        _REDIS_CLIENT = RedisClient()
    return _REDIS_CLIENT


def cacheable(
    key_builder: Callable[..., str],
    ttl: int,
    *,
    raise_on_error: bool = True,
    default_value: Any | None = None,
    backup_only: bool = False,
):
    """Decorator that adds Redis read-through caching to a classmethod.

    The decorated method *must* be a ``classmethod`` of a class that exposes an
    ``is_local`` boolean flag.  (No explicit ``redis_client`` attribute is required.)

    Args:
        key_builder: Function that receives the same arguments as the wrapped
            method (except ``cls``) and returns a unique cache key string.
        ttl: Expiry time in seconds for the cached value.
        raise_on_error: If ``True`` (default) propagate any exception raised by
            the wrapped method. If ``False`` the exception is swallowed and
            ``default_value`` is returned instead.
        default_value: Value to return when ``raise_on_error`` is ``False`` and
            the wrapped method raises an exception. Ignored otherwise.
        backup_only: If ``True``, skip the primary cache read and always invoke
            the underlying function, but still write the result to cache and a
            long-term backup key. If the function fails, the long-term backup
            (if any) will be used as a fallback. This is useful for scenarios
            where you want per-call freshness while retaining cache-as-backup.
    """

    def decorator(func: Callable[..., Awaitable[Any]]):
        @wraps(func)
        async def wrapper(cls, *args, **kwargs):  # type: ignore[override]
            # Bypass caching in local/dev setups so developers always see fresh
            # data without needing to flush Redis.
            if getattr(cls, "is_local", False):
                return await func(cls, *args, **kwargs)

            key = key_builder(*args, **kwargs)

            # If key is falsy (None or empty string), skip caching entirely.
            if not key:
                return await func(cls, *args, **kwargs)

            return await _get_redis_client().get_or_fetch(
                key=key,
                ttl=ttl,
                fetcher=lambda: func(cls, *args, **kwargs),
                raise_on_error=raise_on_error,
                default_value=default_value,
                skip_read=backup_only,
            )

        return wrapper

    return decorator
