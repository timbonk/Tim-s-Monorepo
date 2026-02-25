from enum import StrEnum


class ChatStatus(StrEnum):
    PROCESSING = "processing"
    # Agent has replied and is waiting for the customer to respond (used for async channels like email)
    AWAITING_CUSTOMER = "awaiting_customer"
    AGENT_ENDED = "agent_ended"
    TRANSFERRED = "transferred"
    FAILED = "failed"
    USER_ENDED = "user_ended"
