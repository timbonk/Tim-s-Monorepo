"""GitHub App service for creating/managing repos in Giga-customers org."""

import os

import requests
from django.utils.text import slugify

from accounts.models import OrgConfig, Team
from clients.jobs import jobs_client
from logger import Backend
from shared.github import (
    GITHUB_API,
    GITHUB_ORG,
    build_clone_url,
    get_github_headers,
)

# GitHub repository name constraints
GITHUB_REPO_NAME_MAX_LENGTH = 100  # GitHub's maximum repository name length

# Environment suffix for repo names (prevents collisions across envs)
_ENV_SUFFIX = {
    "local": "-local",
    "dev": "-dev",
    "prod": "",  # No suffix for prod
}.get(os.getenv("ENV", "").lower(), "")


class GitHubService:
    """GitHub App auth + repo management."""

    def create_repo(self, team) -> str:
        """Create repo for team. Returns clone URL. Idempotent (returns existing if already exists).

        Also saves repo_name to team.github_repo_name for webhook lookup.
        Uses org-specific GitHub installation if configured in OrgConfig.
        """
        # Local import to avoid circular dependency: auth/utils → accounts/services → agents/services → github_service
        from auth.utils import auth

        # Look up org-specific GitHub installation secret (if configured)
        org_config = OrgConfig.objects.filter(org_id=team.org_id).first()
        installation_secret = org_config.github_installation_id_secret_name if org_config else None

        # Fetch org name for repo naming and description
        org_name = auth.fetch_org(team.org_id)["name"]
        repo_name = f"{slugify(org_name)}-{slugify(team.name)}{_ENV_SUFFIX}"

        # Truncate to GitHub's max length if needed
        if len(repo_name) > GITHUB_REPO_NAME_MAX_LENGTH:
            repo_name = repo_name[:GITHUB_REPO_NAME_MAX_LENGTH].rstrip('-')

        # Check if another team already has this repo name (collision prevention)
        existing = Team.objects.filter(github_repo_name=repo_name).exclude(id=team.id).first()
        if existing:
            raise ValueError(f"Repo name collision: {repo_name} already used by team {existing.id}")

        Backend.info(f"Creating GitHub repo: {GITHUB_ORG}/{repo_name}")

        resp = requests.post(
            f"{GITHUB_API}/orgs/{GITHUB_ORG}/repos",
            headers=get_github_headers(installation_secret),
            json={
                "name": repo_name,
                "description": f"{org_name} / {team.name}",
                "private": True,
                "auto_init": True,
            },
            timeout=30,
        )

        if resp.status_code == 201:
            Backend.info(f"Created repo: {repo_name}")
        elif resp.status_code == 422 and "already exists" in resp.text.lower():
            Backend.info(f"Repo already exists: {repo_name}")
        else:
            # Log full response for debugging, but don't expose in exception
            Backend.error(f"GitHub API error creating repo {repo_name}: {resp.status_code} - {resp.text}")
            raise RuntimeError(f"GitHub API error ({resp.status_code}): Failed to create repo: {repo_name}")

        # Save repo name to team for webhook lookup
        if team.github_repo_name != repo_name:
            team.github_repo_name = repo_name
            team.save(update_fields=['github_repo_name'])

        return build_clone_url(repo_name)


github_service = GitHubService()


def trigger_git_export_if_enabled(team, commit_message: str | None = None) -> bool:
    """Trigger git export for a team if git sync is enabled.

    This is a fire-and-forget helper - it logs errors but doesn't raise them
    since git export is a side effect that shouldn't block the main operation.

    Args:
        team: Team object (must have git_sync_enabled attribute)
        commit_message: Optional commit message for the git commit

    Returns:
        True if export was triggered, False otherwise
    """
    if not team.git_sync_enabled:
        Backend.debug(f"Git sync not enabled for team {team.id}, skipping auto-export")
        return False

    try:
        # Create GitHub repo (idempotent - returns existing if already exists)
        clone_url = github_service.create_repo(team)

        # Look up org-specific GitHub installation secret (if configured)
        org_config = OrgConfig.objects.filter(org_id=team.org_id).first()
        installation_secret = org_config.github_installation_id_secret_name if org_config else None

        # Trigger export job (Django → Git force push)
        response = jobs_client.sync_team_to_git(
            team_id=str(team.id),
            org_id=team.org_id,
            repo_clone_url=clone_url,
            commit_message=commit_message,
            installation_id_secret_name=installation_secret,
        )

        Backend.info(f"Auto git export triggered for team {team.id}, job_id: {response.get('job_id')}")
        return True

    except Exception as e:
        Backend.error(f"Failed to trigger auto git export for team {team.id}: {e}")
        return False
