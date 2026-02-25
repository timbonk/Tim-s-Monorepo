import json
import logging
import os
import traceback
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta

import modal
from fastapi import (
    FastAPI,
    File,
    Form,
    HTTPException,
    Request,
    Response,
    Security,
    UploadFile,
    status,
)
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from giga.validation import ValidationResponse
from modal.functions import FunctionCall
from shared.utils.http_client import HTTPClientManager
from shared.utils.vault import get_secret

from agent_policies.policy_models import PolicyUpdateRequest, PublishSharedPolicyRequest
from auth.auth import AuthError, validate_org_api_key, validate_user_token
from constants import READ_ALIAS_SUFFIX
from git_build_commit.models import GitBuildCommitRequest
from git_sync.models import GitSyncRequest, IncrementalSyncRequest
from ingest_kb_docs.kb_models import IngestionRequest, TaskStatus
from ingest_transcripts.models import GDriveIngestionRequest, IngestionJobRequest
from insights.insights_models import Insight, InsightPreviewRequest
from intents.intent_models import GenerateRequest as IntentsGenerateRequest
from litmus.litmus_models import RunTestsRequest as LitmusRunTestsRequest
from logger import GlobalLogger
from session_analysis.session_constants import MAX_CUSTOM_FIELD_BACKFILL
from session_analysis.session_models import (
    BackfillCustomFieldRequest,
    BackfillPCCRequest,
    Medium,
    SessionAnalysisBackfillRequest,
    SessionAnalysisRequest,
)
from tracing_utils import add_span_attributes, get_trace_id, trace_function
from ui_tests.models import RunSuiteRequest, RunTestsResponse
from ui_tests.models import RunTestsRequest as UIRunTestsRequest
from utils.domains import get_jobs_domain_for_modal
from utils.modal_image import create_base_jobs_image
from utils.remote_modal_service import (
    RemoteModalService,
    cancel_local_execution_job,
    get_local_execution_result,
)
from validation.service import ValidationService
from webhooks.github import router as github_webhook_router

