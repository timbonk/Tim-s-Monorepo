import json
import os
import socket
import traceback
from collections.abc import Awaitable, Callable
from enum import StrEnum
from typing import Any

from redis.asyncio import Redis
from redis.asyncio.retry import Retry
from redis.backoff import ExponentialBackoff
from redis.exceptions import BusyLoadingError, ConnectionError
from shared.utils.vault import get_secret

from logger import GlobalLogger


class RedisRegions(StrEnum):
    US_EAST = "us-east-1"
    INDIA = "india"

CONNECTION_DETAILS_EXPIRATION = 60 * 60 * 1 #1 hour

class RedisClient:
    """A Redis client for caching agent details with automatic retries and error handling."""

    # prefix constants
    CHAT_CONNECTION_PREFIX = "chat:connection:"
    # Key to cache webhook configs
    CALL_INITIALIZATION_VALUES_PREFIX = "call:initialization:"
    # Prefix to prevent duplicate outbound voice calls for the same org within a short window
    IDEMPOTENCY_PREFIX = "voice:idempotency:"
    # Prefix for tracking active voice calls (for realtime SMS/MMS context)
    ACTIVE_CALL_PREFIX = "call:active:"
    # Backup key suffix and TTL (~6 months)
    LONG_TERM_SUFFIX = ":backup"
    LONG_TERM_TTL = 60 * 60 * 24 * 30 * 6  # 6 months

    def __init__(self, region: RedisRegions = RedisRegions.US_EAST):
        retry = Retry(ExponentialBackoff(), 3)
        redis_suffix = "_US_EAST" if region == RedisRegions.US_EAST else ""
        ssl_enabled = os.getenv(f"REDIS_SSL{redis_suffix}", "true").lower() in {"1", "true", "yes"}
        password = get_secret(f"REDIS_PRIMARY_KEY{redis_suffix}") or None
        self.client = Redis(
            host=get_secret(f"REDIS_ENDPOINT{redis_suffix}"),
            port=int(get_secret(f"REDIS_PORT{redis_suffix}")),
            password=password,
            decode_responses=True,
            ssl=ssl_enabled,
            socket_timeout=10,
            socket_connect_timeout=10,
            retry=retry,
            retry_on_error=[BusyLoadingError, ConnectionError, socket.timeout],
            retry_on_timeout=True,
        )

    async def hset(self, key: str, field: str, value: str) -> None:
        """Set a hash field to a value.

        Args:
            key: Hash key
            field: Field name
            value: String value to store
        """
        await self.client.hset(key, field, str(value))

    async def hget(self, key: str, field: str) -> str | None:
        """Get the value of a hash field.

        Args:
            key: Hash key
            field: Field name

        Returns:
            The value as a string if found, None otherwise
        """
        return await self.client.hget(key, field)

    @staticmethod
    def _build_key(prefix: str, identifier: str) -> str:
        """Build a Redis key with the given prefix and identifier."""
        return f"{prefix}{identifier}"

    async def store_chat_session(
        self,
        client_id: str,
        connection_data: dict[str, Any],
        auth_token: str | None = None
    ) -> None:
        """Store all chat session data in a single hash."""
        session_key = RedisClient._build_key(RedisClient.CHAT_CONNECTION_PREFIX, client_id)

        # Store connection data and auth token in a single hash
        data = {
            "connection": json.dumps(connection_data),
            "auth_token": auth_token
        }
        await self.client.hset(session_key, mapping=data)
        await self.client.expire(session_key, CONNECTION_DETAILS_EXPIRATION)

    async def get_chat_session(self, client_id: str) -> dict[str, Any]:
        """Retrieve all chat session data."""
        session_key = RedisClient._build_key(RedisClient.CHAT_CONNECTION_PREFIX, client_id)
        data = await self.client.hgetall(session_key)

        if not data:
            return None

        return {
            "connection": json.loads(data["connection"]) if data.get("connection") else None,
            "auth_token": data.get("auth_token")
        }

    async def delete_chat_session(self, client_id: str) -> None:
        """Delete all chat session data."""
        session_key = RedisClient._build_key(RedisClient.CHAT_CONNECTION_PREFIX, client_id)
        await self.client.delete(session_key)

    async def store_call_initialization_values(
        self,
        from_number: str,
        initialization_values: dict[str, Any],
        org_id: str
    ) -> None:
        """Store call initialization values in Redis with a 1 hour expiration."""
        key = RedisClient._build_key(RedisClient.CALL_INITIALIZATION_VALUES_PREFIX, f"{from_number}:{org_id}")
        await self.client.set(key, json.dumps(initialization_values), ex=3600)

    async def get_call_initialization_values(
        self,
        from_number: str | None,
        to_number: str | None,
        org_id: str
    ) -> dict[str, Any]:
        """Get call initialization values from Redis."""
        # Return empty dict if both numbers are None
        if from_number is None and to_number is None:
            return {}

        # Try from_number first if it's not None
        if from_number is not None:
            key = RedisClient._build_key(RedisClient.CALL_INITIALIZATION_VALUES_PREFIX, f"{from_number}:{org_id}")
            data = await self.client.get(key)
            if data:
                return json.loads(data)

        # if no data - check initialization values for to_number too (if it's not None)
        if to_number is not None:
            key = RedisClient._build_key(RedisClient.CALL_INITIALIZATION_VALUES_PREFIX, f"{to_number}:{org_id}")
            data = await self.client.get(key)
            if data:
                # we are using rolling phone number method - pop data from redis
                await self.client.delete(key)
                return json.loads(data)

        return {}

    # ---------------------------------------------------------------------------
    # Voice idempotency helpers
    # ---------------------------------------------------------------------------

    async def set_idempotency_key(
        self,
        org_id: str,
        idempotency_key: str,
        ttl_seconds: int = 300,
    ) -> bool:
        """Attempt to reserve an idempotency key.

        The operation is atomic (SET NX) so only the first caller will succeed.

        Args:
            org_id: Organisation identifier (helps namespacing keys)
            idempotency_key: The opaque key supplied by the caller
            ttl_seconds: How long the key lives in Redis. Defaults to 5 minutes.

        Returns:
            True if the key was successfully inserted (i.e. this is the first
            time we've seen it). False if the key already exists.
        """

        redis_key = RedisClient._build_key(
            RedisClient.IDEMPOTENCY_PREFIX, f"{org_id}:{idempotency_key}"
        )

        # The Redis `set` command returns True/False when `nx=True` is passed.
        try:
            return bool(
                await self.client.set(
                    redis_key,
                    "1",  # value is irrelevant – presence of the key is enough
                    ex=ttl_seconds,
                    nx=True,
                )
            )
        except Exception:
            # If Redis is unavailable we fall back to allowing the call. Caller
            # might retry and create duplicates, but we prefer availability.
            return True

    # ---------------------------------------------------------------------------
    # Active call tracking helpers (for realtime SMS/MMS context)
    # ---------------------------------------------------------------------------

    async def set_active_call(
        self,
        org_id: str,
        customer_e164: str,
        call_metadata: dict[str, Any],
        ttl_seconds: int = 7200,
    ) -> None:
        """Store active call metadata for SMS/MMS context routing.

        Args:
            org_id: Organization identifier
            customer_e164: Customer phone number in E.164 format
            call_metadata: Dict containing room, ai_agent_phone_number, started_at
            ttl_seconds: Time to live in seconds. Defaults to 2 hours (7200s).
        """
        redis_key = RedisClient._build_key(
            RedisClient.ACTIVE_CALL_PREFIX, f"{org_id}:{customer_e164}"
        )

        try:
            await self.client.set(redis_key, json.dumps(call_metadata), ex=ttl_seconds)
        except Exception as e:
            GlobalLogger.error(
                f"Failed to set active call mapping: org_id={org_id}, "
                f"customer={customer_e164}, error={e!s}"
            )

    async def get_active_call(
        self,
        org_id: str,
        customer_e164: str
    ) -> dict[str, Any] | None:
        """Retrieve active call metadata if a call is in progress.

        Args:
            org_id: Organization identifier
            customer_e164: Customer phone number in E.164 format

        Returns:
            Dict with call metadata if active call exists, None otherwise
        """
        redis_key = RedisClient._build_key(
            RedisClient.ACTIVE_CALL_PREFIX, f"{org_id}:{customer_e164}"
        )

        try:
            data = await self.client.get(redis_key)
            if data:
                return json.loads(data)
            return None
        except Exception as e:
            GlobalLogger.error(
                f"Failed to get active call mapping: org_id={org_id}, "
                f"customer={customer_e164}, error={e!s}"
            )
            return None

    async def delete_active_call(
        self,
        org_id: str,
        customer_e164: str
    ) -> None:
        """Remove active call mapping when call ends.

        Args:
            org_id: Organization identifier
            customer_e164: Customer phone number in E.164 format
        """
        redis_key = RedisClient._build_key(
            RedisClient.ACTIVE_CALL_PREFIX, f"{org_id}:{customer_e164}"
        )

        try:
            await self.client.delete(redis_key)
        except Exception as e:
            GlobalLogger.error(
                f"Failed to delete active call mapping: org_id={org_id}, "
                f"customer={customer_e164}, error={e!s}"
            )

    async def store_customer_specific_kv(
        self,
        org_id: str,
        key: str,
        value: str,
        expiry_seconds: int = 3600 # 1 hour seems fair for default
    ) -> None:
        """Store a key-value pair for a customer."""
        key = RedisClient._build_key(org_id, key)
        await self.client.set(key, value, ex=expiry_seconds)

    async def get_customer_specific_kv(
        self,
        org_id: str,
        key: str
    ) -> str | None:
        """Get a key-value pair for a customer."""
        try:
            key = RedisClient._build_key(org_id, key)
            return await self.client.get(key)
        except Exception as e:
            GlobalLogger.error(
                f"Failed to get customer specific key-value pair: org_id={org_id}, "
                f"key={key}, error={e!s}, traceback={traceback.format_exc()}"
            )
            return None

    # ---------------------------------------------------------------------------
    # Generic helper for read-through caching
    # ---------------------------------------------------------------------------

    async def get_or_fetch(
        self,
        key: str,
        ttl: int,
        fetcher: Callable[[], Awaitable[Any]],
        *,
        raise_on_error: bool = True,
        default_value: Any | None = None,
        use_backup: bool = True,
        skip_read: bool = False,
    ) -> Any:
        """Read-through cache helper.

        Args:
            key: Redis key.
            ttl: Expiry in seconds for freshly fetched values.
            fetcher: Async function that returns the value when cache misses.

        Returns:
            The cached or freshly fetched value.
        """
        # 1. Attempt cache lookup first, unless explicitly skipped.
        if not skip_read:
            try:
                cached = await self.client.get(key)
                if cached is not None:
                    try:
                        return json.loads(cached)
                    except Exception:
                        # Value wasn't JSON – return raw string
                        return cached
            except Exception:
                # Redis might be unavailable – fall back to network fetch.
                pass

        # 2. Cache miss – call the network fetcher.
        try:
            value = await fetcher()
        except Exception as fetch_exc:
            GlobalLogger.error(
                f"get_or_fetch fetcher raised error: key={key}, error={fetch_exc!s}, traceback={traceback.format_exc()}"
            )
            # Attempt backup key if enabled
            if use_backup:
                try:
                    backup_data = await self.client.get(f"{key}{RedisClient.LONG_TERM_SUFFIX}")
                    if backup_data is not None:
                        try:
                            return json.loads(backup_data)
                        except Exception:
                            return backup_data
                except Exception:
                    pass

            if raise_on_error:
                raise fetch_exc
            return default_value

        # 3. Write-through to cache (best effort).
        try:
            def _default(o):
                # Fallback JSON encoder for pydantic or dataclass objects.
                if hasattr(o, "model_dump"):
                    return o.model_dump()
                if hasattr(o, "__dict__"):
                    return o.__dict__
                return str(o)

            await self.client.set(key, json.dumps(value, default=_default), ex=ttl)
            if use_backup:
                await self.client.set(
                    f"{key}{RedisClient.LONG_TERM_SUFFIX}",
                    json.dumps(value, default=_default),
                    ex=RedisClient.LONG_TERM_TTL,
                )
        except Exception:
            # Ignore cache write errors
            pass

        return value
