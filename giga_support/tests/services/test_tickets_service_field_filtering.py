"""Tests for TicketsService field filtering (include_full_details optimization).

These tests verify that the include_full_details parameter correctly controls
which fields are returned from Elasticsearch queries for performance optimization.
"""

import time
import pytest
from services.tickets_service import TicketsService
from services.types import TicketFilter, TicketMedium


# For tests, we set time_range=None to skip the time filter entirely.
# This avoids issues with static default evaluation and CI timing.

# Helper to create messages with timestamps (required by ES nested query filter)
def make_messages(texts: list[tuple[str, str]]) -> list[dict]:
    """Create messages with required timestamp field.
    
    The ES query filter requires messages.timestamp to exist.
    Args:
        texts: List of (role, text) tuples
    Returns:
        List of message dicts with timestamp field
    """
    base_ts = int(time.time() * 1000)
    return [
        {
            "role": role,
            "content": [{"type": "text", "text": text}],
            "timestamp": base_ts + (i * 1000)  # Space out by 1 second
        }
        for i, (role, text) in enumerate(texts)
    ]


@pytest.mark.django_db
def test_voice_ticket_table_view_excludes_messages(es_ticket_factory):
    """Test that include_full_details=False excludes messages from voice tickets."""
    org_id = "test-org-field-filter-1"
    call_id = "call-field-filter-1"
    
    # Create voice ticket with messages (must have timestamp for ES nested query)
    messages = make_messages([
        ("user", "Hello"),
        ("assistant", "Hi there!"),
    ])
    es_ticket_factory(
        ticket_id=call_id,
        org_id=org_id,
        ticket_medium=TicketMedium.VOICE,
        messages=messages,
        agent_id="agent-123",
        status="completed",
    )

    # Query with include_full_details=False (table view mode)
    service = TicketsService()
    filter_params = TicketFilter(
        include_full_details=False,
        items_per_page=10,
        page=1,
        time_range=None,
    )
    
    response = service.get_voice_tickets(org_id, filter_params)
    
    assert response is not None
    assert len(response.tickets) == 1
    
    ticket = response.tickets[0]
    # Messages should NOT be included in table view
    assert ticket.messages is None or len(ticket.messages) == 0
    # Basic fields should be present
    assert ticket.call_id == call_id


@pytest.mark.django_db
def test_voice_ticket_full_details_includes_messages(es_ticket_factory):
    """Test that include_full_details=True includes messages in voice tickets."""
    org_id = "test-org-field-filter-2"
    call_id = "call-field-filter-2"
    
    # Create voice ticket with messages (must have timestamp for ES nested query)
    messages = make_messages([
        ("user", "Need help"),
        ("assistant", "How can I help?"),
    ])
    es_ticket_factory(
        ticket_id=call_id,
        org_id=org_id,
        ticket_medium=TicketMedium.VOICE,
        messages=messages,
        agent_id="agent-456",
        status="completed",
    )

    # Query with include_full_details=True (full detail mode)
    service = TicketsService()
    filter_params = TicketFilter(
        include_full_details=True,
        items_per_page=10,
        page=1,
        time_range=None,
    )
    
    response = service.get_voice_tickets(org_id, filter_params)
    
    assert response is not None
    assert len(response.tickets) == 1
    
    ticket = response.tickets[0]
    # Messages SHOULD be included in full detail view
    assert ticket.messages is not None
    assert len(ticket.messages) == 2
    assert ticket.call_id == call_id


