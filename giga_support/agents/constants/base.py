from agents.types.policy_types import PolicyContradiction

EMPTY_CONTRADICTIONS = PolicyContradiction(
    contradictions=[],
    confusion_rating=0,
    notes=""
)

# Test suite runs older than this (in minutes) while RUNNING/NOT_STARTED are treated as timed out
TEST_SUITE_RUN_STALE_MINUTES = 25

# Default max tool calls per turn for different agent types
DEFAULT_MAX_TOOL_CALLS_CHAT = 3
DEFAULT_MAX_TOOL_CALLS_VOICE = 2

# Internal agents (Atlas, Copilot) max tool calls
INTERNAL_AGENT_MAX_TOOLS = 30

