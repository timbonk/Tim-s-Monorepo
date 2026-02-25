import pytest
import uuid
from agents.models import AgentTemplate, Agent, TestCase, TestSuiteRun, TestResult
from agents.types.base_types import AgentType
from agents.types.test_types import TestResultStatus, TestSuiteRunStatus
from services.tests_service import TestsService
from notifications.models import Notification


def make_test_result_payload(test_case_id, simulations):
    """Helper to create test_result payload for create_test_results."""
    return {
        "id": str(test_case_id),
        "simulation_results": simulations,
    }


@pytest.mark.django_db
def test_create_test_results_happy_path(
    make_template,
    make_agent,
    make_test_case,
    make_test_suite_run,
    make_simulation_result,
    org_id,
    user_id
):
    """Test creating test results with mixed pass/fail and verify pass rate calculation."""
    # Setup
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    agent = make_agent(tpl, version=1)
    
    # Create 2 test cases
    tc1 = make_test_case(tpl, name="Test 1")
    tc2 = make_test_case(tpl, name="Test 2")
    
    # Create test suite run
    suite_run = make_test_suite_run(agent, test_cases=[tc1, tc2], initiated_by_id=user_id)
    
    # Test data: tc1 has 2/2 passed, tc2 has 1/2 passed = 50% pass rate
    test_results = [
        make_test_result_payload(tc1.id, [
            make_simulation_result(TestResultStatus.PASSED),
            make_simulation_result(TestResultStatus.PASSED),
        ]),
    ]
    
    # Execute
    service = TestsService()
    result = service.create_test_results(
        agent_id=agent.id,
        test_suite_run_id=suite_run.id,
        test_results=test_results,
    )
    
    # Verify success
    assert result["success"] is True
    
    # Verify TestResult was created
    assert TestResult.objects.filter(test_case=tc1, agent=agent).count() == 1
    tr = TestResult.objects.get(test_case=tc1, agent=agent)
    assert len(tr.simulation_results) == 2
    assert tr.simulation_results[0]["status"] == TestResultStatus.PASSED
    
    # Suite should still be RUNNING (only 1 of 2 test cases completed)
    suite_run.refresh_from_db()
    assert suite_run.status == TestSuiteRunStatus.RUNNING
    
    # Now complete tc2 with mixed results
    test_results_2 = [
        make_test_result_payload(tc2.id, [
            make_simulation_result(TestResultStatus.PASSED),
            make_simulation_result(TestResultStatus.FAILED),
        ]),
    ]
    
    result2 = service.create_test_results(
        agent_id=agent.id,
        test_suite_run_id=suite_run.id,
        test_results=test_results_2,
    )
    
    assert result2["success"] is True
    
    # Suite should now be COMPLETED
    suite_run.refresh_from_db()
    assert suite_run.status == TestSuiteRunStatus.COMPLETED
    
    # Verify notification was created
    notifications = Notification.objects.filter(
        org_id=org_id,
        source_id=suite_run.id
    )
    assert notifications.count() == 1
    notif = notifications.first()
    assert notif.metadata["pass_rate"] == 50.0
    assert notif.metadata["passed_tests"] == 1
    assert notif.metadata["test_count"] == 2


@pytest.mark.django_db
def test_create_test_results_idempotent_completed(
    make_template,
    make_agent,
    make_test_case,
    make_test_suite_run,
    make_simulation_result
):
    """Test that adding results to already COMPLETED suite doesn't create duplicate notifications."""
    # Setup
    org_id = "test-org2"
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    agent = make_agent(tpl)
    
    tc = make_test_case(tpl)
    
    suite_run = make_test_suite_run(agent, test_cases=[tc], status=TestSuiteRunStatus.COMPLETED)
    
    # Execute - add results to already completed suite
    service = TestsService()
    test_results = [
        make_test_result_payload(tc.id, [make_simulation_result(TestResultStatus.PASSED)]),
    ]
    
    result = service.create_test_results(
        agent_id=agent.id,
        test_suite_run_id=suite_run.id,
        test_results=test_results,
    )
    
    # Verify
    assert result["success"] is True
    suite_run.refresh_from_db()
    assert suite_run.status == TestSuiteRunStatus.COMPLETED
    
    # No notification should be created (suite was already completed)
    assert Notification.objects.filter(source_id=suite_run.id).count() == 0


@pytest.mark.django_db
def test_create_test_results_template_mismatch(
    make_template,
    make_agent,
    make_test_case,
    make_simulation_result,
    org_id
):
    """Test that test case from different template returns error."""
    # Setup two different templates
    tpl1 = make_template(org_id=org_id, agent_type=AgentType.VOICE, name="Template 1")
    tpl2 = make_template(org_id=org_id, agent_type=AgentType.VOICE, name="Template 2")
    
    agent = make_agent(tpl1)
    tc_wrong_template = make_test_case(tpl2, name="Wrong template test")
    
    # Execute
    service = TestsService()
    test_results = [
        make_test_result_payload(tc_wrong_template.id, [
            make_simulation_result(TestResultStatus.PASSED)
        ]),
    ]
    
    result = service.create_test_results(
        agent_id=agent.id,
        test_suite_run_id=None,
        test_results=test_results,
    )
    
    # Verify error
    assert result["success"] is False


@pytest.mark.django_db
def test_create_test_results_invalid_simulation(make_template, make_agent, make_test_case):
    """Test that invalid simulation results return validation error."""
    # Setup
    org_id = "org3"
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    agent = make_agent(tpl, version=1)
    tc = make_test_case(tpl)
    
    # Execute with missing required fields
    service = TestsService()
    test_results = [
        {
            "id": tc.id,
            "simulation_results": [
                {"status": "passed"}  # Missing required fields: generated_conversation, status_reasoning
            ],
        },
    ]
    
    result = service.create_test_results(
        agent_id=agent.id,
        test_suite_run_id=None,
        test_results=test_results,
    )
    
    # Verify validation error
    assert result["success"] is False
    assert "validation" in result["error"].lower()


@pytest.mark.django_db
def test_create_test_results_agent_not_found():
    """Test that non-existent agent returns error."""
    service = TestsService()
    fake_agent_id = str(uuid.uuid4())
    
    result = service.create_test_results(
        agent_id=fake_agent_id,
        test_suite_run_id=None,
        test_results=[],
    )
    
    assert result["success"] is False

@pytest.mark.django_db
def test_create_test_results_test_case_not_found(make_template, make_agent, make_simulation_result, org_id):
    """Test that non-existent test case returns error."""
    tpl = make_template(org_id=org_id, agent_type=AgentType.VOICE)
    agent = make_agent(tpl)
    
    service = TestsService()
    fake_tc_id = str(uuid.uuid4())
    test_results = [
        make_test_result_payload(fake_tc_id, [
            make_simulation_result(TestResultStatus.PASSED)
        ]),
    ]
    
    result = service.create_test_results(
        agent_id=str(agent.id),
        test_suite_run_id=None,
        test_results=test_results,
    )
    
    assert result["success"] is False

