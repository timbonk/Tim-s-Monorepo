from uuid import uuid4

from constants import WEBHOOK_TICKET_ID_PREFIX


def get_chat_ticket_id(prefix: str = WEBHOOK_TICKET_ID_PREFIX) -> str:
    """Return a random chat ticket ID with the requested prefix (defaults to webhook)."""
    return f"{prefix}{uuid4()}"
