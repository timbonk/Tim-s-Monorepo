"""GitHub webhook handler for processing push events."""

import hashlib
import hmac
import json
import logging
import traceback

from fastapi import APIRouter, HTTPException, Request
from shared.github import create_check_run, update_check_run
from shared.utils.vault import get_secret

from clients.giga_support import giga_support_client
from git_build_commit.models import GitBuildCommitRequest
from utils.remote_modal_service import RemoteModalService

logger = logging.getLogger("jobs.webhooks.github")

router = APIRouter(prefix="/webhook", tags=["webhooks"])


def verify_github_signature(payload: bytes, signature: str, secret: str) -> bool:
    """Verify GitHub webhook signature using HMAC-SHA256."""
    if not signature or not signature.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


@router.post("/github")
async def github_webhook(request: Request):
    """Handle GitHub push webhooks.

    Triggered when a push is made to a team's GitHub repo.
    Spawns a git_build_commit job to import the changes.
    """
    try:
        # Verify webhook signature
        delivery_id = request.headers.get("X-GitHub-Delivery", "")
        event_type = request.headers.get("X-GitHub-Event", "")
        signature = request.headers.get("X-Hub-Signature-256", "")
        body = await request.body()

        webhook_secret = get_secret("GITHUB_WEBHOOK_SECRET")
        if not webhook_secret:
            logger.error("GITHUB_WEBHOOK_SECRET not configured")
            raise HTTPException(status_code=500, detail="Webhook secret not configured")
        if not verify_github_signature(body, signature, webhook_secret):
            logger.warning("Invalid GitHub webhook signature")
            raise HTTPException(status_code=401, detail="Invalid signature")

        payload = json.loads(body)

        # Extract repo info
        repo = payload.get("repository", {})
        repo_name = repo.get("name", "")
        repo_owner = repo.get("owner", {}).get("login", "")
        clone_url = repo.get("clone_url", "")
        commit_id = payload.get("after", "HEAD")
        ref = payload.get("ref", "")

        # Get the head commit message to check for [NO-SYNC] tag
        head_commit = payload.get("head_commit") or {}
        commit_message = head_commit.get("message") or ""

        logger.info(
            f"GitHub webhook received: delivery_id={delivery_id}, event_type={event_type}, "
            f"ref={ref}, repo={repo_name}, commit={commit_id[:8]}"
        )

        # Only handle push events to main branch
        if event_type != "push":
            logger.info(
                f"GitHub webhook ignored: delivery_id={delivery_id}, event_type={event_type}, spawn=false"
            )
            return {"status": "ignored", "reason": f"event_type={event_type}"}

        if ref != "refs/heads/main":
            logger.info(
                f"GitHub webhook ignored: delivery_id={delivery_id}, ref={ref}, repo={repo_name}, spawn=false"
            )
            return {"status": "ignored", "reason": f"ref={ref}"}

        # Skip commits with [NO-SYNC] tag to prevent re-import loops
        if "[NO-SYNC]" in commit_message.upper():
            logger.info(
                f"GitHub webhook ignored: delivery_id={delivery_id}, repo={repo_name}, "
                f"spawn=false, reason=[NO-SYNC] tag in commit message"
            )
            return {"status": "ignored", "reason": "[NO-SYNC] tag in commit message"}

        if not repo_name or not clone_url:
            raise HTTPException(status_code=400, detail="Missing repository info")

        # Look up team_id and org_id from repo name via giga_support
        try:
            team_info = await giga_support_client.get_team_by_github_repo(repo_name)
            team_id = team_info["team_id"]
            org_id = team_info["org_id"]
            git_sync_enabled = team_info.get("git_sync_enabled", False)
            installation_id_secret_name = team_info.get("installation_id_secret_name")
        except Exception as e:
            logger.warning(
                f"GitHub webhook ignored: delivery_id={delivery_id}, repo={repo_name}, "
                f"spawn=false, reason=unknown repo ({e})"
            )
            return {"status": "ignored", "reason": f"unknown repo: {repo_name}"}

        # Skip if git sync is disabled for this team
        if not git_sync_enabled:
            logger.info(
                f"GitHub webhook ignored: delivery_id={delivery_id}, repo={repo_name}, "
                f"team={team_id}, spawn=false, reason=git sync disabled"
            )
            return {"status": "ignored", "reason": "git sync disabled for team"}

        logger.info(
            f"GitHub webhook spawning job: delivery_id={delivery_id}, repo={repo_name}, "
            f"team={team_id}, commit={commit_id[:8]}, spawn=true"
        )

        # Create GitHub check run for immediate commit status feedback
        check_run_id = None
        if repo_owner:
            check_run_id = create_check_run(
                owner=repo_owner,
                repo=repo_name,
                head_sha=commit_id,
                installation_id_secret_name=installation_id_secret_name,
            )

        # Build request and spawn job
        build_request = GitBuildCommitRequest(
            repository_name=repo_name,
            repository_id=team_id,
            branch_name="main",
            commit_id=commit_id,
            clone_url=clone_url,
            org_id=org_id,
            installation_id_secret_name=installation_id_secret_name,
            check_run_id=check_run_id,
            repo_owner=repo_owner or None,
        )

        try:
            git_build_commit_service = RemoteModalService.lookup(
                "git-build-commit", "build_git_commit"
            )
            call = git_build_commit_service.spawn(build_request)
        except Exception:
            if check_run_id and repo_owner:
                update_check_run(
                    owner=repo_owner,
                    repo=repo_name,
                    check_run_id=check_run_id,
                    conclusion="failure",
                    summary="### Deployment Failed\n\n```\nFailed to spawn build job\n```",
                    installation_id_secret_name=installation_id_secret_name,
                )
            raise

        logger.info(
            f"GitHub webhook job submitted: delivery_id={delivery_id}, job_id={call.object_id}"
        )
        return {"job_id": call.object_id}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"GitHub webhook error: {e}\n{traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=str(e))
