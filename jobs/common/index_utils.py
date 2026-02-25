from typing import Optional

from pydantic import BaseModel

from common.enums import TicketMedium
from constants import LEGACY_ZEPTO_INDEX


class IndexFieldMapping(BaseModel):
    """Pydantic model for field mappings based on index type."""
    conversation_field: str
    id_field: str
    finished_time_field: str
    created_time_field: str
    status_field: str
    is_legacy: bool
    
    class Config:
        frozen = True  # Make the model immutable

def is_legacy_index(index: str) -> bool:
    """
    Check if the index is a legacy (Zepto) index.
    
    Args:
        index (str): The index name to check
    
    Returns:
        bool: True if it's a legacy index, False otherwise
    """
    return index == LEGACY_ZEPTO_INDEX

def get_field_mappings(index: Optional[str] = None, ticket_medium: TicketMedium = TicketMedium.CHAT) -> IndexFieldMapping:
    """
    Get appropriate field mappings based on the index name and ticket medium.
    
    Args:
        index (Optional[str]): The index name to check. If None, assumes non-legacy index.
        ticket_medium (TicketMedium): The type of ticket (CHAT, VOICE, EMAIL). Defaults to CHAT.
    
    Returns:
        IndexFieldMapping: A Pydantic model containing field mappings for the specified index and medium.
    """
    is_legacy = is_legacy_index(index)
    
    # Chat ticket mappings
    if ticket_medium == TicketMedium.CHAT:
        if is_legacy:
            return IndexFieldMapping(
                conversation_field="conversation_history",
                id_field="ticket_id",
                finished_time_field="finished_time",
                created_time_field="created_time",
                status_field="status",
                is_legacy=True
            )
        else:
            return IndexFieldMapping(
                conversation_field="messages",
                id_field="conversation_id",
                finished_time_field="finished_at",
                created_time_field="created_at",
                status_field="status",
                is_legacy=False
            )
    
    # Voice ticket mappings - no legacy distinction
    elif ticket_medium == TicketMedium.VOICE:
        return IndexFieldMapping(
            conversation_field="messages",
            id_field="call_id",
            finished_time_field="finished_at",
            created_time_field="created_at",
            status_field="status",
            is_legacy=False
        )
    
    # Email ticket mappings - no legacy distinction
    elif ticket_medium == TicketMedium.EMAIL:
        return IndexFieldMapping(
            conversation_field="messages",
            id_field="conversation_id",
            finished_time_field="finished_at",
            created_time_field="created_at",
            status_field="status",
            is_legacy=False
        )
    
    # Default case (should not happen if valid TicketMedium enum used)
    else:
        raise ValueError(f"Unsupported ticket medium: {ticket_medium}")
