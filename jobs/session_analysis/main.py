import os
import traceback
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Optional

import modal

from constants import READ_ALIAS_SUFFIX
from logger import GlobalLogger
from session_analysis.backfill import (
    backfill_custom_field_for_tickets as _backfill_custom_field,
)
from session_analysis.backfill_run import run_backfill
from session_analysis.pcc_backfill import (
    backfill_post_conversation_code as _backfill_pcc,
)
from session_analysis.session_models import (
    BackfillCustomFieldRequest,
    BackfillCustomFieldResponse,
    BackfillPCCRequest,
    BackfillPCCResponse,
    Medium,
    SessionAnalysisBackfillResponse,
    SessionAnalysisRequest,
)
from session_analysis.session_service import SessionAnalysisService
from session_analysis.stale_session_service import process_stale_sessions
from tracing_utils import add_span_attributes, trace_function
from utils.conditional_modal import conditional_modal
from utils.modal_image import GIT_CREDENTIAL_CMD, GITHUB_PAT_SECRET

app = modal.App('session-analysis')

secrets = [
    modal.Secret.from_name("aws-env-secrets")
]

# Build image manually (not using create_base_jobs_image) because ffmpeg is needed
jobs_dir = Path(__file__).parent.parent
shared_dir = jobs_dir.parent / "shared"

image = (
    modal.Image.debian_slim()
    .apt_install("ffmpeg", "git")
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
)

# We only have one proxy on prod environment
SESSION_ANALYSIS_PROXY: Optional[modal.Proxy] = None
if os.environ.get("ENV") == "prod":
    SESSION_ANALYSIS_PROXY = modal.Proxy.from_name("Sandbox")

@conditional_modal(
    app=app,
    image=image,
    secrets=secrets,
    timeout=600,  # 10 minutes
    proxy=SESSION_ANALYSIS_PROXY
)
@trace_function(span_name="session_analysis")
async def analyze_session(request: SessionAnalysisRequest):
    try:
        # Extract org_id from nested config
        org_id = request.config.get("org_id")
        
        # Add span attributes for tracing
        add_span_attributes(
            call_id=request.id,
            org_id=org_id or "unknown",
            medium=request.medium.value if request.medium else "unknown",
            job_type="session_analysis",
            index=request.es_index,
        )

        GlobalLogger.set_context(
            call_id=request.id,
            org_id=org_id,
            medium=request.medium.value if request.medium else None,
            job_type="session_analysis",
            index=request.es_index
        )
        GlobalLogger.info(f"Starting session analysis for conversation ID: {request.id}")
        GlobalLogger.debug(f"Session analysis request payload: {request.model_dump_json()}")
        await SessionAnalysisService.run(request)
        GlobalLogger.info(f"Completed session analysis for conversation ID: {request.id}")
        return {"status": "success", "conversation_id": request.id}
    except Exception as e:
        error_msg = f"Error in session analysis job: {str(e)}"
        GlobalLogger.error(f"{error_msg}\nTraceback: {traceback.format_exc()}")
        return {"status": "error", "message": error_msg, "conversation_id": request.id}

# -----------------------------------------------------------------------------
# Session Analysis Backfill
# -----------------------------------------------------------------------------

@conditional_modal(
    app=app,
    image=image,
    secrets=secrets,
    timeout=24 * 3600  # 24 hour timeout
)
async def backfill_session_analysis(
    org_id: str,
    query: dict,
    index: str,
    max_docs: int,
    medium: Medium
) -> SessionAnalysisBackfillResponse:
    """
    Backfill session analysis for documents matching the query.
    
    Args:
        org_id: Organization ID (for logging)
        query: Elasticsearch query dict
        index: Elasticsearch index pattern
        max_docs: Maximum documents to process
        medium: Medium.CALL or Medium.CHAT
    
    Returns:
        SessionAnalysisBackfillResponse with summary
    """
    GlobalLogger.set_context(org_id=org_id, job_type="session_analysis_backfill", medium=medium.value)
    GlobalLogger.info(f"Starting {medium.value} session analysis backfill for org={org_id}, index={index}")
    
    return await run_backfill(
        index=index,
        query=query,
        medium=medium,
        max_docs=max_docs
    )

