"""Git sync request/response schemas.

Typed contracts for git sync API calls between giga_support and jobs.
The resource data payloads remain as untyped dicts - only the envelope is typed.
"""

from typing import Any

from pydantic import BaseModel, Field

from shared.enums.git_sync import GitSyncOperation, GitSyncResourceType

__all__ = [
    "GitSyncResource",
    "SyncToGitRequest",
    "SyncToGitResponse",
]


class GitSyncResource(BaseModel):
    """A single resource to sync to git.

    The data field is intentionally untyped - each resource type has its own
    schema that's validated by the respective serializer.

    For UPSERT: data contains full resource payload.
    For DELETE: data must include the identifier (git_name or name depending on type).
    """

    resource_type: GitSyncResourceType
    operation: GitSyncOperation = GitSyncOperation.UPSERT
    data: dict[str, Any]


class SyncToGitRequest(BaseModel):
    """Request to sync resources to a git repository.

    Used for incremental sync - only changed resources are included.
    """

    org_id: str
    team_id: str
    resources: list[GitSyncResource] = Field(default_factory=list)
    commit_message: str = ""


class SyncToGitResponse(BaseModel):
    """Response from git sync operation."""

    success: bool
    commit_sha: str | None = None
    message: str = ""
    errors: list[str] = Field(default_factory=list)
