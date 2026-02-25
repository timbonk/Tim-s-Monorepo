from pydantic import BaseModel, Field

# Re-export shared types for convenience
from shared.enums.git_sync import GitSyncOperation, GitSyncResourceType
from shared.schemas.git_sync import (
    SyncToGitRequest,
)


class GitSyncRequest(BaseModel):
    """Request model for full git sync job (batch export)"""
    team_id: str = Field(..., description="Team UUID")
    org_id: str = Field(..., description="Organization ID")
    repo_clone_url: str = Field(..., description="GitHub HTTPS clone URL")
    commit_message: str | None = Field(None, description="Optional custom commit message from agent version")
    installation_id_secret_name: str | None = Field(None, description="Optional org-specific GitHub App installation ID secret name")


class GitSyncResponse(BaseModel):
    """Response model for git sync job"""
    status: str = Field(..., description="Job status (success or error)")
    message: str = Field("", description="Status message or error details")
    team_id: str = Field(..., description="Team UUID that was synced")


class IncrementalSyncRequest(SyncToGitRequest):
    """Request model for incremental git sync.

    Extends the shared SyncToGitRequest with repo connection details.
    """
    repo_clone_url: str = Field(..., description="GitHub HTTPS clone URL")
    installation_id_secret_name: str | None = Field(None, description="Optional org-specific GitHub App installation ID secret name")


__all__ = [
    "GitSyncOperation",
    "GitSyncResourceType",
    "SyncToGitRequest",
    "GitSyncRequest",
    "GitSyncResponse",
    "IncrementalSyncRequest",
]
