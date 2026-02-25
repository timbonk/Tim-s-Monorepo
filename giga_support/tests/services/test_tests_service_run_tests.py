"""Tests for TestsService.run_tests method."""

import pytest
import uuid
from unittest.mock import patch
from agents.models import TestCase
from agents.types.base_types import AgentType
from services.tests_service import TestsService


@pytest.mark.django_db
@patch('clients.jobs.jobs_client.run_tests')
def test_run_tests_success(mock_run_tests, make_template, make_agent, make_test_case):
    """Test successful test run scheduling."""
    # Setup
    org_id = "test-org"
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    agent = make_agent(tpl)

    tc = make_test_case(tpl)

    job_id = "job-123"
    mock_run_tests.return_value = {"job_id": job_id}

    # Execute
    service = TestsService()
    result = service.run_tests(
        agent_id=str(agent.id),
        test_case_ids=[str(tc.id)],
        team_id=str(tpl.team_id),
        test_suite_run_id=str(uuid.uuid4()),
    )

    # Verify
    assert result["success"] is True
    assert result["job_id"] == job_id
    assert mock_run_tests.called


@pytest.mark.django_db
@patch('clients.jobs.jobs_client.run_tests')
def test_run_tests_agent_wrong_team(mock_run_tests, make_template, make_agent, org_id):
    """Test that agent from different team returns 403 error."""
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    agent = make_agent(tpl)

    service = TestsService()
    result = service.run_tests(
        agent_id=str(agent.id),
        test_case_ids=[],
        team_id=str(uuid.uuid4()),  # Different team
        test_suite_run_id=str(uuid.uuid4()),
    )

    assert result["success"] is False
    assert result["status_code"] == 403
    assert not mock_run_tests.called


@pytest.mark.django_db
@patch('clients.jobs.jobs_client.run_tests')
def test_run_tests_test_case_wrong_team(mock_run_tests, make_template, make_agent, make_test_case, org_id):
    """Test that test case from different team returns 403 error."""
    tpl1 = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    tpl2 = make_template(org_id="org2", agent_type=AgentType.VOICE)
    agent = make_agent(tpl1)

    tc = make_test_case(tpl2, name="Wrong team test")

    service = TestsService()
    result = service.run_tests(
        agent_id=str(agent.id),
        test_case_ids=[str(tc.id)],
        team_id=str(tpl1.team_id),
        test_suite_run_id=str(uuid.uuid4()),
    )

    assert result["success"] is False
    assert result["status_code"] == 403
    assert not mock_run_tests.called


@pytest.mark.django_db
@patch('clients.jobs.jobs_client.run_tests')
def test_run_tests_test_case_not_found(mock_run_tests, make_template, make_agent, org_id):
    """Test that non-existent test case returns 404 error."""
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    agent = make_agent(tpl)

    fake_tc_id = str(uuid.uuid4())

    service = TestsService()
    result = service.run_tests(
        agent_id=str(agent.id),
        test_case_ids=[fake_tc_id],
        team_id=str(tpl.team_id),
        test_suite_run_id=str(uuid.uuid4()),
    )

    assert result["success"] is False
    assert result["status_code"] == 404
    assert not mock_run_tests.called


@pytest.mark.django_db
@patch('clients.jobs.jobs_client.run_tests')
def test_run_tests_agent_not_found(mock_run_tests, make_template, org_id):
    """Test that non-existent agent returns 404 error."""
    fake_agent_id = str(uuid.uuid4())
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)

    service = TestsService()
    result = service.run_tests(
        agent_id=fake_agent_id,
        test_case_ids=[],
        team_id=str(tpl.team_id),
        test_suite_run_id=str(uuid.uuid4()),
    )

    assert result["success"] is False
    assert result["status_code"] == 404
    assert not mock_run_tests.called


@pytest.mark.django_db
@patch('clients.jobs.jobs_client.run_tests')
def test_run_tests_jobs_client_error(mock_run_tests, make_template, make_agent, make_test_case):
    """Test that jobs_client error is properly handled."""
    org_id = "test-org"
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    agent = make_agent(tpl)

    tc = make_test_case(tpl)

    # Mock jobs_client returning error
    mock_run_tests.return_value = {
        "error": "Jobs service unavailable",
        "status_code": 503
    }

    service = TestsService()
    result = service.run_tests(
        agent_id=str(agent.id),
        test_case_ids=[str(tc.id)],
        team_id=str(tpl.team_id),
        test_suite_run_id=str(uuid.uuid4()),
    )

    assert result["success"] is False
    assert result["status_code"] == 503

