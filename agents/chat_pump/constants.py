# Pump configuration
POLL_TIMEOUT = 5  # seconds to poll for work before giving up
MAX_RUNTIME = 540  # 9 minutes - leave buffer before Modal timeout
LLM_TIMEOUT = 90  # max seconds for LLM call
MAX_LLM_ATTEMPTS = 3
MAX_BACKOFF_SECONDS = 2
BASE_BACKOFF_SECONDS = .5

# Heartbeat configuration
SESSION_HEARTBEAT_INTERVAL = 15  # seconds between session lock refreshes
WATCHDOG_HEARTBEAT_INTERVAL = 30  # seconds between watchdog lock refreshes

# Watchdog configuration
SCAN_INTERVAL = 30 # Scan interval in seconds
DEFAULT_MAX_RUNTIME_SECONDS = 23 * 60 * 60  # Default max runtime: 23 hours [82800 seconds] (gives 1 hour buffer before Modal's 24h timeout)
