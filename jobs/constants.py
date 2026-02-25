from enum import StrEnum

EMAIL_INDEX_PREFIX = "email_tickets_"
LEGACY_ZEPTO_INDEX = "prod-zepto-tickets"

# Backend API endpoints (signals removed)

# misc
TRANSFER_CONVERSATION_TOOL_CALL_NAME = "transfer_conversation"
END_CONVERSATION_TOOL_CALL_NAME = "end_conversation"

# Git sync configuration
GIT_SYNC_USER_NAME = "Giga Bot"
GIT_SYNC_USER_EMAIL = "gitbot@giga.ai"

GIGAML_ORG_IDS = [
    "f9c3404e-c56f-4f11-a273-9b146a0afa7c",
    "1c996ee8-581c-4b20-acf7-d4204dffa2f0",
    "da0364c3-44e9-4421-947f-e314f5246e12"
]

GIGAML_TEST_CUSTOMER_ORG_ID = "b9e7b5e3-33da-4b9f-9c08-a68e7c801ba0" # Rio prod

# Elastic index prefixes
class ElasticIndexPrefix(StrEnum):
    CHAT_TICKETS = "chat_tickets_"
    VOICE_TICKETS = "calls_"
    EMAIL_TICKETS = "email_tickets_"
    KB = "knowledge_base_"

# Alias suffixes for ILM (Index Lifecycle Management) migration
READ_ALIAS_SUFFIX = "_read"
WRITE_ALIAS_SUFFIX = "_write"


# These are the document fields we share externally with customers
EXTERNAL_DOC_FIELDS = [
    # Top-level metadata
    "call_id",
    "conversation_id", # for chat tickets
    "external_conversation_id",
    "billing_sku",
    "created_at",
    "finished_at",
    "from_number",
    "to_number",
    "call_medium",
    "duration_seconds",
    "status",
    "is_outbound",
    "parent_call_id",
    "language",
    "initialization_values",

    # Conversational data – explicit sub-fields (excluding `variable_store`)
    "messages.content",
    "messages.role",
    "messages.tool_call_id",
    "messages.tool_calls",
    "messages.timestamp",
    "messages.variable_store",

    # Agent info
    "agent_id",
    "agent_template_id",
    "agent_version",

    # intent
    "intent",

    # Call quality & analysis
    "transfer_to",
    "reason",
    "error_details",
    "experiment_id",

    # Session analysis
    "session_analysis.summary",
    "session_analysis.resolution_status",
    "session_analysis.resolution_reasoning",
    "session_analysis.sentiment",
    # "session_analysis.sentiment_reasoning",
    "session_analysis.tags",
    "session_analysis.custom_fields",
    "session_analysis.message_level_custom_fields",

    # API metrics & misc flags
    "api_metrics",
    "repeat_session",

    # DWR
    "dwr",

    # Do not include

    # "agent_config",
    # "call_quality_metrics",

    "recording_url",

    "messages.sources",
    # "messages.sources.source",
    # "messages.sources.title",
]

