from enum import StrEnum

CHAT_INDEX_PREFIX = "chat_tickets_"
CALL_INDEX_PREFIX = "calls_"
EMAIL_INDEX_PREFIX = "email_tickets_"

# Alias suffixes for ILM (Index Lifecycle Management) migration
# For now, only calls indices use aliases
READ_ALIAS_SUFFIX = "_read"
WRITE_ALIAS_SUFFIX = "_write"

# Medium enum for session analysis
class Medium(StrEnum):
    CHAT = "chat"
    CALL = "call"
