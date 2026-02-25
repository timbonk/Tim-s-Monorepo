"""
Atlas Tool Constants

Defines all tools available to the Atlas AI assistant.
Client-side tools execute in the browser, server-side tools execute on the backend.
"""

from enum import StrEnum


class AtlasClientSideTool(StrEnum):
    """Client-side tools executed in the browser via WebSocket"""

    GET_PAGE_CONTEXT = "get_page_context"
    UPDATE_TICKETS_FILTER = "update_tickets_filter"


class AtlasServerSideTool(StrEnum):
    """Server-side tools executed on the backend"""

    QUERY_TICKET_DATA = "query_ticket_data"
    RUN_PYTHON = "run_python_code"
    DRY_RUN_CUSTOM_FIELDS = "dry_run_custom_fields"
    GET_AGENT_CONTEXT = "get_agent_context"
