"""
Redis-backed coordination helper for stateless chat sessions.

Provides lightweight per-conversation locking and response caching across
channels (API, WhatsApp, email, etc.).
"""


from communication_manager.redis_utils import create_redis_client

# 5 minutes in seconds for lock TTL
DEFAULT_LOCK_TTL_SECONDS = 5 * 60
# 5 minutes response cache TTL
RESPONSE_CACHE_TTL_SECONDS = 5 * 60


class SessionCoordinationStore:
    """Lightweight Redis helper for chat session coordination."""

    def __init__(
        self,
        *,
        lock_ttl_seconds: int = DEFAULT_LOCK_TTL_SECONDS,
    ):
        self.lock_ttl_seconds = lock_ttl_seconds
        self.client = create_redis_client(socket_timeout=5)

    @staticmethod
    def _lock_key(org_id: str, channel: str, external_conversation_id: str) -> str:
        return f"chat:{channel}:{{{org_id}}}:lock:{external_conversation_id}"

    @staticmethod
    def _response_cache_key(
        org_id: str, channel: str, external_conversation_id: str, message_id: str
    ) -> str:
        return f"chat:{channel}:{{{org_id}}}:response:{external_conversation_id}:{message_id}"

    async def acquire_lock(
        self, org_id: str, channel: str, external_conversation_id: str
    ) -> bool:
        """
        Attempt to acquire the per-conversation lock.

        Returns True if acquired, False if another worker holds the lock.
        """
        lock_key = self._lock_key(org_id, channel, external_conversation_id)
        result: bool | None = await self.client.set(
            lock_key, "1", ex=self.lock_ttl_seconds, nx=True
        )
        return result is True

    async def release_lock(
        self, org_id: str, channel: str, external_conversation_id: str
    ) -> None:
        """Release the per-conversation lock (best-effort)."""
        lock_key = self._lock_key(org_id, channel, external_conversation_id)
        await self.client.delete(lock_key)

    async def get_cached_response(
        self,
        org_id: str,
        channel: str,
        external_conversation_id: str,
        message_id: str,
    ) -> str | None:
        """Return the cached response JSON string, or None if not cached."""
        key = self._response_cache_key(org_id, channel, external_conversation_id, message_id)
        return await self.client.get(key)

    async def cache_response(
        self,
        org_id: str,
        channel: str,
        external_conversation_id: str,
        message_id: str,
        response_json: str,
    ) -> None:
        """Cache the response JSON string with a TTL."""
        key = self._response_cache_key(org_id, channel, external_conversation_id, message_id)
        await self.client.set(key, response_json, ex=RESPONSE_CACHE_TTL_SECONDS)
