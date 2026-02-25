"""
Constants for chat queue processing.

Extracted from chat_queue_store.py for cleaner separation of concerns.
"""

# TTL constants (in seconds)
JOB_TTL = 86400  # 24 hours - message payload expiry
ENQUEUED_TTL = JOB_TTL  # enqueue idempotency marker (matches job TTL)
LOCK_TTL = 60  # 60 seconds - processing lock
SENT_TTL = 300  # 5 minutes - blocks duplicate sends
RETRY_TTL = 3600  # 1 hour - retry count expiry (auto-clears after inactivity)
WATCHDOG_LOCK_TTL = 120  # 2 minutes - watchdog lock (refreshed every 30s)

# Retry limits
MAX_WATCHDOG_RETRIES = 3  # Max times watchdog will retry a session before abandoning

# Key names
WATCHDOG_LOCK_KEY = "watchdog:lock"
ORG_REGISTRY_KEY = "orgs:registry"