app = modal.App("jobs")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Handle FastAPI lifespan events for proper resource cleanup."""
    yield
    # Cleanup on shutdown
    await HTTPClientManager.close_all()


is_local = os.environ.get("ENV") == "local"

fast_api_app = FastAPI(
    docs_url="/docs" if is_local else None,
    redoc_url="/redoc" if is_local else None,
    openapi_url="/openapi.json" if is_local else None,
    lifespan=lifespan,
)

# Define secrets
secrets = [modal.Secret.from_name("aws-env-secrets")]

security = HTTPBearer()

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("jobs")

API_TOKEN = get_secret("JOBS_API_TOKEN")
UNAUTHORIZED_MESSAGE = "Invalid or missing API token"


image = create_base_jobs_image()


async def verify_api_token(
    credentials: HTTPAuthorizationCredentials = Security(security),
):
    """Verify the API token from the Authorization header."""
    try:
        token = credentials.credentials
        if token != API_TOKEN:
            raise HTTPException(status_code=401, detail=UNAUTHORIZED_MESSAGE)
        return token
    except Exception:
        raise HTTPException(status_code=401, detail=UNAUTHORIZED_MESSAGE)


@fast_api_app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    # Print the validation errors details
    print(f"Validation Error: {exc.errors()}")
    try:
        # Try to get and print the original request body as JSON
        body = await request.json()
        print(
            f"Request body causing validation error: {body}, traceback: {traceback.format_exc()}"
        )
    except Exception:
        # If JSON parsing fails (e.g., invalid JSON format) print raw body
        raw_body = await request.body()
        print(
            f"Request body (raw) causing validation error: {raw_body}, traceback: {traceback.format_exc()}"
        )

    # Return the default 422 response
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": exc.errors()},
    )


@app.function(image=image, secrets=secrets, keep_warm=1)
# Modal-only: bind this ASGI app to the configured custom domain.
@modal.asgi_app(
    custom_domains=None if is_local else [get_jobs_domain_for_modal()]
)
def fastapi_app():
    return fast_api_app


@fast_api_app.get("/job/{job_id}")
async def get_job_status(job_id: str, token: str = Security(verify_api_token)):
    """Get the status of a job by its ID."""
    try:
        # Handle local execution job IDs
        if job_id.startswith("local-"):
            result = get_local_execution_result(job_id)

            if result["status"] == "success":
                job_output = result.get("result", {})
                return Response(status_code=200, content=json.dumps({
                    "status": TaskStatus.COMPLETED,
                    "message": job_output.get("message", "Job completed successfully"),
                    "summary": job_output.get("summary"),
                }))
            elif result["status"] == "error":
                error_message = str(result.get("message", "Unknown error occurred"))
                return Response(
                    status_code=200,
                    content=json.dumps(
                        {
                            "status": TaskStatus.FAILED,
                            "message": f"Local execution failed: {error_message}",
                        }
                    ),
                )
            elif result["status"] == "cancelled":
                return Response(
                    status_code=200,
                    content=json.dumps(
                        {
                            "status": TaskStatus.CANCELLED,
                            "message": "Local job cancelled successfully",
                        }
                    ),
                )
            elif result["status"] == "processing":
                return Response(
                    status_code=202,
                    content=json.dumps(
                        {
                            "status": TaskStatus.PROCESSING,
                            "message": "Local job is still processing",
                        }
                    ),
                )
            else:
                return Response(
                    status_code=404,
                    content=json.dumps(
                        {
                            "status": TaskStatus.NOT_FOUND,
                            "message": "Local job not found",
                        }
                    ),
                )

        # For actual Modal jobs
        function_call = FunctionCall.from_id(job_id)
        result = function_call.get(timeout=0)

        if result["status"] == "success":
            return Response(status_code=200, content=json.dumps({
                "status": TaskStatus.COMPLETED,
                "message": result.get("message", "Job completed successfully"),
                "summary": result.get("summary"),
            }))
        elif result["status"] == "error":
            error_message = str(result.get("message", "Unknown error occurred"))
            return Response(
                status_code=200,
                content=json.dumps(
                    {"status": TaskStatus.FAILED, "message": error_message}
                ),
            )

        # Unknown status; likely still processing
        return Response(
            status_code=202,
            content=json.dumps(
                {"status": TaskStatus.PROCESSING, "message": "Job is still processing"}
            ),
        )
    except modal.exception.RemoteError as e:
        # RemoteError is raised when the user function raised or call was cancelled
        error_message = str(e)
        if "cancelled" in error_message.lower():
            return Response(
                status_code=200,
                content=json.dumps(
                    {"status": TaskStatus.CANCELLED, "message": "Job was cancelled"}
                ),
            )
        return Response(
            status_code=200,
            content=json.dumps({"status": TaskStatus.FAILED, "message": error_message}),
        )
    except modal.exception.ExecutionError as e:
        # Occurs when the Modal function execution fails during runtime
        # Examples: out of memory, function crashed, or other runtime errors
        return Response(
            status_code=200,
            content=json.dumps({"status": TaskStatus.FAILED, "message": str(e)}),
        )
    except modal.exception.OutputExpiredError:
        # Occurs when trying to access results of a job that has been garbage collected
        # Modal only keeps job results for a limited time (typically 24 hours)
        return Response(
            status_code=404,
            content=json.dumps(
                {"status": TaskStatus.NOT_FOUND, "message": "Job result not found"}
            ),
        )
    except TimeoutError:
        # Occurs when the job is still running and hasn't completed within the timeout period
        # This is normal for long-running jobs
        return Response(
            status_code=202,
            content=json.dumps(
                {"status": TaskStatus.PROCESSING, "message": "Job is still processing"}
            ),
        )
    except Exception as e:
        # Unexpected errors: network issues, Modal service disruptions, or programming errors
        logger.error(
            f"Error getting job status: {str(e)}, traceback: {traceback.format_exc()}"
        )
        raise HTTPException(
            status_code=500,
            detail=json.dumps({"status": TaskStatus.FAILED, "message": str(e)}),
        )


@fast_api_app.post("/jobs/cancel/{job_id}")
async def cancel_job(job_id: str, token: str = Security(verify_api_token)):
    """Cancel a Modal job by job ID."""
    try:
        logger.info(f"cancelling job with ID: {job_id}")

        if job_id.startswith("local-"):
            if cancel_local_execution_job(job_id):
                return Response(
                    status_code=200,
                    content=json.dumps(
                        {
                            "status": TaskStatus.CANCELLED,
                            "message": "Local job cancelled successfully",
                        }
                    ),
                )

            return Response(
                status_code=400,
                content=json.dumps(
                    {"status": TaskStatus.NOT_FOUND, "message": "Local job not found"}
                ),
            )

        function_call = modal.FunctionCall.from_id(job_id)

        try:
            # does not throw when function already completed/cancelled
            function_call.cancel(terminate_containers=True)
            return Response(
                status_code=200,
                content=json.dumps(
                    {
                        "status": TaskStatus.CANCELLED,
                        "message": "Job cancelled successfully",
                    }
                ),
            )
        except modal.exception.NotFoundError:
            return Response(
                status_code=400,
                content=json.dumps(
                    {"status": TaskStatus.NOT_FOUND, "message": "Job not found"}
                ),
            )

    except Exception as e:
        logger.error(
            f"Error in cancel job endpoint: {str(e)}, traceback: {traceback.format_exc()}"
        )
        raise HTTPException(status_code=500, detail=str(e))


@fast_api_app.post("/ingest")
async def ingest_documents_endpoint(
    request: IngestionRequest, token: str = Security(verify_api_token)
):
    """Submit a document ingestion job."""
    try:
        ingest_docs_service = RemoteModalService.lookup(
            "ingest-kb-docs", "ingest_documents"
        )
        call = ingest_docs_service.spawn(request)
        return {"job_id": call.object_id}
    except Exception as e:
        logger.error(
            f"Error submitting ingestion job: {str(e)}, traceback: {traceback.format_exc()}"
        )
        raise HTTPException(status_code=500, detail=str(e))


@fast_api_app.post("/ingest/recordings/gdrive")
async def gdrive_ingestion_endpoint(request: Request):
    """Ingest recordings from Google Drive.

    Auth: Authorization: Bearer <org_api_key> (PropelAuth).
    Body (JSON): { folder_id, max_files? }
    Returns: { job_id }
    """
    try:
        # Validate auth via org API key
        auth_header = request.headers.get("Authorization")
        try:
            org_id = await validate_org_api_key(auth_header)
        except AuthError:
            raise HTTPException(status_code=401, detail="Unauthorized")

        # Parse body
        try:
            body = await request.json()
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid JSON body")

        folder_id = body.get("folder_id")
        max_files = body.get("max_files")

        if not folder_id:
            raise HTTPException(status_code=400, detail="folder_id is required")

        # Enqueue modal job
        svc = RemoteModalService.lookup("ingest-transcripts", "ingest_recordings")
        payload = {"org_id": org_id, "folder_id": folder_id}
        if isinstance(max_files, int) and max_files > 0:
            payload["max_files"] = max_files
        job_req = GDriveIngestionRequest(**payload)
        call = svc.spawn(job_req)
        return {"job_id": call.object_id}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            f"Error submitting gdrive connectivity job: {str(e)}, traceback: {traceback.format_exc()}"
        )
        raise HTTPException(status_code=500, detail=str(e))


@fast_api_app.post("/ingest/transcripts/human")
async def ingest_human_transcripts_endpoint(request: Request):
    """Submit NDJSON of human transcripts for ES updates.

    Auth: Authorization: Bearer <org_api_key> (PropelAuth). Returns job_id.
    Body: application/x-ndjson with one JSON per line.
    """
    try:
        # Validate auth via org API key
        auth_header = request.headers.get("Authorization")
        try:
            org_id = await validate_org_api_key(auth_header)
        except AuthError:
            raise HTTPException(status_code=401, detail="Unauthorized")

        # Read raw body
        raw = await request.body()
        ndjson_str = raw.decode("utf-8") if raw else ""
        if not ndjson_str.strip():
            raise HTTPException(status_code=400, detail="Empty body")

        # Minimal quick parse stats (optional)
        lines = [line for line in ndjson_str.split("\n") if line.strip()]
        accepted = 0
        parse_errors = 0
        import json as _json

        for line in lines:
            try:
                _json.loads(line)
                accepted += 1
            except Exception:
                parse_errors += 1

        # Enqueue job
        svc = RemoteModalService.lookup(
            "ingest-transcripts", "ingest_human_transcripts"
        )
        job_req = IngestionJobRequest(org_id=org_id, ndjson=ndjson_str)
        call = svc.spawn(job_req)

        return {
            "job_id": call.object_id,
            "accepted": accepted,
            "parse_errors": parse_errors,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            f"Error submitting transcripts ingest job: {str(e)}, traceback: {traceback.format_exc()}"
        )
        raise HTTPException(status_code=500, detail=str(e))


@fast_api_app.post("/update_policy")
async def update_policy_endpoint(
    request: PolicyUpdateRequest, token: str = Security(verify_api_token)
):
    """Submit a job to update the policy."""
    try:
        logger.info("Processing policy update")
        policy_update_service = RemoteModalService.lookup(
            "agent-policies", "update_policy"
        )
        call = policy_update_service.spawn(request)
        return {"job_id": call.object_id}

    except Exception as e:
        logger.error(
            f"Error submitting policy update job: {str(e)}, traceback: {traceback.format_exc()}"
        )
        raise HTTPException(status_code=500, detail=str(e))


@fast_api_app.post("/shared_policies/publish_compute")
async def publish_shared_policy_endpoint(
    request: PublishSharedPolicyRequest, token: str = Security(verify_api_token)
):
    """Submit a job to compute and persist version.computed for a shared policy version."""
    try:
        logger.info(
            f"Processing shared policy publish compute for version {request.version_id}"
        )
        publish_service = RemoteModalService.lookup(
            "agent-policies", "publish_shared_policy"
        )
        call = publish_service.spawn(request)
        return {"job_id": call.object_id}

    except Exception as e:
        logger.error(
            f"Error submitting publish compute job: {str(e)}, traceback: {traceback.format_exc()}"
        )
        raise HTTPException(status_code=500, detail=str(e))


@fast_api_app.post("/session_analysis/analyze")
async def analyze_session_endpoint(
    request: SessionAnalysisRequest, token: str = Security(verify_api_token)
):
    """Submit a session analysis job."""
    try:
        logger.info(f"Starting session analysis for conversation ID: {request.id}")
        session_analysis_service = RemoteModalService.lookup(
            "session-analysis", "analyze_session"
        )
        call = session_analysis_service.spawn(request)
        return {"job_id": call.object_id}
    except Exception as e:
        logger.error(
            f"Error submitting session analysis job: {str(e)}, traceback: {traceback.format_exc()}"
        )
        raise HTTPException(status_code=500, detail=str(e))


@fast_api_app.post("/litmus/run_tests")
async def run_litmus_tests_endpoint(
    request: LitmusRunTestsRequest, token: str = Security(verify_api_token)
):
    """Submit a litmus test run job."""
    try:
        logger.info(
            f"Starting litmus test run for agent config: {request.agent_config.system_prompt}"
        )
        litmus_service = RemoteModalService.lookup("litmus", "run_tests")
        call = litmus_service.spawn(request)
        return {"job_id": call.object_id}
    except Exception as e:
        logger.error(
            f"Error submitting litmus test run job: {str(e)}, traceback: {traceback.format_exc()}"
        )
        raise HTTPException(status_code=500, detail=str(e))


@fast_api_app.post("/insights/run")
async def run_insight_endpoint(
    request: Insight, token: str = Security(verify_api_token)
):
    """Submit a job to run an insight."""
    try:
        logger.info(
            "Starting insight run for insight %s (org %s)", request.id, request.org_id
        )
        insights_service = RemoteModalService.lookup("insights", "run_insight")
        call = insights_service.spawn(request)
        return {"job_id": call.object_id}
    except Exception as e:
        logger.error(
            f"Error submitting insight run job: {str(e)}, traceback: {traceback.format_exc()}"
        )
        raise HTTPException(status_code=500, detail=str(e))


@fast_api_app.post("/insights/preview")
async def insights_preview_endpoint(
    request: InsightPreviewRequest,
    token: str = Security(verify_api_token),
):
    """Thin endpoint – delegate to modal app function for local/remote symmetry."""
    try:
        logger.info(
            "[insights.preview] received org_id=%s run_id=%s insight_id=%s intent=%s sub_intents=%s ticket_ids=%s",
            request.org_id,
            request.run_id,
            request.insight_id,
            request.intent,
            request.sub_intents,
            len(request.ticket_ids),
        )

        preview_service = RemoteModalService.lookup("insights", "preview_insight")

        # For symmetry with other endpoints, run inline (not spawn) since this is preview
        result = await preview_service.call_async(request)
        logger.info(
            "[insights.preview] completed items=%s", len(result.get("items", []))
        )
        return result
    except Exception as e:
        logger.error(
            f"[insights.preview] error: {e}, traceback: {traceback.format_exc()}"
        )
        raise HTTPException(status_code=500, detail=str(e))


@fast_api_app.post("/intents/generate")
async def intents_generate_endpoint(
    request: IntentsGenerateRequest,
    token: str = Security(verify_api_token),
):
    try:
        logger.info(
            "Starting intents generation for org %s (medium=%s, level=%d, days_back=%d, sample_limit=%d)",
            request.org_id,
            request.ticket_medium,
            request.level,
            request.days_back,
            request.sample_limit,
        )
        intents_generate_service = RemoteModalService.lookup(
            "intents", "generate_subintents"
        )
        call = intents_generate_service.spawn(request)
        return {"job_id": call.object_id}
    except Exception as e:
        logger.error(
            f"Error submitting intents generate job: {str(e)}, traceback: {traceback.format_exc()}"
        )
        raise HTTPException(status_code=500, detail=str(e))


@fast_api_app.post("/scrape_kb")
async def scrape_kb_endpoint(
    request: dict,
    token: str = Security(verify_api_token),
):
    """Trigger KB scraping for a specific knowledge base."""
    try:
        kb_id = request.get("knowledge_base_id", "unknown")
        logger.info(f"Triggering KB scraping for KB: {kb_id}")
        scrape_kb_service = RemoteModalService.lookup(
            "scrape-kb-docs", "scrape_single_kb"
        )
        call = scrape_kb_service.spawn(request)
        return {"job_id": call.object_id}
    except Exception as e:
        logger.error(
            f"Error submitting KB scrape job: {str(e)}, traceback: {traceback.format_exc()}"
        )
        raise HTTPException(status_code=500, detail=str(e))


@fast_api_app.post("/ui_tests/run")
async def run_ui_tests_endpoint(
    request: UIRunTestsRequest, token: str = Security(verify_api_token)
):
    """Run UI tests with client-provided instructions"""
    try:
        if not request.tests:
            raise HTTPException(status_code=400, detail="No tests provided")

        # Generate suite ID (database creation happens in Modal function)
        suite_id = f"suite-{str(uuid.uuid4())[:8]}"

        # Create the suite request
        suite_request = RunSuiteRequest(
            suite_id=suite_id, tests=request.tests, batch_size=request.batch_size
        )

        # Spawn ONE Modal function for the entire suite
        ui_test_function = modal.Function.from_name("ui-tests", "run_suite")
        call = ui_test_function.spawn(suite_request)

        logger.info(
            f"Started suite {suite_id} with {len(request.tests)} test(s), job_id: {call.object_id}"
        )
        return RunTestsResponse(
            suite_id=suite_id,
            modal_function_id=call.object_id,
            message=f"Started {len(request.tests)} test(s)",
        )
    except Exception as e:
        logger.error(
            f"Error running UI tests: {str(e)}, traceback: {traceback.format_exc()}"
        )
        raise HTTPException(status_code=500, detail=str(e))


@fast_api_app.post("/backfill_pcc")
async def backfill_pcc_endpoint(
    request: BackfillPCCRequest, token: str = Security(verify_api_token)
):
    """Submit a backfill job for post conversation code."""
    try:
        logger.info(
            f"Starting PCC backfill for org {request.org_id}, medium {request.medium}"
        )
        backfill_pcc_service = RemoteModalService.lookup(
            "session-analysis", "backfill_post_conversation_code"
        )
        call = backfill_pcc_service.spawn(request)
        return {"job_id": call.object_id}
    except Exception as e:
        logger.error(
            f"Error submitting backfill PCC job: {str(e)}, traceback: {traceback.format_exc()}"
        )
        raise HTTPException(status_code=500, detail=str(e))


@fast_api_app.post("/backfill_session_analysis")
async def backfill_session_analysis_endpoint(
    request: SessionAnalysisBackfillRequest, token: str = Security(verify_api_token)
):
    """Submit a backfill job for session analysis (voice calls)."""
    try:
        # Calculate time window
        if request.start_date is None:
            cutoff_time = datetime.now() - timedelta(hours=1)
            start_timestamp = int(cutoff_time.timestamp() * 1000)
        else:
            start_timestamp = request.start_date

        if request.end_date is None:
            end_timestamp = int(datetime.now().timestamp() * 1000)
        else:
            end_timestamp = request.end_date

        # Build index
        if request.index:
            index = request.index
        elif request.org_id:
            index = f"calls_{request.org_id}{READ_ALIAS_SUFFIX}"
        else:
            index = f"calls_*{READ_ALIAS_SUFFIX}"

        # Build voice backfill query
        query = {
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
        }

        logger.info(
            f"Starting session analysis backfill for org_id={request.org_id or 'all'}, "
            f"start_date={start_timestamp}, end_date={end_timestamp}, max_docs={request.max_docs}, index={index}"
        )
        
        backfill_service = RemoteModalService.lookup(
            "session-analysis", "backfill_session_analysis"
        )
        
        # Spawn with simple params
        call = backfill_service.spawn(
            org_id=request.org_id or "all",
            query=query,
            index=index,
            max_docs=request.max_docs,
            medium=Medium.CALL
        )
        return {"job_id": call.object_id}
    except Exception as e:
        logger.error(
            f"Error submitting session analysis backfill job: {str(e)}, traceback: {traceback.format_exc()}"
        )
        raise HTTPException(status_code=500, detail=str(e))

@fast_api_app.post("/custom_fields/backfill")
async def backfill_custom_field_endpoint(
    request: BackfillCustomFieldRequest,
    token: str = Security(verify_api_token)
):
    f"""
    Submit a job to backfill a custom field across multiple tickets.

    This endpoint receives a request from Django with:
    - org_id: Organization ID
    - ticket_medium: "voice", "chat", or "email"
    - ticket_ids: List of ticket IDs to process (max {MAX_CUSTOM_FIELD_BACKFILL})
    - custom_field: The custom field definition to extract
    - overwrite: Whether to overwrite existing values
    - dry_run: If True, run synchronously and return preview (no job_id)

    Returns:
    - Normal mode: job_id and accepted count
    - Dry run mode: preview results and stats
    """
    try:
        logger.info(
            f"Starting custom field backfill: org={request.org_id}, medium={request.ticket_medium}, "
            f"field={request.custom_field.name}, tickets={len(request.ticket_ids)}, overwrite={request.overwrite}, dry_run={request.dry_run}"
        )

        # Validate request
        if len(request.ticket_ids) > MAX_CUSTOM_FIELD_BACKFILL:
            raise HTTPException(
                status_code=400,
                detail=f"Too many tickets. Maximum {MAX_CUSTOM_FIELD_BACKFILL} allowed, got {len(request.ticket_ids)}"
            )

        if len(request.ticket_ids) == 0:
            raise HTTPException(status_code=400, detail="No ticket IDs provided")

        # Get Modal function
        backfill_service = RemoteModalService.lookup("session-analysis", "backfill_custom_field_for_tickets")

        # For dry_run without ticket_set_id, call synchronously and return results immediately
        # Otherwise (dry_run with ticket_set_id or normal mode), spawn async job
        if request.dry_run and not request.ticket_set_id:
            logger.info(f"Dry run: calling synchronously for {len(request.ticket_ids)} tickets")
            result = await backfill_service.call_async(request)
            logger.info("Dry run completed")
            return result

        # Spawn async job (dry_run with ticket_set_id or normal mode)
        log_msg = (
            f"Dry run with ticket_set_id: spawning async job for {len(request.ticket_ids)} tickets"
            if request.dry_run
            else "Custom field backfill job submitted"
        )
        logger.info(log_msg)
        call = backfill_service.spawn(request)
        logger.info(f"Job submitted: job_id={call.object_id}")
        return {"job_id": call.object_id, "accepted": len(request.ticket_ids)}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error submitting custom field backfill job: {str(e)}, traceback: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=str(e))


# -----------------------------------------------------------------------------
# Git Sync Endpoint
# -----------------------------------------------------------------------------

@fast_api_app.post("/git_sync/sync")
async def git_sync_endpoint(
    request: GitSyncRequest,
    token: str = Security(verify_api_token)
):
    """
    Submit a git sync job to export team configurations to GitHub.

    This endpoint receives a request from Django with:
    - team_id: Team UUID
    - org_id: Organization ID
    - repo_clone_url: GitHub HTTPS clone URL

    Returns:
    - job_id: Modal job ID for tracking
    """
    try:
        logger.info(
            f"Starting git sync: team={request.team_id}, org={request.org_id}, repo={request.repo_clone_url}"
        )

        # Get Modal function
        git_sync_service = RemoteModalService.lookup("git-sync", "sync_to_git")

        # Spawn async job
        call = git_sync_service.spawn(request)
        logger.info(f"Git sync job submitted: job_id={call.object_id}")
        return {"job_id": call.object_id}

    except Exception as e:
        logger.error(f"Error submitting git sync job: {str(e)}, traceback: {traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=str(e))


@fast_api_app.post("/git_sync/incremental")
async def incremental_git_sync_endpoint(
    request: IncrementalSyncRequest,
    token: str = Security(verify_api_token)
):
    """
    Submit an incremental git sync job to sync specific resources.

    Unlike full sync which exports all team data, this syncs only
    the resources explicitly provided in the request.

    Request body:
    - org_id: Organization ID
    - team_id: Team UUID
    - repo_clone_url: GitHub HTTPS clone URL
    - resources: List of resources to sync (each with resource_type, operation, data)
    - commit_message: Optional custom commit message

    Returns:
    - job_id: Modal job ID for tracking
    """
    try:
        logger.info(
            f"Starting incremental git sync: team={request.team_id}, "
            f"org={request.org_id}, resources={len(request.resources)}"
        )

        # Get Modal function
        incremental_sync_service = RemoteModalService.lookup(
            "git-sync", "incremental_sync_to_git"
        )

        # Spawn async job
        call = incremental_sync_service.spawn(request)
        logger.info(f"Incremental git sync job submitted: job_id={call.object_id}")
        return {"job_id": call.object_id}

    except Exception as e:
        logger.error(
            f"Error submitting incremental git sync job: {str(e)}, "
            f"traceback: {traceback.format_exc()}"
        )
        raise HTTPException(status_code=500, detail=str(e))


# -----------------------------------------------------------------------------
# Git Build Commit Endpoint
# -----------------------------------------------------------------------------

@fast_api_app.post("/git-build-commit")
async def git_build_commit_endpoint(
    request: GitBuildCommitRequest,
    token: str = Security(verify_api_token)
):
    """
    Process a git commit build request.

    This endpoint is called by the GitHub webhook handler or directly from Django
    to import changes from a GitHub repository push.

    Returns:
    - job_id: Modal job ID for tracking
    """
    try:
        logger.info(
            f"Building git commit: repo={request.repository_name}, "
            f"branch={request.branch_name}, commit={request.commit_id}"
        )

        # Get Modal function
        git_build_commit_service = RemoteModalService.lookup(
            "git-build-commit", "build_git_commit"
        )

        # Spawn async job
        call = git_build_commit_service.spawn(request)
        logger.info(f"Git build commit job submitted: job_id={call.object_id}")
        return {"job_id": call.object_id}

    except Exception as e:
        logger.error(
            f"Error submitting git build commit job: {str(e)}, traceback: {traceback.format_exc()}"
        )
        raise HTTPException(status_code=500, detail=str(e))


@fast_api_app.post("/validate", response_model=ValidationResponse)
@trace_function(span_name="validate_repo")
async def validate_repo_endpoint(
    request: Request,
    response: Response,
    repo: UploadFile = File(..., description="Repository tarball (tar.gz, max 10MB)"),
    skip_deep: bool = Form(True, description="Skip deep validation (BlockNote conversion)"),
):
    """
    Validate a repository tarball without importing to database.

    Auth: Authorization: Bearer <user_access_token> (PropelAuth).

    Request:
    - repo: multipart/form-data file (tar.gz, max 10MB)
    - skip_deep: optional bool (default: true)
    - SDK version in header: X-Giga-SDK-Version

    Returns:
    - ValidationResponse with diagnostics and summary

    Error responses:
    - 401: Bad authentication
    - 400: Missing/invalid SDK version header
    - 426: SDK version below minimum supported
    - 413: Payload too large (>10MB)
    - 422: Corrupt tarball or path traversal
    - 500: Unexpected error
    """
    request_id = str(uuid.uuid4())
    trace_id = get_trace_id()
    trace_headers = {"X-Request-ID": request_id}
    if trace_id:
        trace_headers["X-Trace-ID"] = trace_id

    try:
        # Validate auth
        auth_header = request.headers.get("Authorization")
        org_id_header = request.headers.get("X-Org-Id")
        try:
            org_id = await validate_user_token(auth_header, org_id_header)
        except AuthError:
            raise HTTPException(status_code=401, detail="Unauthorized")

        add_span_attributes(
            org_id=org_id,
            job_type="validate",
            request_id=request_id,
            skip_deep=skip_deep,
            request_path=request.url.path,
        )
        GlobalLogger.set_context(
            org_id=org_id,
            job_type="validate",
            trace_id=trace_id,
            request_id=request_id,
        )

        sdk_version = ValidationService.get_sdk_version_from_headers(request.headers)
        ValidationService.validate_sdk_version(sdk_version)

        # Delegate to service
        result = await ValidationService.validate_repo(repo, org_id, skip_deep)

        response.headers.update(trace_headers)
        return result

    except HTTPException as e:
        add_span_attributes(error_status_code=e.status_code)
        error_headers = {**(e.headers or {}), **trace_headers}
        raise HTTPException(
            status_code=e.status_code,
            detail=e.detail,
            headers=error_headers,
        ) from e
    except Exception as e:
        logger.error(
            f"Error validating repo: {str(e)}, traceback: {traceback.format_exc()}"
        )
        add_span_attributes(error_status_code=500)
        raise HTTPException(
            status_code=500,
            detail=f"Validation failed: {str(e)}",
            headers=trace_headers,
        ) from e


# -----------------------------------------------------------------------------
# Webhook Routers
# -----------------------------------------------------------------------------

fast_api_app.include_router(github_webhook_router)
