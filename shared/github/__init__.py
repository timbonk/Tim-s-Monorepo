"""Shared GitHub App authentication utilities and API helpers.

This module provides core GitHub App authentication logic used by both
giga_support (Django) and jobs (Modal) services, plus lightweight API helpers.
"""

import logging
import os
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path

import jwt
import requests

from shared.utils.vault import get_secret

logger = logging.getLogger(__name__)

GITHUB_API = "https://api.github.com"
GITHUB_ORG = "Giga-customers"

# Default secret name for installation ID (used when no org-specific override)
DEFAULT_INSTALLATION_ID_SECRET = "GITHUB_APP_INSTALLATION_ID"

# GitHub API request timeout
GITHUB_API_TIMEOUT_SECONDS = 30

# GitHub App JWT timing configuration
# Issued slightly in the past to account for clock skew between client and GitHub servers
JWT_LEEWAY_SECONDS = 60
# JWT tokens expire after 10 minutes per GitHub App requirements
JWT_EXPIRY_SECONDS = 540  # 9 minutes (10 min max, use 9 for safety margin)

# GitHub installation tokens expire after ~1 hour
# Refresh tokens 5 minutes early to avoid edge cases where token expires mid-request
TOKEN_REFRESH_BUFFER_SECONDS = 300

# Module-level token cache, keyed by installation_id_secret_name
# Note: Cache is process-local - not shared across Django workers or Modal containers
_token_cache: dict[str, tuple[str, float]] = {}  # {secret_name: (token, expires_at)}


def get_github_token(installation_id_secret_name: str | None = None) -> str:
    """Get GitHub installation token (cached, auto-refreshes).

    Args:
        installation_id_secret_name: Secret key name for installation ID.
            If None, uses default "GITHUB_APP_INSTALLATION_ID".
            Pass org-specific secret names for multi-org support.
            Example: "GITHUB_INSTALLATION_ID_a1b2c3d4" (using org_id)

    Returns:
        GitHub installation access token.
    """
    secret_name = installation_id_secret_name or DEFAULT_INSTALLATION_ID_SECRET

    # Check cache for this specific installation
    if secret_name in _token_cache:
        token, expires_at = _token_cache[secret_name]
        # Return cached token if still valid (with buffer to avoid expiry mid-request)
        if time.time() < expires_at - TOKEN_REFRESH_BUFFER_SECONDS:
            return token

    # Fetch credentials - app_id and private_key are global, installation_id varies
    app_id = get_secret("GITHUB_APP_ID")
    private_key = get_secret("GITHUB_APP_PRIVATE_KEY")
    installation_id = get_secret(secret_name)

    # Generate JWT with clock skew tolerance
    now = int(time.time())
    app_jwt = jwt.encode(
        {"iat": now - JWT_LEEWAY_SECONDS, "exp": now + JWT_EXPIRY_SECONDS, "iss": app_id},
        private_key,
        algorithm="RS256",
    )

    logger.info("Fetching GitHub installation token for %s", secret_name)

    # Exchange JWT for installation token
    resp = requests.post(
        f"{GITHUB_API}/app/installations/{installation_id}/access_tokens",
        headers={
            "Authorization": f"Bearer {app_jwt}",
            "Accept": "application/vnd.github+json",
        },
        timeout=GITHUB_API_TIMEOUT_SECONDS,
    )
    resp.raise_for_status()

    data = resp.json()
    token = data["token"]
    expires_at = datetime.fromisoformat(
        data["expires_at"].replace("Z", "+00:00")
    ).timestamp()

    # Cache the token keyed by secret name
    _token_cache[secret_name] = (token, expires_at)

    return token


def get_authenticated_clone_url(
    clone_url: str,
    installation_id_secret_name: str | None = None,
) -> str:
    """Add GitHub token to clone URL for authentication.

    Converts: https://github.com/org/repo.git
    To: https://x-access-token:{token}@github.com/org/repo.git

    Args:
        clone_url: GitHub HTTPS clone URL.
        installation_id_secret_name: Optional org-specific secret name.
    """
    token = get_github_token(installation_id_secret_name)
    return clone_url.replace("https://", f"https://x-access-token:{token}@")


