"""Git sync enums.

Shared enums for git sync operations between giga_support and jobs.
"""

from enum import StrEnum

__all__ = ["GitSyncResourceType", "GitSyncOperation"]


class GitSyncResourceType(StrEnum):
    """Resource types that can be synced to/from git repositories."""

    AGENT = "agent"
    SHARED_POLICY = "shared_policy"
    SHARED_CODE = "shared_code"
    ACTION = "action"
    TEST_CASE = "test_case"


class GitSyncOperation(StrEnum):
    """Operations for git sync.

    UPSERT: Create or update the resource in git.
    DELETE: Remove the resource from git (GS → git only, not vice versa).
    """

    UPSERT = "upsert"
    DELETE = "delete"
