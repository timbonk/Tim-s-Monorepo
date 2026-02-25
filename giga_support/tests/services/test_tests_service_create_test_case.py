"""Tests for TestsService that require Elasticsearch.

These tests use real Elasticsearch to verify the create_test_case_from_voice_call
function works correctly with actual ES queries and data.
"""

import pytest
from agents.models import AgentTemplate, TestCase, TestCaseAssignment
from agents.types.base_types import AgentType
from services.tests_service import TestsService
from services.types import TicketMedium


@pytest.mark.django_db
def test_create_test_case_from_voice_call(make_template, es_ticket_factory):
    """Test creating a test case from a voice call stored in Elasticsearch."""
    org_id = "test-org-123"
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    
    # Test data
    user_message = "Hello, I need help with my order"
    assistant_message = "Let me check the status for you."
    tool_output = '{"status": "shipped", "tracking": "ABC123"}'
    tool_call_id = "call_abc123"
    function_name = "check_order_status"
    function_args = '{"order_id": "12345"}'
    source_id = "doc_kb_123"
    source_source = "kb_doc_123"
    source_title = "Order Tracking Guide"
    user_timestamp = 1234567890000
    assistant_timestamp = 1234567893000
    tool_timestamp = 1234567894000

    # Setup: Insert a voice call with 5 messages (2 will be skipped, 3 valid)
    call_id = "call-abc-123"
    messages = [
        {
            "role": "user",
            "content": [{"type": "text", "text": user_message}],
            "timestamp": user_timestamp,
            "sources": [
                    {"id": source_id, "source": source_source, "title": source_title}
            ],
        },
        {
            # This message will be SKIPPED - no role field
            "content": [{"type": "text", "text": "This message has no role"}],
            "timestamp": 1234567890500,
        },
        {
            # This message will trigger EXCEPTION - invalid role value
            "role": "invalid_role_type",
            "content": [{"type": "text", "text": "This will fail validation"}],
            "timestamp": 1234567892500,
        },
        {
            "role": "assistant",
            "content": [{"type": "text", "text": assistant_message}],
            "timestamp": assistant_timestamp,
            "tool_calls": [
                {
                    "id": tool_call_id,
                    "type": "function",
                    "function": {
                        "name": function_name,
                        "arguments": function_args,
                        "description": "Check order status"
                    }
                }
            ],
            "variable_store": {
                "order_id": "12345"
            },
        },
        {
            "role": "tool",
            "content": [{"type": "text", "text": tool_output}],
            "tool_call_id": tool_call_id,
            "timestamp": tool_timestamp,
        },
    ]

    es_ticket_factory(
        ticket_id=call_id,
        org_id=org_id,
        ticket_medium=TicketMedium.VOICE,
        messages=messages
    )

    # Execute: Create test case from voice call
    test_name = "Test Case from Call"
    test_description = "Generated from test voice call"
    service = TestsService()
    test_case = service.create_test_case_from_voice_call(
        org_id=org_id,
        call_id=call_id,
        agent_template=tpl,
        name=test_name,
        description=test_description,
    )

    # Verify: TestCase was created with correct data
    assert test_case is not None
    assert isinstance(test_case, TestCase)
    assert test_case.name == test_name
    assert test_case.description == test_description
    assert test_case.team.org_id == org_id
    assert test_case.team == tpl.team
    assert TestCaseAssignment.objects.filter(test_case_template=test_case.test_case_template, agent_template=tpl).exists()

    # Verify: 5 messages in ES, but 2 get filtered out (no role + invalid role) = 3 valid
    conversation = test_case.sample_conversation
    assert len(conversation) == 3
    
    # Message 0: user with sources
    assert conversation[0]["role"] == "user"
    assert conversation[0]["content"][0]["text"] == user_message
    assert conversation[0]["timestamp"] == user_timestamp
    assert conversation[0]["sources"][0]["source"] == source_source
    assert conversation[0]["sources"][0]["title"] == source_title
    
    # Message 1: assistant with tool_calls and variable_store
    assert conversation[1]["role"] == "assistant"
    assert conversation[1]["content"][0]["text"] == assistant_message
    assert conversation[1]["timestamp"] == assistant_timestamp
    assert len(conversation[1]["tool_calls"]) == 1
    assert conversation[1]["tool_calls"][0]["function"]["name"] == function_name
    assert conversation[1]["variable_store"]["order_id"] == "12345"
    
    # Message 2: tool response with tool_call_id
    assert conversation[2]["role"] == "tool"
    assert conversation[2]["content"][0]["text"] == tool_output
    assert conversation[2]["timestamp"] == tool_timestamp
    assert conversation[2]["tool_call_id"] == tool_call_id

    # Verify: Metadata is correct
    assert test_case.metadata["ticket_medium"] == "voice"
    assert test_case.metadata["id"] == call_id
    assert test_case.metadata["org_id"] == org_id


@pytest.mark.django_db
def test_create_test_case_with_missing_call(make_template):
    """Test that creating a test case fails gracefully when call doesn't exist."""
    org_id = "test-org-456"
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)

    service = TestsService()
    with pytest.raises(ValueError):
        service.create_test_case_from_voice_call(
            org_id=org_id,
            call_id="call-non-existent-456",
            agent_template=tpl,
        )


@pytest.mark.django_db
def test_create_test_case_with_empty_messages(make_template, es_ticket_factory):
    """Test that creating a test case fails when call has no messages."""
    org_id = "test-org-789"
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)

    call_id = "call-empty-456"
    es_ticket_factory(
        ticket_id=call_id,
        org_id=org_id,
        ticket_medium=TicketMedium.VOICE,
        messages=[]
    )

    service = TestsService()
    with pytest.raises(ValueError):
        service.create_test_case_from_voice_call(
            org_id=org_id,
            call_id=call_id,
            agent_template=tpl,
        )
