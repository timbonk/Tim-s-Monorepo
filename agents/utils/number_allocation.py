"""
High-level orchestration for allocating a rolling phone number with graceful fallbacks.

Order of attempts:
1) Local Redis ring (LMOVE)
2) Giga Support rolling number
3) Bulk seed ring from Giga Support list (with lock)
4) Final fallback to the ring if no number was returned from GS
"""

from __future__ import annotations

import asyncio
import random

from clients.giga_support_client import GigaSupportClient
from clients.redis_client import RedisClient
from logger import GlobalLogger
from utils.local_number_allocator import LocalNumberAllocator

# Background task management for fire-and-forget operations
_background_tasks: set[asyncio.Task] = set()


def fire_and_forget(coro) -> asyncio.Task:
    """Execute a coroutine in the background without blocking the caller."""
    task = asyncio.create_task(coro)
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)  # auto cleanup
    return task


async def allocate_number(
    org_id: str,
    redis_client: RedisClient,
    *,
    agent_id: str | None = None,
    agent_template_id: str | None = None,
) -> str | None:
    """
    Allocate a phone number for the given org using GS + Redis + Vault fallback.

    Args:
        org_id: Organization ID
        redis_client: Redis client
        agent_id: Agent ID (required if agent_template_id not provided)
        agent_template_id: Agent template ID (required if agent_id not provided)

    Returns:
        E.164 phone number or None

    Raises:
        ValueError: If neither agent_id nor agent_template_id is provided
    """
    if not agent_id and not agent_template_id:
        raise ValueError("agent_id or agent_template_id is required for rolling number allocation")

    allocator = LocalNumberAllocator(redis_client)

    numbers = []
    rolling_number = None
    try:
        # Try Giga Support rolling numbers for the specified agent.
        numbers = await GigaSupportClient.get_rolling_phone_number(
            org_id=org_id,
            agent_id=agent_id,
            agent_template_id=agent_template_id,
        )
        if numbers:
            rolling_number = numbers[0]
            # Store the numbers in Redis
            # Rotate the numbers: move the first element to the last position
            if len(numbers) > 1:
                remaining_numbers = numbers[1:]
                random.shuffle(remaining_numbers)
                numbers = [*remaining_numbers, rolling_number]
            fire_and_forget(
                allocator.update_ring(
                    org_id, numbers, agent_id=agent_id, agent_template_id=agent_template_id
                )
            )
    except Exception as e:
        GlobalLogger.warning(f"allocate_number: GS rolling failed/timeout: {e}")
        if rolling_number is None:
            # Try local ring
            rolling_number = await allocator.get_next_number(
                org_id, agent_id=agent_id, agent_template_id=agent_template_id
            )

    return rolling_number
