"""
Configuration for ticket field filtering in Elasticsearch queries.

This module defines which fields are included when fetching tickets
for different use cases:
- TABLE_VIEW: Minimal fields for fast table loading
- FULL_VIEW: All non-sensitive fields for customer ticket sheets
- GigaML internal: No restriction (fetch everything)

Using explicit includes instead of excludes for better security and clarity.
"""

from typing import List

# =============================================================================
# Common Fields (shared across ticket types)
# =============================================================================

# Base fields from _CommonTicketFields needed for all views
COMMON_BASE_FIELDS: List[str] = [
    "agent_id",
    "agent_template_id",
    "agent_version",
    "created_at",
    "finished_at",
    "duration_seconds",
    "status",
    "reason",
    "sentiments",
    "tags",
    "environment",
    "version",
]

# Session analysis fields for table view (summary info)
# Note: intent is a top-level ticket field, not nested under session_analysis
SESSION_ANALYSIS_TABLE_FIELDS: List[str] = [
    "session_analysis.sentiment",
    "session_analysis.resolution_status",
    "session_analysis.summary",
    "session_analysis.custom_fields",
]

# Additional session analysis fields for full view
SESSION_ANALYSIS_FULL_FIELDS: List[str] = [
    "session_analysis.resolution_reasoning",
    "session_analysis.sentiment_reasoning",
    "session_analysis.transfer_summary",
    "session_analysis.tags",
]

# Safe agent_config fields that can be shown to customers
# Excludes: system_prompt, llm_model, voice configs, preprocessing code, etc.
SAFE_AGENT_CONFIG_FIELDS: List[str] = [
    "agent_config.name",
    "agent_config.id",
    "agent_config.type",
    "agent_config.language",
    "agent_config.timezone",
    "agent_config.description",
    # DWR config (needed for CSAT vs DWR mode display in ticket sheet)
    "agent_config.dwr_config",
]


# =============================================================================
# Voice Ticket Configuration
# =============================================================================

VOICE_TABLE_FIELDS: List[str] = [
    # Primary ID
    "call_id",
    # Experiment tracking
    "experiment_id",
    # Contact info
    "from_number",
    "to_number",
    "is_outbound",
    # Required for model validation
    "call_medium",
    "sentiment_score",
    # Voice-specific session analysis
    "session_analysis.dwr_result",
    "session_analysis.dwr_capture_method",
    # Hallucination fields (severity used by QA selection, result is required by model)
    "hallucination_beta.severity",
    "hallucination_beta.result",
    # Table columns
    "intent",
    "sub_intents",  # Legacy field still used by frontend filters
    "subintent_levels",
    "language",
    "repeat_session",
    "initialization_values",
]

VOICE_FULL_FIELDS: List[str] = [
    # Heavy content fields
    "messages",
    "transcript",
    "recording_url",
    # Tool call logs (used by _match_logs_to_messages to enrich messages)
    "tool_logs",
    "tool_logs_v2",
    # Additional metadata
    "hallucination_beta",
    "human_transcript",
    "linked_call_ids",
    "parent_call_id",
    "dwr",
    "geo_location",
    "error_details",
    "transfer_to",
    "experiment_name",
    "traffic_percentage",
    # Tag fields (displayed in ticket sheet UI)
    "call_tags",
    "sub_intents",
]

# Table view: minimal fields for performance
TABLE_VIEW_VOICE_INCLUDES: List[str] = (
    COMMON_BASE_FIELDS +
    ["agent_config.name"] +  # Only name for table
    SESSION_ANALYSIS_TABLE_FIELDS +
    VOICE_TABLE_FIELDS
)

# Full view for customers: all non-sensitive fields
FULL_VIEW_VOICE_INCLUDES: List[str] = (
    COMMON_BASE_FIELDS +
    SAFE_AGENT_CONFIG_FIELDS +
    SESSION_ANALYSIS_TABLE_FIELDS +
    SESSION_ANALYSIS_FULL_FIELDS +
    VOICE_TABLE_FIELDS +
    VOICE_FULL_FIELDS
)


# =============================================================================
# Chat Ticket Configuration
# =============================================================================

CHAT_TABLE_FIELDS: List[str] = [
    # Primary ID
    "conversation_id",
    # Experiment tracking
    "experiment_id",
    # Hallucination fields (severity used by QA selection, result is required by model)
    "hallucination_beta.severity",
    "hallucination_beta.result",
    # Table columns
    "intent",
    "sub_intents",  # Legacy field still used by frontend filters
    "subintent_levels",
    "ticket_type",
]

CHAT_FULL_FIELDS: List[str] = [
    # Heavy content fields
    "messages",
    "notes",
    # Tool call logs (used by _match_logs_to_messages to enrich messages)
    "tool_logs",
    "tool_logs_v2",
    # Additional metadata
    "hallucination_beta",
    "experiment_name",
    "traffic_percentage",
    # Tag fields (displayed in ticket sheet UI)
    "chat_tags",
]

# Table view: minimal fields for performance
TABLE_VIEW_CHAT_INCLUDES: List[str] = (
    COMMON_BASE_FIELDS +
    ["agent_config.name"] +
    SESSION_ANALYSIS_TABLE_FIELDS +
    CHAT_TABLE_FIELDS
)

# Full view for customers: all non-sensitive fields
FULL_VIEW_CHAT_INCLUDES: List[str] = (
    COMMON_BASE_FIELDS +
    SAFE_AGENT_CONFIG_FIELDS +
    SESSION_ANALYSIS_TABLE_FIELDS +
    SESSION_ANALYSIS_FULL_FIELDS +
    CHAT_TABLE_FIELDS +
    CHAT_FULL_FIELDS
)


# =============================================================================
# Email Ticket Configuration
# =============================================================================

EMAIL_TABLE_FIELDS: List[str] = [
    # Primary ID
    "conversation_id",
    # Email-specific
    "subject",
    "group",
    "ticket_type",
    # Table columns
    "intent",
    "subintent_levels",
]

EMAIL_FULL_FIELDS: List[str] = [
    # Heavy content fields
    "messages",
    "notes",
    # Additional metadata
    "description",
    "email_from",
    "email_to",
    "csat",
]

# Table view: minimal fields for performance
# Note: EmailTicket model doesn't have session_analysis, so we exclude those fields
TABLE_VIEW_EMAIL_INCLUDES: List[str] = (
    COMMON_BASE_FIELDS +
    ["agent_config.name"] +
    EMAIL_TABLE_FIELDS
)

# Full view for customers: all non-sensitive fields
# Note: EmailTicket model doesn't have session_analysis, so we exclude those fields
FULL_VIEW_EMAIL_INCLUDES: List[str] = (
    COMMON_BASE_FIELDS +
    SAFE_AGENT_CONFIG_FIELDS +
    EMAIL_TABLE_FIELDS +
    EMAIL_FULL_FIELDS
)