@pytest.mark.django_db
def test_chat_ticket_table_view_excludes_messages(es_ticket_factory):
    """Test that include_full_details=False excludes messages from chat tickets."""
    org_id = "test-org-field-filter-3"
    conversation_id = "conv-field-filter-3"
    
    # Create chat ticket with messages (must have timestamp for ES nested query)
    messages = make_messages([
        ("user", "Chat message"),
        ("assistant", "Response"),
    ])
    es_ticket_factory(
        ticket_id=conversation_id,
        org_id=org_id,
        ticket_medium=TicketMedium.CHAT,
        messages=messages,
        agent_id="agent-789",
    )

    # Query with include_full_details=False (table view mode)
    service = TicketsService()
    filter_params = TicketFilter(
        include_full_details=False,
        items_per_page=10,
        page=1,
        time_range=None,
    )
    
    response = service.get_chat_tickets(org_id, filter_params)
    
    assert response is not None
    assert len(response.tickets) == 1
    
    ticket = response.tickets[0]
    # Messages should NOT be included in table view
    assert ticket.messages is None or len(ticket.messages) == 0
    # Basic fields should be present
    assert ticket.conversation_id == conversation_id


@pytest.mark.django_db
def test_chat_ticket_full_details_includes_messages(es_ticket_factory):
    """Test that include_full_details=True includes messages in chat tickets."""
    org_id = "test-org-field-filter-4"
    conversation_id = "conv-field-filter-4"
    
    # Create chat ticket with messages (must have timestamp for ES nested query)
    messages = make_messages([
        ("user", "Help me"),
        ("assistant", "Sure!"),
    ])
    es_ticket_factory(
        ticket_id=conversation_id,
        org_id=org_id,
        ticket_medium=TicketMedium.CHAT,
        messages=messages,
        agent_id="agent-012",
    )

    # Query with include_full_details=True (full detail mode)
    service = TicketsService()
    filter_params = TicketFilter(
        include_full_details=True,
        items_per_page=10,
        page=1,
        time_range=None,
    )
    
    response = service.get_chat_tickets(org_id, filter_params)
    
    assert response is not None
    assert len(response.tickets) == 1
    
    ticket = response.tickets[0]
    # Messages SHOULD be included in full detail view
    assert ticket.messages is not None
    assert len(ticket.messages) == 2
    assert ticket.conversation_id == conversation_id


@pytest.mark.django_db
def test_email_ticket_table_view_excludes_messages(es_ticket_factory):
    """Test that include_full_details=False excludes messages from email tickets."""
    org_id = "test-org-field-filter-5"
    conversation_id = "email-field-filter-5"
    
    # Create email ticket with emails
    emails = [
        {"from": "user@example.com", "to": "support@example.com", "subject": "Help", "body": "Need help"},
    ]
    es_ticket_factory(
        ticket_id=conversation_id,
        org_id=org_id,
        ticket_medium=TicketMedium.EMAIL,
        emails=emails,
        agent_id="agent-email-1",
    )

    # Query with include_full_details=False (table view mode)
    service = TicketsService()
    filter_params = TicketFilter(
        include_full_details=False,
        items_per_page=10,
        page=1,
        time_range=None,
        ticket_medium=TicketMedium.EMAIL,  # Must set for email tickets
    )
    
    response = service.get_email_tickets(org_id, filter_params)
    
    assert response is not None
    assert len(response.tickets) == 1
    
    ticket = response.tickets[0]
    # Messages should NOT be included in table view (messages field not in TABLE_VIEW_EMAIL_INCLUDES)
    assert ticket.messages is None or len(ticket.messages) == 0
    # Basic fields should be present
    assert ticket.conversation_id == conversation_id


@pytest.mark.django_db
def test_email_ticket_full_details_includes_messages(es_ticket_factory):
    """Test that include_full_details=True includes messages in email tickets."""
    org_id = "test-org-field-filter-6"
    conversation_id = "email-field-filter-6"
    
    # Create email ticket with emails
    emails = [
        {"from": "user@example.com", "to": "support@example.com", "subject": "Question", "body": "I have a question"},
    ]
    es_ticket_factory(
        ticket_id=conversation_id,
        org_id=org_id,
        ticket_medium=TicketMedium.EMAIL,
        emails=emails,
        agent_id="agent-email-2",
    )

    # Query with include_full_details=True (full detail mode)
    service = TicketsService()
    filter_params = TicketFilter(
        include_full_details=True,
        items_per_page=10,
        page=1,
        time_range=None,
        ticket_medium=TicketMedium.EMAIL,  # Must set for email tickets
    )
    
    response = service.get_email_tickets(org_id, filter_params)
    
    assert response is not None
    assert len(response.tickets) == 1
    
    ticket = response.tickets[0]
    # Messages SHOULD be included in full detail view
    assert ticket.messages is not None
    assert len(ticket.messages) >= 1
    assert ticket.conversation_id == conversation_id