def build_clone_url(repo_name: str, org: str = GITHUB_ORG) -> str:
    """Build GitHub HTTPS clone URL for a repository.

    Args:
        repo_name: Repository name (without org prefix).
        org: GitHub organization (defaults to Giga-customers).

    Returns:
        Clone URL in format: https://github.com/{org}/{repo_name}.git
    """
    return f"https://github.com/{org}/{repo_name}.git"


def build_team_repo_info(team, org: str = GITHUB_ORG) -> dict:
    """Build GitHub repository info dict for a team.

    Args:
        team: Team instance with github_repo_name and created_at attributes.
        org: GitHub organization (defaults to Giga-customers).

    Returns:
        Dict with repo_name, clone_url_https, clone_url_ssh, and created_at or message.
        Returns None values if team doesn't have a GitHub repo yet.
    """
    if team.github_repo_name:
        return {
            "repo_name": team.github_repo_name,
            "clone_url_https": build_clone_url(team.github_repo_name, org),
            "clone_url_ssh": f"git@github.com:{org}/{team.github_repo_name}.git",
            "created_at": team.created_at.isoformat(),
        }
    return {
        "repo_name": None,
        "clone_url_https": None,
        "clone_url_ssh": None,
        "message": "Repository will be created on first git sync",
    }


def get_github_headers(installation_id_secret_name: str | None = None) -> dict:
    """Get headers for GitHub API requests.

    Args:
        installation_id_secret_name: Optional org-specific secret name.
    """
    return {
        "Authorization": f"Bearer {get_github_token(installation_id_secret_name)}",
        "Accept": "application/vnd.github+json",
    }


def redact_token_from_url(text: str) -> str:
    """Redact GitHub tokens from text to prevent credential exposure in logs.

    Replaces tokens in URLs like https://x-access-token:TOKEN@github.com/...
    with https://x-access-token:[REDACTED]@github.com/...
    """
    return re.sub(r"(https://x-access-token:)[^@]+(@)", r"\1[REDACTED]\2", text)


CHECK_RUN_NAME = "Giga Deploy"


