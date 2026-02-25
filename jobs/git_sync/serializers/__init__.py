"""
Git Serializers - K8s-style YAML scanning for repo entities.

Scans all YAMLs in a repo, routes by 'kind' field to appropriate processor.

Usage:
    from git_sync.serializers import RepoSerializer

    serializer = RepoSerializer("/path/to/repo")
    data = serializer.read_all()
    # Returns: {
    #     "agents": [...],
    #     "shared_policies": [...],
    #     "shared_code": [...],
    #     "test_cases": [...],
    #     "actions": [...],
    #     "errors": [...],
    # }

How it works:
    1. YAMLScanner finds all *.yaml files in repo
    2. Each YAML is checked for 'kind' field (or inferred from content)
    3. RepoSerializer routes to appropriate processor based on kind
    4. Processors load related files (agent.py, policies/, etc.)

Supported kinds:
    - agent: Agent with hooks, policies, schemas
    - shared_policy: Reusable policy document
    - shared_code: Reusable code block
    - test_case: Test case definition
    - action: Standalone API action

Adding new entity types:
    1. Add kind to ENTITY_KINDS in constants.py
    2. Add processor method to RepoSerializer
    3. Add result key mapping in _kind_to_result_key
"""

from git_sync.serializers.agent import AgentSerializer
from git_sync.serializers.base import BaseGitSerializer, require_git_name
from git_sync.serializers.constants import ENTITY_KINDS
from git_sync.serializers.repo import RepoSerializer
from git_sync.serializers.scanner import YAMLScanner, scan_repo
from git_sync.serializers.shared_action import ActionSerializer
from git_sync.serializers.shared_code import SharedCodeSerializer
from git_sync.serializers.shared_policy import SharedPolicySerializer
from git_sync.serializers.test_case import TestCaseSerializer

__all__ = [
    "ActionSerializer",
    "AgentSerializer",
    "BaseGitSerializer",
    "ENTITY_KINDS",
    "RepoSerializer",
    "SharedCodeSerializer",
    "SharedPolicySerializer",
    "TestCaseSerializer",
    "YAMLScanner",
    "require_git_name",
    "scan_repo",
]
