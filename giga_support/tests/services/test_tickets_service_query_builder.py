import time
from types import SimpleNamespace

import pytest

from services.tickets_service import TicketsService
from services.types import TicketFilter, TicketMedium


@pytest.fixture
def tickets_mappings():
    """Use a minimal mapping with nested email messages for ES integration tests."""
    minimal_mapping = {"mappings": {"properties": {}}}
    email_mapping = {
        "mappings": {
            "properties": {
                "conversation_id": {"type": "keyword"},
                "created_at": {"type": "date", "format": "epoch_millis"},
                "finished_at": {"type": "date", "format": "epoch_millis"},
                "status": {"type": "keyword"},
                "subject": {"type": "keyword"},
                "agent_config": {"type": "object", "enabled": False},
                "messages": {
                    "type": "nested",
                    "properties": {
                        "role": {"type": "keyword"},
                        "timestamp": {"type": "date", "format": "epoch_millis"},
                        "content": {
                            "properties": {
                                "text": {"type": "text"},
                                "body": {"type": "text"},
                                "type": {"type": "keyword"},
                            }
                        },
                    },
                },
            }
        }
    }
    return {"voice": minimal_mapping, "chat": minimal_mapping, "email": email_mapping}


def test_build_query_uses_single_agent_terms_filter_when_agent_ids_and_agents_provided(
    monkeypatch,
):
    """Ensure template-resolved agent IDs are not overridden by a duplicate direct filter."""
    fake_agent_manager = SimpleNamespace(
        filter=lambda *args, **kwargs: [SimpleNamespace(id="agent_from_template")]
    )
    monkeypatch.setattr(
        "services.tickets_service.Agent",
        SimpleNamespace(objects=fake_agent_manager),
    )

    service = TicketsService()
    filter_params = TicketFilter(
        ticket_medium=TicketMedium.CHAT,
        time_range=None,
        agent_ids=["agent_direct"],
        agents=[{"agent_id": "template_123", "agent_name": "Template Agent"}],
    )

    query = service._build_query(filter_params=filter_params, org_id="org_test")
    must_conditions = query["query"]["bool"]["must"]

    agent_terms_filters = [
        clause["terms"]["agent_id"]
        for clause in must_conditions
        if isinstance(clause, dict)
        and "terms" in clause
        and isinstance(clause["terms"], dict)
        and "agent_id" in clause["terms"]
    ]

    assert len(agent_terms_filters) == 1
    assert set(agent_terms_filters[0]) == {"agent_direct", "agent_from_template"}


def test_build_query_email_keywords_searches_text_and_body_fields():
    service = TicketsService()
    filter_params = TicketFilter(
        ticket_medium=TicketMedium.EMAIL,
        time_range=None,
        keywords=["refund"],
    )

    query = service._build_query(filter_params=filter_params, org_id="org_test")

    def collect_match_phrase_prefix_fields(node):
        fields = set()
        if isinstance(node, dict):
            if "match_phrase_prefix" in node and isinstance(node["match_phrase_prefix"], dict):
                fields.update(node["match_phrase_prefix"].keys())
            for value in node.values():
                fields.update(collect_match_phrase_prefix_fields(value))
        elif isinstance(node, list):
            for item in node:
                fields.update(collect_match_phrase_prefix_fields(item))
        return fields

    match_fields = collect_match_phrase_prefix_fields(query)

    assert "messages.content.text" in match_fields
    assert "messages.content.body" in match_fields


@pytest.mark.django_db
def test_email_keyword_search_matches_both_text_and_legacy_body(es_ticket_factory):
    """Verify email keyword search works for both modern and legacy message content formats."""
    org_id = "test-org-email-keyword-compat"
    keyword = "refundcompatkeyword"
    base_ts = int(time.time() * 1000)

    # Modern format (content.text)
    es_ticket_factory(
        ticket_id="email-text-match",
        org_id=org_id,
        ticket_medium=TicketMedium.EMAIL,
        emails=[
            {
                "role": "user",
                "content": {"text": f"{keyword} modern format"},
                "timestamp": base_ts,
            }
        ],
        subject="subject-a",
    )

    # Legacy format (content.body)
    es_ticket_factory(
        ticket_id="email-body-match",
        org_id=org_id,
        ticket_medium=TicketMedium.EMAIL,
        emails=[
            {
                "role": "user",
                "content": {"body": f"{keyword} legacy format"},
                "timestamp": base_ts + 1,
            }
        ],
        subject="subject-b",
    )

    # Control doc (should not match keyword)
    es_ticket_factory(
        ticket_id="email-no-match",
        org_id=org_id,
        ticket_medium=TicketMedium.EMAIL,
        emails=[
            {
                "role": "user",
                "content": {"text": "different content"},
                "timestamp": base_ts + 2,
            }
        ],
        subject="subject-c",
    )

    response = TicketsService().get_email_tickets(
        org_id=org_id,
        filter_params=TicketFilter(
            ticket_medium=TicketMedium.EMAIL,
            time_range=None,
            keywords=[keyword],
            items_per_page=10,
            page=1,
        ),
    )

    returned_ids = {ticket.conversation_id for ticket in response.tickets}
    assert returned_ids == {"email-text-match", "email-body-match"}
