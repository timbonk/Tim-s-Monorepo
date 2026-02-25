"""
Shared configuration for agent extended fields.

This file has ZERO dependencies so it can be safely symlinked from jobs/git_sync.
IMPORTANT: Keep this file dependency-free (no imports, no Django, no external libs).

jobs/git_sync/shared_constants.py symlinks to this file as the single source of truth.
"""

# Extended agent configuration fields - optional JSON configs on the Agent model.
# These are exported to agent.yaml and imported back to the database.
#
# NOTE: Some advanced fields are commented out (restricted to internal use).
# These will be enabled in a future PR when ready for general availability.
AGENT_EXTENDED_CONFIG_FIELDS = (
    "rag_config",
    # "mcp_config",  # TODO: Enable when MCP support is GA
    "identity_config",
    "welcome_message_config",
    "inactivity_config",
    "repeat_session_config",
    "guardrails",
    "client_side_tool_calls",
    "min_delay_after_user",
    "min_delay_after_agent",
    "initial_speaker",
    "human_transfer_config",
    "close_ticket_config",
    "initialization_schema",
    "output_schema",
    "llm_reasoning_schema",
    "use_sandbox_executor",
    # "recording_config",  # TODO: Enable when recording features are GA
    "session_analysis_config",
    # "computer_use",  # TODO: Enable when computer use is GA (internal only for now)
    "max_tool_calls",
)
