"""
Local phone number allocator using Redis rings for fallback when Giga Support is unavailable.
Implements round-robin allocation with opportunistic seeding.
"""


from redis.exceptions import RedisError

from clients.redis_client import RedisClient
from logger import GlobalLogger


class LocalNumberAllocator:
    """
    Manages local phone number rings in Redis as a fallback for Giga Support.
    Uses Redis lists with RPOPLPUSH for atomic round-robin rotation.
    """

    # Key prefixes
    PHONE_RING_PREFIX = "phone_ring:"

    def __init__(self, redis_client: RedisClient):
        """Initialize with Redis client."""
        self.redis_client = redis_client
        self.client = self.redis_client.client

    @staticmethod
    def _build_ring_key(org_id: str, agent_id: str | None = None, agent_template_id: str | None = None) -> str:
        """Build the Redis key for a phone number ring scoped by org and agent.

        Agent targeting is required - org-level rings are not supported.
        """
        scope = ":" + (agent_id or agent_template_id)
        return f"{LocalNumberAllocator.PHONE_RING_PREFIX}{{{org_id}}}{scope}"

    async def update_ring(self, org_id: str, phone_numbers: list[str], *, agent_id: str | None = None, agent_template_id: str | None = None) -> int:
        """
        Update the ring with multiple phone numbers.

        Args:
            org_id: Organization ID
            phone_numbers: List of phone numbers to add

        Returns:
            Number of phone numbers successfully added
        """
        if not phone_numbers:
            return 0

        if not agent_id and not agent_template_id:
            raise ValueError("agent_id or agent_template_id is required for seeding the ring")

        ring_key = self._build_ring_key(org_id, agent_id=agent_id, agent_template_id=agent_template_id)
        # We get the ring from right to left so have to revert it
        phone_numbers = list(reversed(phone_numbers))
        phone_number = phone_numbers[0]
        temp_key = f"tmp:{ring_key}:{phone_number}"
        try:
            # Overwrite the ring by creating a temp list, then renaming it atomically
            await self.client.rpush(temp_key, *phone_numbers)
            await self.client.rename(temp_key, ring_key)

            GlobalLogger.info(
                f"Updated ring {ring_key} with {len(phone_numbers)} numbers"
            )
            return len(phone_numbers)

        except RedisError as e:
            GlobalLogger.error(f"Redis error seeding ring: {e}")
        finally:
            # Delete the temp key
            await self.client.delete(temp_key)
        return 0

    async def get_next_number(self, org_id: str, *, agent_id: str | None = None, agent_template_id: str | None = None) -> str | None:
        """
        Get the next phone number from the ring using round-robin rotation.

        Args:
            org_id: Organization ID

        Returns:
            Phone number in E.164 format, or None if ring is empty
        """
        if not agent_id and not agent_template_id:
            raise ValueError("agent_id or agent_template_id is required for getting the next number")

        ring_key = self._build_ring_key(org_id, agent_id=agent_id, agent_template_id=agent_template_id)

        try:
            number = await self.client.rpoplpush(ring_key, ring_key)

            if number:
                GlobalLogger.info(f"Allocated {number} from ring {ring_key}")
                return number

            GlobalLogger.warning(f"No numbers available in ring {ring_key}")
            return None

        except RedisError as e:
            GlobalLogger.error(f"Redis error getting next number: {e}")
        return None