@pytest.mark.django_db
def test_include_full_details_defaults_to_false():
    """Test that include_full_details defaults to False in TicketFilter."""
    filter_params = TicketFilter()
    assert filter_params.include_full_details == False


@pytest.mark.django_db
def test_table_view_includes_session_analysis_summary(es_ticket_factory):
    """Test that table view includes session_analysis.summary (needed by QA page)."""
    org_id = "test-org-field-filter-7"
    call_id = "call-field-filter-7"
    summary_text = "Customer asked about order status"
    
    # Create voice ticket with session_analysis and at least one message (required by ES filter)
    messages = make_messages([("user", "What's my order status?")])
    es_ticket_factory(
        ticket_id=call_id,
        org_id=org_id,
        ticket_medium=TicketMedium.VOICE,
        messages=messages,
        agent_id="agent-qa-1",
        status="completed",
        session_analysis={
            "summary": summary_text,
            "sentiment": "neutral",
            "resolution_status": "resolved",
        },
    )

    # Query with include_full_details=False (table view mode)
    service = TicketsService()
    filter_params = TicketFilter(
        include_full_details=False,
        items_per_page=10,
        page=1,
        time_range=None,
    )
    
    response = service.get_voice_tickets(org_id, filter_params)
    
    assert response is not None
    assert len(response.tickets) == 1
    
    ticket = response.tickets[0]
    # session_analysis.summary should be included even in table view (QA page needs it)
    assert ticket.session_analysis is not None
    assert ticket.session_analysis.summary == summary_text


@pytest.mark.django_db
def test_chat_ticket_includes_agent_template_id(es_ticket_factory):
    """Test that agent_template_id is surfaced in chat ticket responses."""
    org_id = "test-org-field-filter-8"
    conversation_id = "conv-field-filter-8"
    template_id = "tmpl-abc-123"

    messages = make_messages([("user", "Hello"), ("assistant", "Hi!")])
    es_ticket_factory(
        ticket_id=conversation_id,
        org_id=org_id,
        ticket_medium=TicketMedium.CHAT,
        messages=messages,
        agent_id="agent-tmpl-1",
        agent_template_id=template_id,
    )

    service = TicketsService()
    # Table view should include agent_template_id (it's in COMMON_BASE_FIELDS)
    filter_params = TicketFilter(
        include_full_details=False,
        items_per_page=10,
        page=1,
        time_range=None,
    )

    response = service.get_chat_tickets(org_id, filter_params)

    assert response is not None
    assert len(response.tickets) == 1

    ticket = response.tickets[0]
    assert ticket.agent_template_id == template_id


@pytest.mark.django_db
def test_voice_ticket_includes_agent_template_id(es_ticket_factory):
    """Test that agent_template_id is surfaced in voice ticket responses."""
    org_id = "test-org-field-filter-9"
    call_id = "call-field-filter-9"
    template_id = "tmpl-voice-456"

    messages = make_messages([("user", "Hello"), ("assistant", "Hi!")])
    es_ticket_factory(
        ticket_id=call_id,
        org_id=org_id,
        ticket_medium=TicketMedium.VOICE,
        messages=messages,
        agent_id="agent-tmpl-2",
        agent_template_id=template_id,
        status="completed",
    )

    service = TicketsService()
    filter_params = TicketFilter(
        include_full_details=False,
        items_per_page=10,
        page=1,
        time_range=None,
    )

    response = service.get_voice_tickets(org_id, filter_params)

    assert response is not None
    assert len(response.tickets) == 1

    ticket = response.tickets[0]
    assert ticket.agent_template_id == template_id
