from enum import StrEnum

from shared.utils.vault import get_secret

# Prefixes for ids
AGENT_TEMPLATE_ID_PREFIX = "agent_template_"
AGENT_ID_PREFIX = "agent_"
ACTION_ID_PREFIX = "action_"
KNOWLEDGE_BASE_ID_PREFIX = "kb_"
TASK_ID_PREFIX = "task_"
MOBILE_NUMBER_ID_PREFIX = "mobile_number_"
AGENT_TRANSFERABLE_TO_RELATIONSHIP_ID_PREFIX = "agent_ttr_"
TAG_ID_PREFIX = "tag_"
WEBHOOK_CONFIG_ID_PREFIX = "webhook_config_"
EXPERIMENT_ID_PREFIX = "experiment_"
CUSTOM_FIELD_ID_PREFIX = "custom_field_"
QA_TICKET_ID_PREFIX = "qa_ticket_"
INTENT_ID_PREFIX = "intent_"
TEST_SUITE_RUN_ID_PREFIX = "test_suite_run_"
CHANGE_LOG_ID_PREFIX = "change_log_"
SYSTEM_PROMPT_BUILD_LOG_ID_PREFIX = "system_prompt_build_log_"

# Custom field backfill limits
MAX_CUSTOM_FIELD_BACKFILL = 4000

# Test case limits
MAX_TEST_CASES_PER_RUN = 500

DEFAULT_TIMEZONE = "America/Los_Angeles"

# Separator used to demarcate voice-only response guidelines inside system prompts
# Keep this in sync with jobs/agent_policies/prompts/voice_response_guidelines.py
VOICE_RESPONSE_SEPARATOR = "## IMPORTANT RESPONSE GUIDELINES ##"

# Reserved transfer reason names (cannot be used by users)
RESERVED_TRANSFER_REASON_MAX_DURATION = "max_duration_reached"

# Elastic indexes
class ElasticIndexPrefix(StrEnum):
    CHAT_TICKETS = "chat_tickets_"
    VOICE_TICKETS = "calls_"
    EMAIL_TICKETS = "email_tickets_"
    KB = "knowledge_base_"


# Alias suffixes for ILM (Index Lifecycle Management) migration
READ_ALIAS_SUFFIX = "_read"
WRITE_ALIAS_SUFFIX = "_write"

# Auth headers
AGENTS_AUTH_HEADERS = {
    'Content-Type': 'application/json',
    'Authorization': f'Bearer {get_secret("BACKEND_AGENTS_API_KEY")}',
}

JOBS_AUTH_HEADERS = {
    'Content-Type': 'application/json',
    'Authorization': f'Bearer {get_secret("JOBS_API_TOKEN")}',
}

ANALYTICS_AUTH_HEADERS = {
    'Content-Type': 'application/json',
    'Authorization': f'Bearer {get_secret("ANALYTICS_API_TOKEN")}',
}
