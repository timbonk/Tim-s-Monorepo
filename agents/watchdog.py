"""
Event loop watchdog to detect blocking synchronous calls.

This module provides a simple asyncio task that monitors the health of the
event loop by checking if scheduled tasks are delayed. If the event loop
is blocked by synchronous operations (e.g., boto3 calls, time.sleep, etc.),
this watchdog will detect and log the blocking duration.
"""

import asyncio
import time

from logger import GlobalLogger


async def event_loop_watchdog(threshold_seconds: float = 2.0):
    """
    Monitors event loop health by checking if a 1-second sleep
    actually takes much longer (indicating blocking).

    This task runs continuously and sleeps for 1 second in each iteration.
    If the sleep takes significantly longer than 1 second, it means the
    event loop was blocked by a synchronous operation.

    Args:
        threshold_seconds: Log warning if sleep takes longer than this (default: 2s)

    Example logs:
        INFO: Event loop watchdog started (threshold: 2.0s)
        ERROR: Event loop blocked for 26.5s (watchdog tick took 27.5s instead of ~1s)
    """
    GlobalLogger.info(
        f"Event loop watchdog started (threshold: {threshold_seconds}s)"
    )

    while True:
        start_time = time.time()

        try:
            # This should take ~1 second
            await asyncio.sleep(1.0)

            elapsed = time.time() - start_time

            # If it took much longer, something blocked the event loop
            if elapsed > threshold_seconds:
                blocked_duration = elapsed - 1.0

                GlobalLogger.error(
                    f"Event loop blocked for {blocked_duration:.2f}s "
                    f"(watchdog tick took {elapsed:.2f}s instead of ~1s)"
                )

        except asyncio.CancelledError:
            GlobalLogger.info("Event loop watchdog stopped")
            raise
        except Exception as e:
            GlobalLogger.error(f"Watchdog error: {e}")
            # Continue running even if there's an error
            await asyncio.sleep(1)
