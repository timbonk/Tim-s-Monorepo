"""
Session Analysis Constants

Centralized skip logic and constants for session analysis.
Previously scattered across chat_metrics_manager.py.
"""


# Organizations to skip session analysis for
# Previously defined in chat_metrics_manager.py as BLOCKED_ORG_IDS
BLOCKED_ORG_IDS: list[str] = []

# Prefix for test harness sessions (Litmus)
# Sessions with this prefix are skipped from session analysis
LITMUS_SESSION_PREFIX = "litmus_"

