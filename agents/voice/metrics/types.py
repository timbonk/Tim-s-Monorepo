from enum import StrEnum


class CallStatus(StrEnum):
    STARTED = "started"
    USER_ENDED = "user_ended"
    AGENT_ENDED = "agent_ended"
    FAILED = "failed"
    TRANSFERRED = "transferred"
    UNREACHABLE = "unreachable"
    VOICEMAIL = "voicemail"
