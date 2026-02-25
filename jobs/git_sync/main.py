import os
import shutil
import tempfile
import time
import traceback
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import modal
from shared.github import GitRepo, get_authenticated_clone_url, redact_token_from_url
from shared.schemas.git_sync import SyncToGitResponse

from constants import GIT_SYNC_USER_EMAIL, GIT_SYNC_USER_NAME
from git_sync.file_generator import generate_file_tree
from git_sync.models import (
    GitSyncOperation,
    GitSyncRequest,
    GitSyncResponse,
    IncrementalSyncRequest,
)
from logger import GlobalLogger
from tracing_utils import add_span_attributes, get_modal_job_id, get_trace_id, trace_function
from utils.conditional_modal import conditional_modal
from utils.modal_image import GIT_CREDENTIAL_CMD, GITHUB_PAT_SECRET


@contextmanager
def temp_git_directory(prefix: str):
    """Context manager for temporary git directories with automatic cleanup."""
    temp_dir = tempfile.mkdtemp(prefix=prefix)
    GlobalLogger.info(f"Created temp directory: {temp_dir}")
    try:
        yield temp_dir
    finally:
        if os.path.exists(temp_dir):
            try:
                GlobalLogger.info(f"Cleaning up temp directory: {temp_dir}")
                shutil.rmtree(temp_dir)
            except Exception as e:
                GlobalLogger.error(f"Failed to cleanup temp directory: {e}")

app = modal.App('git-sync')

secrets = [
    modal.Secret.from_name("aws-env-secrets")
]

# Build image manually (not using create_base_jobs_image) to control order:
# 1. Install Node.js first (before apt sources are modified)
# 2. Then install Python requirements
jobs_dir = Path(__file__).parent.parent
shared_dir = jobs_dir.parent / "shared"

image = (
    modal.Image.debian_slim()
    .apt_install("git", "curl", "ca-certificates")
    .run_commands("bash -c 'set -o pipefail && curl -fsSL https://deb.nodesource.com/setup_24.x | bash -'")
    .apt_install("nodejs")
    # Copy shared package
    .add_local_dir(str(shared_dir), remote_path="/opt/shared", copy=True)
    # Copy requirements.txt
    .add_local_file(str(jobs_dir / "requirements.txt"), remote_path="/tmp/requirements.txt", copy=True)
    # Rewrite -e ../shared to -e /opt/shared and install
    .run_commands(
        GIT_CREDENTIAL_CMD,
        "sed 's|^-e  *\\(\\.\\./\\)*shared|-e /opt/shared|' /tmp/requirements.txt > /tmp/reqs.txt",
        "pip install -r /tmp/reqs.txt",
        "rm -f ~/.gitconfig",
        secrets=[GITHUB_PAT_SECRET],
    )
    # Copy server-blocknote to src/ subdirectory (matches cli.ts import path: ./src/index.ts)
    .add_local_dir("../workflows/frontend/lib/server-blocknote", "/app/blocknote/src", copy=True)
    # Overlay node_utils (cli.ts, package.json) at root
    .add_local_dir("node_utils", "/app/blocknote", copy=True)
    # Clean install to avoid cached tsx bundles
    .run_commands("cd /app/blocknote && rm -rf node_modules && npm install")
)


@conditional_modal(
    app=app,
    image=image,
    secrets=secrets,
    timeout=600  # 10 minutes
)
@trace_function(span_name="git_sync")
async def sync_to_git(request: GitSyncRequest) -> dict:
    """Modal wrapper for git sync.

    Keep this function thin so internal callers can call `sync_to_git_impl(...)`
    directly without needing Modal-specific invocation (e.g. `.local()`).
    """
    return await sync_to_git_impl(request)


