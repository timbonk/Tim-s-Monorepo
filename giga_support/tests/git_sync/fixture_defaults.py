"""
Shared default values for git sync test fixtures.

This is the single source of truth for test fixture constants.
The jobs/tests/git_sync/ directory symlinks to this file.

IMPORTANT: When modifying these values, ensure they match the expected
formats for both Django import (giga_support) and filesystem export (jobs).
"""


class FIXTURE_DEFAULTS:
    """Default values for test fixtures across both services."""

    # Agent defaults
    ORG_ID = "org_test"
    TEAM_ID = "team_test"
    AGENT_NAME = "Test Agent"
    AGENT_GIT_NAME = "test-agent"
    AGENT_DESCRIPTION = "A test agent"
    AGENT_TYPE = "CHAT"
    LLM_MODEL = "gpt-5.2"

    # Shared code defaults
    CODE_NAME = "My Function"
    CODE_GIT_NAME = "my-function"
    CODE_DESCRIPTION = "A test function"
    CODE_KIND = "executable_block"  # Must match SharedCodeKind.EXECUTABLE_BLOCK
    CODE_CONTENT = "def my_func(): pass"
    CODE_INPUT_SCHEMA = {"type": "object"}

    # Shared policy defaults
    POLICY_NAME = "My Policy"
    POLICY_GIT_NAME = "my-policy"
    POLICY_DESCRIPTION = "A test policy"
    POLICY_TYPE = "SCENARIO"
    POLICY_CONTENT = "# Test Policy\n\nThis is test policy content."
    BLOCKS_SNAPSHOT = {"block": "data"}

    # Action defaults
    ACTION_NAME = "Get User"
    ACTION_DESCRIPTION = "Retrieves user info"
    ACTION_METHOD = "GET"
    ACTION_URL = "https://api.example.com/user"
    # Note: giga_support uses "name" key, jobs uses "key" - normalize to "key"
    ACTION_HEADERS = [{"key": "Authorization", "value": "Bearer token"}]
    ACTION_INPUT_SCHEMA = {"type": "object"}
