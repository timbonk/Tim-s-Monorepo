"""Fixtures for custom_fields tests."""

import pytest


@pytest.fixture
def make_team():
    """Factory: create a Team in an org."""
    from accounts.models import Team

    def _make_team(org_id: str = "org1", name: str = "Team 1", **overrides):
        return Team.objects.create(org_id=org_id, name=name, **overrides)

    return _make_team


@pytest.fixture
def make_template():
    """Factory: create an AgentTemplate for a given org."""
    from agents.models import AgentTemplate

    def _make_template(org_id: str = "org1", name: str = "T1", team=None, **overrides):
        return AgentTemplate.objects.create(
            name=name,
            org_id=org_id,
            user_id="creator",
            team=team,
            **overrides,
        )

    return _make_template


@pytest.fixture
def make_agent():
    """Factory: create an Agent under a template."""
    from agents.models import Agent
    from workspace.models import Workspace

    def _make_agent(template, version: int | None = 1, **overrides):
        # If workspace not provided, get or create default workspace for the template's team
        if 'workspace' not in overrides:
            workspace, _ = Workspace.objects.get_or_create(
                team=template.team,
                is_default=True,
                defaults={
                    'org_id': template.org_id,
                    'name': 'Production',
                    'git_branch_name': 'main',
                    'created_by_id': 'test',
                }
            )
            overrides['workspace'] = workspace
        return Agent.objects.create(agent_template=template, version=version, **overrides)

    return _make_agent