def create_check_run(
    owner: str,
    repo: str,
    head_sha: str,
    installation_id_secret_name: str | None = None,
    details_url: str | None = None,
) -> int | None:
    """Create a GitHub check run in 'in_progress' state.

    Returns the check_run_id on success, None on any failure.
    Never raises — failures are logged as warnings.
    """
    try:
        url = f"{GITHUB_API}/repos/{owner}/{repo}/check-runs"
        body: dict = {
            "name": CHECK_RUN_NAME,
            "head_sha": head_sha,
            "status": "in_progress",
            "started_at": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        if details_url:
            body["details_url"] = details_url
        resp = requests.post(
            url,
            headers=get_github_headers(installation_id_secret_name),
            json=body,
            timeout=GITHUB_API_TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
        check_run_id = resp.json()["id"]
        logger.info("Created check run %s for %s/%s@%s", check_run_id, owner, repo, head_sha[:8])
        return check_run_id
    except Exception:
        logger.warning("Failed to create check run for %s/%s@%s", owner, repo, head_sha[:8], exc_info=True)
        return None


def update_check_run(
    owner: str,
    repo: str,
    check_run_id: int,
    conclusion: str,
    summary: str,
    installation_id_secret_name: str | None = None,
) -> None:
    """Update a GitHub check run to completed with conclusion and summary.

    Never raises — failures are logged as warnings.
    """
    try:
        url = f"{GITHUB_API}/repos/{owner}/{repo}/check-runs/{check_run_id}"
        body = {
            "status": "completed",
            "conclusion": conclusion,
            "completed_at": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
            "output": {
                "title": CHECK_RUN_NAME,
                "summary": summary,
            },
        }
        resp = requests.patch(
            url,
            headers=get_github_headers(installation_id_secret_name),
            json=body,
            timeout=GITHUB_API_TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
        logger.info("Updated check run %s to %s for %s/%s", check_run_id, conclusion, owner, repo)
    except Exception:
        logger.warning("Failed to update check run %s for %s/%s", check_run_id, owner, repo, exc_info=True)


class GitRepo:
    """Lightweight wrapper around git CLI operations for a local repo."""

    def __init__(self, path: str | Path, env: dict | None = None) -> None:
        self._path = Path(path)
        self._env = env or os.environ.copy()

    @classmethod
    def clone(cls, url: str, dest: str | Path, env: dict | None = None, depth: int | None = None) -> "GitRepo | None":
        """Clone a repository. Returns None if clone fails because repo doesn't exist.
        
        Raises RuntimeError for other clone failures (network errors, auth failures, etc.)
        to prevent misinterpretation as "repo doesn't exist".
        """
        git_env = env or os.environ.copy()
        args = ["git", "clone"]
        if depth:
            args.extend(["--depth", str(depth)])
        args.extend([url, str(dest)])
        result = subprocess.run(args, env=git_env, capture_output=True, text=True)
        if result.returncode == 0:
            return cls(dest, env=git_env)
        
        # Check if error is specifically "repository not found"
        error_msg = (result.stderr or "").lower()
        if "not found" in error_msg or "does not exist" in error_msg:
            return None
        
        # For other errors (network, auth, etc.), raise exception to prevent
        # caller from assuming repo doesn't exist and force-pushing over history
        stderr_redacted = redact_token_from_url(result.stderr or "")
        raise RuntimeError(f"Git clone failed (not due to missing repo): {stderr_redacted}")

    def has_commits(self) -> bool:
        """Check if the repo has any commits."""
        return self._run(["git", "rev-parse", "HEAD"]).returncode == 0

    def clear_working_tree(self) -> None:
        """Remove all files/dirs except .git to prepare for fresh content."""
        for item in self._path.iterdir():
            if item.name == ".git":
                continue
            # Check symlink first - is_dir() follows symlinks and returns True for symlinks to directories
            if item.is_symlink():
                item.unlink()
            elif item.is_dir():
                import shutil
                shutil.rmtree(item)
            else:
                item.unlink()

    def _run(self, args: list[str], check: bool = False) -> subprocess.CompletedProcess:
        result = subprocess.run(
            args,
            cwd=self._path,
            env=self._env,
            capture_output=True,
            text=True,
        )
        if check and result.returncode != 0:
            stderr = redact_token_from_url(result.stderr or "")
            stdout = redact_token_from_url(result.stdout or "")
            detail = stderr or stdout or "unknown error"
            raise RuntimeError(f"Git command failed: {' '.join(args)}: {detail}")
        return result

    def init(self, default_branch: str = "main") -> None:
        result = self._run(["git", "init", "-b", default_branch])
        if result.returncode == 0:
            return
        result = self._run(["git", "init"])
        if result.returncode != 0:
            raise RuntimeError(f"Failed to init repository: {result.stderr}")
        # Use symbolic-ref for empty repos (checkout -b requires a valid HEAD commit)
        symbolic_ref = self._run(["git", "symbolic-ref", "HEAD", f"refs/heads/{default_branch}"])
        if (
            symbolic_ref.returncode != 0
            and "already exists" not in symbolic_ref.stderr.lower()
        ):
            raise RuntimeError(f"Failed to set {default_branch} branch: {symbolic_ref.stderr}")

    def add_remote(self, name: str, url: str) -> None:
        result = self._run(["git", "remote", "add", name, url])
        if result.returncode != 0:
            raise RuntimeError(f"Failed to add git remote: {redact_token_from_url(result.stderr)}")

    def configure_user(self, name: str, email: str) -> None:
        self._run(["git", "config", "user.name", name], check=True)
        self._run(["git", "config", "user.email", email], check=True)

    def add_all(self) -> None:
        self._run(["git", "add", "-A"], check=True)

    def status_porcelain(self) -> str:
        result = self._run(["git", "status", "--porcelain"], check=True)
        return result.stdout

    def head_commit_info(self) -> tuple[str, str]:
        """Get the HEAD commit hash and subject line.

        Returns:
            Tuple of (full_hash, subject_line)
        """
        result = self._run(["git", "log", "-1", "--format=%H%n%s"], check=True)
        lines = result.stdout.strip().split('\n', 1)
        commit_hash = lines[0] if lines else ""
        subject = lines[1] if len(lines) > 1 else ""
        return commit_hash, subject

    def commit(self, message: str) -> None:
        self._run(["git", "commit", "-m", message], check=True)

    def push(
        self,
        remote: str = "origin",
        refspec: str = "HEAD:main",
        force: bool = False,
        set_upstream: bool = False,
    ) -> subprocess.CompletedProcess:
        args = ["git", "push"]
        if force:
            args.append("--force")
        if set_upstream:
            args.append("-u")
        args.extend([remote, refspec])
        return self._run(args)
