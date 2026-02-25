from pydantic import BaseModel, Field


class GitBuildCommitRequest(BaseModel):
    """Request model for git build commit processing"""
    repository_name: str = Field(..., description="GitHub repository name")
    repository_id: str = Field(..., description="Team ID")
    branch_name: str = Field(..., description="Name of the branch (e.g., 'main')")
    commit_id: str = Field(..., description="SHA of the commit")
    clone_url: str = Field(..., description="GitHub HTTPS clone URL")
    org_id: str = Field(..., description="Organization ID")
    installation_id_secret_name: str | None = Field(None, description="Optional org-specific GitHub App installation ID secret name")
    check_run_id: int | None = Field(None, description="GitHub check run ID to update on completion")
    repo_owner: str | None = Field(None, description="GitHub repo owner for Checks API")


class GitBuildCommitResponse(BaseModel):
    """Response model for git build commit processing"""
    status: str = Field(..., description="Job status (success or error)")
    message: str = Field("", description="Status message or error details")
