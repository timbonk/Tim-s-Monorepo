"""Tests for TestsService.stop_tests method."""

import pytest
import uuid
from unittest.mock import patch
from agents.models import TestCase, TestSuiteRun, TestResult
from agents.types.base_types import AgentType
from agents.types.test_types import TestSuiteRunStatus, TestResultStatus
from services.tests_service import TestsService


@pytest.mark.django_db
@patch('clients.jobs.jobs_client.cancel_job')
def test_stop_tests_success(mock_cancel_job, make_template, make_agent, make_test_case, make_test_suite_run):
    """Test successful test suite cancellation with one completed and one cancelled test."""
    # Setup
    org_id = "test-org"
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    agent = make_agent(tpl)
    
    # Test case 1: Already completed (won't be overridden)
    tc1 = make_test_case(tpl, name="Test 1 - Completed", simulations_per_run=1)
    
    # Test case 2: Not completed (will get cancelled)
    tc2 = make_test_case(tpl, name="Test 2 - Incomplete", simulations_per_run=3)
    
    suite_run = make_test_suite_run(agent, test_cases=[tc1, tc2], job_id="job-456")
    
    # Pre-create result for tc1 (already completed before cancellation)
    TestResult.objects.create(
        test_case=tc1,
        agent=agent,
        test_suite_run=suite_run,
        simulation_results=[
            {
                "status": TestResultStatus.PASSED,
                "status_reasoning": "Completed before cancellation",
                "generated_conversation": [],
                "session_id": str(uuid.uuid4()),
            }
        ]
    )
    
    mock_cancel_job.return_value = True
    
    # Execute
    service = TestsService()
    result = service.stop_tests(suite_run)
    
    # Verify
    assert result is True
    suite_run.refresh_from_db()
    assert suite_run.status == TestSuiteRunStatus.CANCELLED
    
    # Verify tc1: Only 1 result (original PASSED, not overridden)
    assert TestResult.objects.filter(test_case=tc1, test_suite_run=suite_run).count() == 1
    tr1 = TestResult.objects.get(test_case=tc1, test_suite_run=suite_run)
    assert tr1.simulation_results[0]["status"] == TestResultStatus.PASSED
    
    # Verify tc2: CANCELLED result created with correct number of simulations
    tr2 = TestResult.objects.get(test_case=tc2, test_suite_run=suite_run)
    assert len(tr2.simulation_results) == 3
    assert all(s["status"] == TestResultStatus.CANCELLED for s in tr2.simulation_results)


@pytest.mark.django_db
@patch('clients.jobs.jobs_client.cancel_job')
def test_stop_tests_jobs_client_failure(mock_cancel_job, make_template, make_agent, make_test_suite_run, org_id):
    """Test that jobs_client failure returns False."""
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    agent = make_agent(tpl)
    
    suite_run = make_test_suite_run(agent, job_id="job-fail")
    
    mock_cancel_job.return_value = False
    
    service = TestsService()
    result = service.stop_tests(suite_run)
    
    assert result is False
    suite_run.refresh_from_db()