# -----------------------------------------------------------------------------
# Cron job functions for session analysis backfill
# -----------------------------------------------------------------------------

@conditional_modal(
    app=app,
    image=image,
    secrets=secrets,
    timeout=1800,  # 30 minutes
    schedule=modal.Cron("*/30 * * * *")  # Run every 30 minutes
)
async def session_analysis_backfill():
    """Cron job that runs voice session analysis backfill every 30 minutes."""
    # Only run in production
    if os.environ.get('ENV') != 'prod':
        return {"status": "skipped", "reason": "Not running in production environment"}
    
    # Calculate time window (30 min to 1.5 hour lookback)
    # Start 30 min ago to give real-time session analysis time to complete
    end_timestamp = int((datetime.now() - timedelta(minutes=30)).timestamp() * 1000)
    start_timestamp = int((datetime.now() - timedelta(hours=1, minutes=30)).timestamp() * 1000)
    
    GlobalLogger.info(f"Starting voice session analysis backfill cron: {start_timestamp} to {end_timestamp}")
    
    return await run_backfill(
        index=f"calls_*{READ_ALIAS_SUFFIX}",
        query={
            "query": {
                "bool": {
                    "must": [
                        {"range": {"finished_at": {"gte": start_timestamp, "lte": end_timestamp}}},
                        {"terms": {"status": ["agent_ended", "user_ended", "failed", "transferred"]}}
                    ],
                    "must_not": [
                        {"exists": {"field": "session_analysis"}}
                    ]
                }
            }
        },
        medium=Medium.CALL,
        max_docs=1000
    )


# =============================================================================
# Stale Chat Session Cleanup (per-agent timeout, hourly)
# =============================================================================

@conditional_modal(
    app=app,
    image=image,
    secrets=secrets,
    timeout=2700,  # 45 minutes
    schedule=modal.Cron("0 * * * *")  # Run every hour
)
async def close_stale_chat_sessions() -> Dict:
    """Hourly cron to close stale chat sessions (REST, WhatsApp, SMS, Email).
    
    Uses per-agent stale_session_timeout_minutes from ChatConfig.
    Processes each agent individually, respecting their configured timeout.
    Closes sessions via the agents service internal endpoint.
    
    Replaces the old schedule_chat_stale_session_backfill which used org-level
    whatsapp_session_window_hours. This new approach is more flexible (per-agent),
    more frequent (hourly), and covers all ChatSession channels.
    """
    # Only run in production
    if os.environ.get('ENV') != 'prod':
        return {"status": "skipped", "reason": "Not running in production environment"}
    
    return await process_stale_sessions()


# -----------------------------------------------------------------------------
# Post Conversation Code Backfill
# -----------------------------------------------------------------------------

@conditional_modal(
    app=app,
    image=image,
    secrets=secrets,
    timeout=24 * 3600  # 24 hour timeout
)
async def backfill_post_conversation_code(
    request: BackfillPCCRequest,
) -> BackfillPCCResponse:
    """
    Backfill post conversation code for historical conversations.

    This function queries Elasticsearch for conversations matching the provided filters,
    executes the post conversation code for each conversation, and returns a summary of results.
    """
    return await _backfill_pcc(request)


# -----------------------------------------------------------------------------
# Custom Field Backfill
# -----------------------------------------------------------------------------

@conditional_modal(
    app=app,
    image=image,
    secrets=secrets,
    timeout=3600  # 1 hour timeout
)
async def backfill_custom_field_for_tickets(
    request: BackfillCustomFieldRequest,
) -> BackfillCustomFieldResponse:
    """
    Backfill a custom field across multiple tickets.

    This function queries Elasticsearch for tickets, extracts the target custom field,
    and updates the documents with the extracted values.
    """
    return await _backfill_custom_field(request)