async def sync_to_git_impl(request: GitSyncRequest) -> dict:
    """Core git sync logic.

    Sync team configurations to a GitHub repository.

    This job performs the following steps:
    1. Authenticates with GitHub using installation token
    2. Clones existing repo (preserves history) or initializes fresh for new repos
    3. Generates file tree with team config data via giga_support API
    4. Commits all changes
    5. Pushes to main branch (force only for new repos)

    Args:
        request: GitSyncRequest with team_id, org_id, repo_clone_url

    Returns:
        GitSyncResponse with status and message
    """
    try:
        overall_start = time.perf_counter()
        job_id = get_modal_job_id()
        add_span_attributes(
            team_id=request.team_id,
            org_id=request.org_id,
            job_type="git_sync",
            job_id=job_id or "local",
        )

        GlobalLogger.set_context(
            team_id=request.team_id,
            org_id=request.org_id,
            job_type="git_sync",
            job_id=job_id,
            trace_id=get_trace_id(),
        )
        GlobalLogger.info(f"Starting git sync for team: {request.team_id}")

        clone_url = get_authenticated_clone_url(request.repo_clone_url, request.installation_id_secret_name)
        git_env = os.environ.copy()

        with temp_git_directory(f"git_sync_{request.team_id}_") as temp_dir:
            # Shallow clone to preserve commit history (only need latest commit as parent)
            GlobalLogger.info("Cloning repository...")
            try:
                repo = GitRepo.clone(clone_url, temp_dir, env=git_env, depth=1)
            except RuntimeError as e:
                # Clone failed for reasons other than "repo doesn't exist" (network, auth, etc.)
                # Re-raise to prevent force-pushing over existing history
                raise Exception(f"Failed to clone repository (may exist with history): {redact_token_from_url(str(e))}")

            if repo is None:
                # Clone failed (repo doesn't exist yet) - init fresh
                GlobalLogger.info("Repository doesn't exist, initializing fresh...")
                repo = GitRepo(temp_dir, env=git_env)
                repo.init(default_branch="main")
                repo.add_remote("origin", clone_url)
                is_new_repo = True
            elif not repo.has_commits():
                # Clone succeeded but repo is empty - use cloned repo (already has origin)
                GlobalLogger.info("Repository empty, using cloned repo...")
                is_new_repo = True
            else:
                # Clone succeeded with commits - clear working tree, preserve history
                GlobalLogger.info("Cloned existing repository, preserving history")
                repo.clear_working_tree()
                is_new_repo = False

            repo.configure_user(GIT_SYNC_USER_NAME, GIT_SYNC_USER_EMAIL)

            # Generate file tree
            GlobalLogger.info("Generating file tree with team config data...")
            export_start = time.perf_counter()
            export_result = await generate_file_tree(
                team_id=request.team_id,
                org_id=request.org_id,
                output_dir=temp_dir
            )
            export_duration_s = time.perf_counter() - export_start
            export_errors = export_result.get("errors", [])
            GlobalLogger.info("File tree generation complete")
            GlobalLogger.info(f"Export+filesystem generation took {export_duration_s:.2f}s")

            # Commit changes
            GlobalLogger.info("Staging all changes...")
            repo.add_all()

            # Check if there are changes to commit
            if not repo.status_porcelain().strip():
                GlobalLogger.info("No changes to commit")
                return GitSyncResponse(
                    status="success",
                    message="No changes to sync",
                    team_id=request.team_id
                ).model_dump()

            commit_message = request.commit_message or f"Sync from Giga - {datetime.utcnow().isoformat()}"
            GlobalLogger.info(f"Committing changes: {commit_message}")
            repo.commit(commit_message)

            # Push to main (force only for new repos to preserve history)
            GlobalLogger.info(f"Pushing to main branch (force={is_new_repo})...")
            push_start = time.perf_counter()
            push_result = repo.push(force=is_new_repo)
            push_duration_s = time.perf_counter() - push_start
            GlobalLogger.info(f"Git push took {push_duration_s:.2f}s")

            # For new repos, we may need to push with -u flag
            if push_result.returncode != 0 and "no upstream branch" in push_result.stderr.lower():
                GlobalLogger.info("Setting upstream and pushing...")
                upstream_result = repo.push(set_upstream=True, force=is_new_repo)
                if upstream_result.returncode != 0:
                    raise Exception(f"Failed to push with upstream: {redact_token_from_url(upstream_result.stderr)}")
            elif push_result.returncode != 0:
                raise Exception(f"Failed to push to repository: {redact_token_from_url(push_result.stderr)}")

            GlobalLogger.info(f"Successfully synced team {request.team_id} to git")
            overall_duration_s = time.perf_counter() - overall_start
            GlobalLogger.info(f"Total git sync job took {overall_duration_s:.2f}s")

            # Build response message with error info if any
            if export_errors:
                message = f"Synced to git with {len(export_errors)} export error(s)"
            else:
                message = "Successfully synced to git"

            return GitSyncResponse(
                status="success",
                message=message,
                team_id=request.team_id
            ).model_dump()

    except Exception as e:
        # Redact any tokens from error message and traceback to prevent credential exposure
        error_msg = f"Error in git sync job: {redact_token_from_url(str(e))}"
        safe_traceback = redact_token_from_url(traceback.format_exc())
        GlobalLogger.error(f"{error_msg}\nTraceback: {safe_traceback}")
        return GitSyncResponse(
            status="error",
            message=error_msg,
            team_id=request.team_id
        ).model_dump()


@conditional_modal(
    app=app,
    image=image,
    secrets=secrets,
    timeout=300  # 5 minutes - incremental should be faster
)
@trace_function(span_name="incremental_git_sync")
async def incremental_sync_to_git(request: IncrementalSyncRequest) -> dict:
    """Modal wrapper for incremental git sync."""
    return await incremental_sync_impl(request)


