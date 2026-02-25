import os
import subprocess
import time
import traceback
from pathlib import Path

import modal
from shared.github import (
    GitRepo,
    get_authenticated_clone_url,
    redact_token_from_url,
    update_check_run,
)

from clients.giga_support import giga_support_client
from git_build_commit.models import GitBuildCommitRequest
from git_sync.comparator import ChangeDetector
from git_sync.main import sync_to_git_impl, temp_git_directory
from git_sync.models import GitSyncRequest
from git_sync.serializers import RepoSerializer
from logger import GlobalLogger
from tracing_utils import add_span_attributes, get_modal_job_id, get_trace_id, trace_function
from utils.conditional_modal import conditional_modal
from utils.modal_image import GIT_CREDENTIAL_CMD, GITHUB_PAT_SECRET

app = modal.App("git-build-commit")

secrets = [modal.Secret.from_name("aws-env-secrets")]

# Build image manually (not using create_base_jobs_image) to control order:
# 1. Install Node.js first (before apt sources are modified)
# 2. Then install Python requirements
jobs_dir = Path(__file__).parent.parent
shared_dir = jobs_dir.parent / "shared"

image = (
    modal.Image.debian_slim()
    .apt_install("git", "curl", "ca-certificates")
    .run_commands(
        "bash -c 'set -o pipefail && curl -fsSL https://deb.nodesource.com/setup_24.x | bash -'"
    )
    .apt_install("nodejs")
    # Copy shared package
    .add_local_dir(str(shared_dir), remote_path="/opt/shared", copy=True)
    # Copy requirements.txt
    .add_local_file(
        str(jobs_dir / "requirements.txt"), remote_path="/tmp/requirements.txt", copy=True
    )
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


def _build_check_run_summary(result: dict) -> str:
    """Build a markdown summary for a GitHub check run from a job result dict."""
    if result.get("status") != "success":
        error_msg = result.get("message", "Unknown error")
        return f"### Deployment Failed\n\n```\n{error_msg}\n```"

    summary_data = result.get("summary")

    # No changes detected
    if not summary_data or summary_data.get("unchanged"):
        return "### Deployment Summary\n\nNo changes detected."

    # Build resource table from import summary
    rows = []
    resource_keys = [
        ("agents_created", "Agents"),
        ("shared_policies_created", "Shared Policies"),
        ("shared_code_created", "Shared Code"),
        ("actions_created", "Actions"),
        ("test_cases_created", "Test Cases"),
    ]
    for key, label in resource_keys:
        count = summary_data.get(key, 0)
        if count:
            rows.append(f"| {label} | {count} |")

    # Build error section (rendered for both "no rows" and "has rows" cases)
    errors = summary_data.get("errors", [])
    error_section = ""
    if errors:
        error_lines = "\n".join(
            f"- {e.get('type', '?')}:{e.get('id', '?')} — {e.get('error', 'unknown')}"
            for e in errors
        )
        error_section = f"\n\n**Errors:**\n{error_lines}"

    if not rows:
        return f"### Deployment Summary\n\nNo resources imported.{error_section}"

    table = "| Resource | Count |\n|----------|-------|\n" + "\n".join(rows)
    return f"### Deployment Summary\n\n{table}{error_section}"


@conditional_modal(
    app=app,
    image=image,
    secrets=secrets,
    timeout=300,  # 5 minutes
)
@trace_function(span_name="build_git_commit")
async def build_git_commit(request: GitBuildCommitRequest) -> dict:
    """Process a git commit by cloning the GitHub repository and importing to Django.

    Args:
        request: GitBuildCommitRequest with repository and commit details

    Returns:
        dict with status and message
    """
    try:
        result = await _build_git_commit_impl(request)
    except Exception as exc:
        safe_error = redact_token_from_url(str(exc))
        safe_traceback = redact_token_from_url(traceback.format_exc())
        GlobalLogger.error(
            f"Unhandled error in build_git_commit wrapper: {safe_error}\nTraceback: {safe_traceback}"
        )
        if request.check_run_id and request.repo_owner:
            update_check_run(
                owner=request.repo_owner,
                repo=request.repository_name,
                check_run_id=request.check_run_id,
                conclusion="failure",
                summary=(
                    "### Deployment Failed\n\n"
                    "Unexpected error while processing deployment. "
                    "No actionable deployment results were produced."
                ),
                installation_id_secret_name=request.installation_id_secret_name,
            )
        raise

    # Update GitHub check run (non-blocking)
    if request.check_run_id and request.repo_owner:
        has_errors = bool(result.get("summary", {}).get("errors"))
        if result.get("status") != "success":
            conclusion = "failure"
        elif has_errors:
            conclusion = "failure"
        else:
            conclusion = "success"
        summary = _build_check_run_summary(result)
        update_check_run(
            owner=request.repo_owner,
            repo=request.repository_name,
            check_run_id=request.check_run_id,
            conclusion=conclusion,
            summary=summary,
            installation_id_secret_name=request.installation_id_secret_name,
        )

    return result


async def _build_git_commit_impl(request: GitBuildCommitRequest) -> dict:
    """Core implementation of git build commit processing."""
    try:
        job_id = get_modal_job_id()
        org_id = request.org_id
        team_id = request.repository_id

        clone_url = get_authenticated_clone_url(
            request.clone_url, request.installation_id_secret_name
        )
        git_env = os.environ.copy()

        add_span_attributes(
            repository_name=request.repository_name,
            commit_id=request.commit_id,
            job_type="git_build_commit",
            job_id=job_id or "local",
            org_id=org_id or "unknown",
            team_id=team_id or "unknown",
        )

        GlobalLogger.set_context(
            repository_name=request.repository_name,
            commit_id=request.commit_id,
            job_type="git_build_commit",
            job_id=job_id,
            trace_id=get_trace_id(),
        )
        GlobalLogger.info(
            f"Building git commit: repo={request.repository_name}, branch={request.branch_name}, commit={request.commit_id}"
        )

        branch = request.branch_name

        with temp_git_directory(f"git_build_commit_{request.repository_name}_") as temp_dir:
            # Clone the repository with the specific branch
            cmd = ["git", "clone", "--branch", branch, clone_url, temp_dir]
            clone_result = subprocess.run(
                cmd, env={**os.environ, **git_env}, capture_output=True, text=True
            )

            if clone_result.returncode != 0:
                GlobalLogger.error(
                    f"Failed to clone repository (exit code {clone_result.returncode})"
                )
                return {
                    "status": "error",
                    "message": "Failed to clone repository",
                }

            # Checkout the specific commit
            GlobalLogger.info(f"Checking out commit: {request.commit_id}")
            checkout_result = subprocess.run(
                ["git", "checkout", request.commit_id],
                cwd=temp_dir,
                env=git_env,
                capture_output=True,
                text=True,
            )

            if checkout_result.returncode != 0:
                GlobalLogger.error(
                    f"Failed to checkout commit {request.commit_id} (exit code {checkout_result.returncode})"
                )
                return {
                    "status": "error",
                    "message": f"Failed to checkout commit {request.commit_id}",
                }

            GlobalLogger.info(
                f"Successfully cloned {request.repository_name}@{branch} at {request.commit_id}"
            )

            # Get commit hash and message using GitRepo helper
            repo = GitRepo(temp_dir, env=git_env)
            git_commit_hash, original_commit_message = repo.head_commit_info()
            GlobalLogger.info(
                f"Git commit: {git_commit_hash[:8]} - {original_commit_message[:50]}{'...' if len(original_commit_message) > 50 else ''}"
            )

            # Read repository contents using the importer
            GlobalLogger.info("Reading repository contents...")
            read_start = time.perf_counter()
            try:
                import_data = RepoSerializer(temp_dir).read_all()

                # Add git commit hash to all agents as commit_message
                for agent_data in import_data.get("agents", []):
                    if "commit_message" not in agent_data or not agent_data["commit_message"]:
                        agent_data["commit_message"] = (
                            f"Imported from git commit {git_commit_hash[:8]}"
                        )
                read_duration_s = time.perf_counter() - read_start
                GlobalLogger.info(
                    f"Read repository in {read_duration_s:.2f}s: "
                    f"{len(import_data.get('agents', []))} agents, "
                    f"{len(import_data.get('shared_policies', []))} shared policies, "
                    f"{len(import_data.get('shared_code', []))} shared code, "
                    f"{len(import_data.get('actions', []))} actions"
                )

                if import_data.get("errors"):
                    GlobalLogger.warning(f"Read errors: {import_data['errors']}")

            except Exception as e:
                GlobalLogger.error(f"Failed to read repository contents: {e}")
                return {
                    "status": "error",
                    "message": f"Failed to read repository contents: {e}",
                }

            # Check if there's anything to import
            if (
                not import_data.get("agents")
                and not import_data.get("shared_policies")
                and not import_data.get("shared_code")
                and not import_data.get("test_cases")
                and not import_data.get("actions")
            ):
                GlobalLogger.warning("No agents or shared resources found in repository")
                return {
                    "status": "success",
                    "message": f"No agents or shared resources found in {request.repository_name}@{branch}",
                }

            # Detect changes to enable selective import
            try:
                GlobalLogger.info("Fetching current state for change detection...")
                current_state = await giga_support_client.get_current_state(team_id)

                detector = ChangeDetector()
                change_results = detector.detect_all_changes(import_data, current_state)
                change_summary = detector.get_change_summary(change_results)

                # Log what's being filtered
                total_unchanged = sum(
                    counts.get("unchanged", 0) for counts in change_summary.values()
                )
                total_new = sum(counts.get("new", 0) for counts in change_summary.values())
                total_changed = sum(counts.get("changed", 0) for counts in change_summary.values())

                GlobalLogger.info(
                    f"Change detection: {total_new} new, {total_changed} changed, "
                    f"{total_unchanged} unchanged (skipping)"
                )

                # Filter to only entities that need updating
                filtered_data = detector.filter_changed_entities(change_results)

                # Preserve non-entity keys from import_data
                for key in import_data:
                    if key not in filtered_data:
                        filtered_data[key] = import_data[key]

                import_data = filtered_data

                # Check if anything remains to import after filtering
                if (
                    not import_data.get("agents")
                    and not import_data.get("shared_policies")
                    and not import_data.get("shared_code")
                    and not import_data.get("test_cases")
                    and not import_data.get("actions")
                ):
                    GlobalLogger.info("All entities unchanged - no import needed")
                    return {
                        "status": "success",
                        "message": f"No changes detected in {request.repository_name}@{branch}",
                        "summary": {"unchanged": total_unchanged},
                    }

            except Exception as e:
                # Change detection is an optimization - if it fails, fall back to full import
                GlobalLogger.warning(f"Change detection failed, proceeding with full import: {e}")

            # Import data into Django via giga_support API
            GlobalLogger.info("Importing data into database...")
            import_start = time.perf_counter()
            try:
                import_summary = await giga_support_client.import_team_data(
                    team_id=team_id,
                    org_id=org_id,
                    import_data=import_data,
                )
                import_duration_s = time.perf_counter() - import_start
                GlobalLogger.info(
                    f"Import completed in {import_duration_s:.2f}s: "
                    f"{import_summary.get('agents_created', 0)} agents created, "
                    f"{import_summary.get('shared_policies_created', 0)} shared policies created, "
                    f"{import_summary.get('shared_code_created', 0)} shared code created, "
                    f"{import_summary.get('actions_created', 0)} actions created"
                )

                if import_summary.get("errors"):
                    GlobalLogger.warning(f"Import errors: {import_summary['errors']}")

                # Log recomputation status
                recomputation = import_summary.get("recomputation", {})
                if recomputation.get("agents_queued") or recomputation.get("policies_queued"):
                    GlobalLogger.info(
                        f"Recomputation queued: {recomputation.get('agents_queued', 0)} agents, "
                        f"{recomputation.get('policies_queued', 0)} policies"
                    )

                # Re-export to git if:
                # 1. New IDs were generated (need to push IDs back to repo)
                # 2. Attachments were updated (sync agent-resource relationships)
                # BUT only if there were NO import errors - otherwise we'd delete unimported resources!
                newly_generated = import_summary.get("newly_generated_ids", {})
                import_errors = import_summary.get("errors", [])
                attachments_updated = import_summary.get("attachments_updated", False)

                has_new_ids = (
                    newly_generated.get("agents")
                    or newly_generated.get("shared_policies")
                    or newly_generated.get("shared_code")
                    or newly_generated.get("actions")
                    or newly_generated.get("test_cases")
                )
                needs_reexport = has_new_ids or attachments_updated

                if needs_reexport and import_errors:
                    GlobalLogger.warning(
                        f"Skipping re-export: {len(import_errors)} import error(s) occurred. "
                        f"Re-exporting would delete unimported resources from git."
                    )
                elif needs_reexport:
                    reasons = []
                    if has_new_ids:
                        reasons.append(
                            f"new IDs ({len(newly_generated.get('agents', []))} agents, "
                            f"{len(newly_generated.get('shared_policies', []))} policies, "
                            f"{len(newly_generated.get('shared_code', []))} code, "
                            f"{len(newly_generated.get('actions', []))} actions, "
                            f"{len(newly_generated.get('test_cases', []))} test cases)"
                        )
                    if attachments_updated:
                        reasons.append("attachments updated")

                    GlobalLogger.info(f"Triggering re-export: {', '.join(reasons)}...")
                    try:
                        # [NO-SYNC] tag prevents webhook from re-importing this commit
                        reexport_commit_message = (
                            f"[NO-SYNC] {original_commit_message} (+ generated IDs)"
                        )
                        sync_request = GitSyncRequest(
                            team_id=team_id,
                            org_id=org_id,
                            repo_clone_url=request.clone_url,
                            commit_message=reexport_commit_message,
                            installation_id_secret_name=request.installation_id_secret_name,
                        )
                        # `sync_to_git_impl` sets its own logger context (job_type="git_sync").
                        # Since we're calling it in-process, preserve our git_build_commit context.
                        with GlobalLogger.preserve_context():
                            sync_result = await sync_to_git_impl(sync_request)
                        GlobalLogger.info(
                            f"Re-export completed: {sync_result['status']} - {sync_result['message']}"
                        )
                    except Exception as e:
                        GlobalLogger.warning(f"Re-export failed (non-blocking): {e}")

            except Exception as e:
                GlobalLogger.error(f"Failed to import data into database: {e}")
                return {
                    "status": "error",
                    "message": f"Failed to import data into database: {e}",
                }

            s = import_summary
            error_list = s.get("errors", [])
            message = (
                f"{request.repository_name}@{branch}: "
                f"{s.get('agents_created', 0)} agents, {s.get('shared_policies_created', 0)} policies, "
                f"{s.get('shared_code_created', 0)} code, {s.get('actions_created', 0)} actions"
            )
            if error_list:
                failed = ", ".join(f"{e['type']}:{e['id']}" for e in error_list)
                message += f" | FAILED: {failed}"

            return {
                "status": "success",
                "message": message,
                "summary": import_summary,  # Include full summary for UI
            }

    except Exception as e:
        # Redact any tokens from error message and traceback to prevent credential exposure
        error_msg = f"Error building git commit: {redact_token_from_url(str(e))}"
        safe_traceback = redact_token_from_url(traceback.format_exc())
        GlobalLogger.error(f"{error_msg}\nTraceback: {safe_traceback}")
        return {
            "status": "error",
            "message": error_msg,
        }
