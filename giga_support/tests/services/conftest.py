"""Service-specific test fixtures.

Provides helpers for creating test cases, test suite runs, and simulation results
used by tests_service tests.
"""

import pytest
import uuid


@pytest.fixture
def make_test_case():
    """Factory: create a TestCase for an agent template.

    Usage:
        tc = make_test_case(tpl)
        tc = make_test_case(tpl, name="Custom Test", simulations_per_run=5)
    """
    from agents.models import TestCase, TestCaseAssignment, TestCaseTemplate
    from workspace.models import Workspace

    def _make_test_case(agent_template, name="Test Case", **overrides):
        team = agent_template.team

        # Get or create default workspace
        workspace, _ = Workspace.objects.get_or_create(
            team=team,
            is_default=True,
            defaults={
                'org_id': team.org_id,
                'name': 'Production',
                'git_branch_name': 'main',
                'created_by_id': 'test',
            }
        )

        # Create TestCaseTemplate (stable identity)
        template = TestCaseTemplate.objects.create(
            team=team,
            org_id=team.org_id,
            name=name,
            created_by_id='test',
        )

        # Create draft TestCase
        test_case = TestCase.objects.create_draft(
            template=template,
            workspace=workspace,
            description=overrides.get("description", ""),
            sample_conversation=overrides.get("sample_conversation", []),
            metadata=overrides.get("metadata", {}),
            when_to_fail=overrides.get("when_to_fail", []),
            max_steps=overrides.get("max_steps", 20),
            simulations_per_run=overrides.get("simulations_per_run", 3),
            user_scenario_guide=overrides.get("user_scenario_guide", ""),
            tags=overrides.get("tags", []),
        )

        # Create assignment on TEMPLATE
        TestCaseAssignment.objects.get_or_create(
            test_case_template=template,
            agent_template=agent_template,
            defaults={
                "variable_store_overrides": {},
                "initialization_values": {},
                "real_tool_allow_list": [],
                "run_initialization_code": False,
            },
        )
        return test_case

    return _make_test_case


@pytest.fixture
def make_test_suite_run():
    """Factory: create a TestSuiteRun for an agent.
    
    Usage:
        suite_run = make_test_suite_run(agent)
        suite_run = make_test_suite_run(agent, test_cases=[tc1, tc2])
        suite_run = make_test_suite_run(agent, status=TestSuiteRunStatus.COMPLETED)
    """
    from agents.models import TestSuiteRun
    from agents.types.test_types import TestSuiteRunStatus
    
    def _make_suite_run(agent, test_cases=None, **overrides):
        defaults = {
            "status": TestSuiteRunStatus.RUNNING,
            "initiated_by_id": "user1",
        }
        suite_run = TestSuiteRun.objects.create(
            agent=agent,
            **{**defaults, **overrides}
        )
        if test_cases:
            suite_run.test_cases.set(test_cases)
        return suite_run
    
    return _make_suite_run


@pytest.fixture
def make_simulation_result():
    """Factory: create simulation result dict for test results.
    
    Usage:
        sim = make_simulation_result(TestResultStatus.PASSED)
        sim = make_simulation_result(TestResultStatus.FAILED, status_reasoning="Custom reason")
    """
    def _make_result(status, **overrides):
        defaults = {
            "status": status,
            "status_reasoning": f"Test {status}",
            "generated_conversation": [],
            "session_id": str(uuid.uuid4()),
        }
        return {**defaults, **overrides}
    
    return _make_result


@pytest.fixture
def attach_kb():
    """Factory: attach knowledge bases to an agent's rag_config.
    
    Usage:
        attach_kb(agent, kb_ids=["kb_123", "kb_456"])
        attach_kb(agent, kb_ids=["kb_123"], num_docs=3, priority=1)
    """
    from agents.types.base_types import RAGConfig, KBConfig
    
    def _attach_kb(agent, kb_ids: list[str], num_docs: int = 5, priority: int = 1):
        """Attach KB IDs to agent's rag_config.kb_configs.
        
        Args:
            agent: Agent instance to update
            kb_ids: List of knowledge base IDs to attach
            num_docs: Number of docs per KB (default: 5)
            priority: Priority for KB retrieval (default: 1)
        """
        kb_configs = [
            KBConfig(
                kb_id=kb_id,
                num_docs=num_docs,
                priority=priority + idx
            )
            for idx, kb_id in enumerate(kb_ids)
        ]
        
        rag_config = RAGConfig(
            final_doc_count=len(kb_ids) * num_docs,
            kb_configs=kb_configs
        )
        
        agent.rag_config = rag_config.model_dump()
        agent.save()
        
        return agent
    
    return _attach_kb