async def incremental_sync_impl(request: IncrementalSyncRequest) -> dict:
    """Incremental git sync - sync only changed resources.

    Unlike full sync which fetches all team data, this syncs only
    the resources explicitly provided in the request.

    Args:
        request: IncrementalSyncRequest with resources to sync

    Returns:
        SyncToGitResponse dict with success status and commit info
    """
    from git_sync.repo_writer import (
        _remove_legacy_giga_sdk,
        _write_python_version,
        _write_requirements_txt,
    )
    from git_sync.serializers import RepoSerializer

    errors: list[str] = []

    try:
        overall_start = time.perf_counter()
        job_id = get_modal_job_id()
        add_span_attributes(
            team_id=request.team_id,
            org_id=request.org_id,
            job_type="incremental_git_sync",
            job_id=job_id or "local",
        )

        GlobalLogger.set_context(
            team_id=request.team_id,
            org_id=request.org_id,
            job_type="incremental_git_sync",
            job_id=job_id,
            trace_id=get_trace_id(),
        )

        if not request.resources:
            return SyncToGitResponse(
                success=True,
                message="No resources to sync",
            ).model_dump()

        GlobalLogger.info(
            f"Starting incremental sync for team {request.team_id} "
            f"with {len(request.resources)} resource(s)"
        )

        clone_url = get_authenticated_clone_url(
            request.repo_clone_url,
            request.installation_id_secret_name
        )
        git_env = os.environ.copy()

        with temp_git_directory(f"incr_sync_{request.team_id}_") as temp_dir:
            # Clone existing repo - incremental sync requires existing repo
            GlobalLogger.info("Cloning repository...")
            repo = GitRepo.clone(clone_url, temp_dir, env=git_env, depth=1)

            if repo is None or not repo.has_commits():
                # For new/empty repos, fall back to full sync
                return SyncToGitResponse(
                    success=False,
                    message="Repository is empty - use full sync for initial export",
                    errors=["Incremental sync requires existing repository content"],
                ).model_dump()

            repo.configure_user(GIT_SYNC_USER_NAME, GIT_SYNC_USER_EMAIL)
            serializer = RepoSerializer(temp_dir)

            # Process each resource
            for resource in request.resources:
                try:
                    resource_type = resource.resource_type.value
                    operation = resource.operation

                    if operation == GitSyncOperation.DELETE:
                        # Extract identifier from data
                        identifier = (
                            resource.data.get("git_name")
                            or resource.data.get("name")
                            or ""
                        )
                        if not identifier:
                            errors.append(
                                f"DELETE {resource_type}: missing identifier in data"
                            )
                            continue

                        deleted = serializer.delete_one(
                            resource_type, identifier, Path(temp_dir)
                        )
                        if not deleted:
                            errors.append(
                                f"DELETE {resource_type}/{identifier}: not found"
                            )

                    else:  # UPSERT
                        serializer.write_one(
                            resource_type, resource.data, Path(temp_dir)
                        )

                except Exception as e:
                    error_msg = f"{resource.operation.value} {resource.resource_type.value}: {e}"
                    GlobalLogger.error(error_msg)
                    errors.append(error_msg)

            # Backward compatibility: Remove old bundled giga/ SDK directory
            _remove_legacy_giga_sdk(Path(temp_dir))
            _write_requirements_txt(Path(temp_dir))
            _write_python_version(Path(temp_dir))

            # Commit and push
            repo.add_all()

            if not repo.status_porcelain().strip():
                GlobalLogger.info("No changes to commit")
                return SyncToGitResponse(
                    success=True,
                    message="No changes to sync",
                    errors=errors,
                ).model_dump()

            # Build commit message
            commit_message = request.commit_message
            if not commit_message:
                resource_summary = ", ".join(
                    f"{r.operation.value} {r.resource_type.value}"
                    for r in request.resources[:3]  # Limit to first 3
                )
                if len(request.resources) > 3:
                    resource_summary += f" +{len(request.resources) - 3} more"
                commit_message = f"Incremental sync: {resource_summary}"

            GlobalLogger.info(f"Committing: {commit_message}")
            repo.commit(commit_message)

            # Push
            GlobalLogger.info("Pushing to main branch...")
            push_result = repo.push()

            if push_result.returncode != 0:
                error = redact_token_from_url(push_result.stderr)
                raise Exception(f"Failed to push: {error}")

            # Get commit SHA
            commit_sha, _ = repo.head_commit_info()

            overall_duration_s = time.perf_counter() - overall_start
            GlobalLogger.info(
                f"Incremental sync complete in {overall_duration_s:.2f}s, "
                f"commit: {commit_sha[:8]}"
            )

            return SyncToGitResponse(
                success=True,
                commit_sha=commit_sha,
                message=f"Synced {len(request.resources)} resource(s)",
                errors=errors,
            ).model_dump()

    except Exception as e:
        error_msg = f"Incremental sync failed: {redact_token_from_url(str(e))}"
        safe_traceback = redact_token_from_url(traceback.format_exc())
        GlobalLogger.error(f"{error_msg}\nTraceback: {safe_traceback}")
        errors.append(error_msg)

        return SyncToGitResponse(
            success=False,
            message=error_msg,
            errors=errors,
        ).model_dump()
