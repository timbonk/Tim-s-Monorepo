import traceback
from typing import Awaitable, List, Tuple

import modal

from clients.giga_support import giga_support_client
from insights.enums import RunPeriod
from insights.insights_models import Insight, InsightPreviewRequest
from insights.insights_run import run_insight as _run_insight
from insights.preview_service import run_insight_preview
from logger import GlobalLogger
from utils.conditional_modal import conditional_modal
from utils.modal_image import create_base_jobs_image

app = modal.App('insights')
secrets = [
    modal.Secret.from_name("aws-env-secrets")
]

image = create_base_jobs_image()

@conditional_modal(
    app=app,
    image=image,
    secrets=secrets,
    timeout=1800,
)
async def run_insight(insight: Insight):
    """Modal entry-point that executes a single *static* insight run."""

    try:
        GlobalLogger.info(f"Running insight {insight} for org {insight.org_id}")
        return await _run_insight(insight)
    except Exception as e:
        GlobalLogger.error(f"Error in run_insight: {e}, traceback: {traceback.format_exc()}")
        raise e


@conditional_modal(
    app=app,
    image=image,
    secrets=secrets,
    timeout=1800,
)
async def preview_insight(request: InsightPreviewRequest):
    """Modal entry-point for the fast, non-persisted preview flow.

    This is kept thin; the FastAPI endpoint can call this via RemoteModalService
    for local/remote execution symmetry.
    """
    try:
        GlobalLogger.info(
            f"[insights.preview_insight] org_id={request.org_id} run_id={request.run_id} insight_id={request.insight_id} "
            f"intent={request.intent} sub_intents={request.sub_intents} ticket_ids={len(request.ticket_ids)}"
        )
        result = await run_insight_preview(request)
        GlobalLogger.info(
            f"[insights.preview_insight] completed items={len(result.get('items', []))}"
        )
        return result
    except Exception as e:
        GlobalLogger.error(f"[insights.preview_insight] error: {e}, traceback: {traceback.format_exc()}")
        raise e

# -----------------------------------------------------------------------------
# Helper & additional cron wrappers
# -----------------------------------------------------------------------------

async def _orchestrate_insights(run_period: RunPeriod) -> None:
    """Shared orchestration logic for a given run period."""

    filter = {"is_insights_enabled": True}

    orgs = await giga_support_client.get_all_org_configs(filter=filter)

    if not orgs:
        GlobalLogger.error(f"Failed to retrieve any org configs with the filter: {filter}")
        return

    task_futures: List[Tuple[str, str, Awaitable]] = []

    for org in orgs:
        org_id = org["org_id"]
        GlobalLogger.info(f"Fetching insights for org: {org_id}")

        try:
            insights: List[Insight] = await giga_support_client.get_org_insights(org_id)
            GlobalLogger.info(f"Org {org_id} active insights: {[ins.name for ins in insights]}")
        except Exception as exc:
            GlobalLogger.error(f"Failed fetching insights for org {org_id}: {exc}")
            continue

        for ins in insights:
            if ins.run_period != run_period:
                GlobalLogger.info(
                    f"Skipping insight {ins.id} for org {org_id} because run_period={ins.run_period} (wanted {run_period})"
                )
                continue

            try:
                task_future = run_insight.remote(ins)
                task_futures.append((org_id, ins.id, task_future))
            except Exception as exc:  # pylint: disable=broad-except
                GlobalLogger.error(f"Failed to schedule insight {ins.id} for org {org_id}: {exc}")

    # Wait for all tasks to complete and collect results
    if task_futures:
        GlobalLogger.info(
            f"Started {len(task_futures)} parallel processes in separate containers for run_period={run_period.value}"
        )
        results = []
        success_count = 0
        for org_id, insight_id, future in task_futures:
            try:
                result = await future
                results.append(result)
                GlobalLogger.info(f"Task completed for org {org_id}, insight {insight_id}")
                success_count += 1
            except Exception as exc:
                error_msg = (
                    f"Task failed for org {org_id}, insight {insight_id}: {str(exc)}"
                )
                GlobalLogger.error(error_msg)
                results.append(
                    {
                        "success": False,
                        "org_id": org_id,
                        "insight_id": insight_id,
                        "error": error_msg,
                    }
                )

        GlobalLogger.info(
            f"All tasks completed for {run_period.value} insights. Success: {success_count}/{len(results)}"
        )
    else:
        GlobalLogger.info(f"No {run_period.value} insights to process")



@conditional_modal(
    app=app,
    image=image,
    secrets=secrets,
    timeout=1800,  # 30 minutes timeout
    schedule=modal.Cron("0 7 * * *")  # Run at 07:00 UTC (midnight PT)
)
async def insights_cron_daily():
    """Cron wrapper that runs DAILY insights."""
    await _orchestrate_insights(RunPeriod.DAILY)


@conditional_modal(
    app=app,
    image=image,
    secrets=secrets,
    timeout=1800,
    schedule=modal.Cron("0 7 * * 1"),  # Every Monday at 07:00 UTC
)
async def insights_cron_weekly():
    """Cron wrapper that runs WEEKLY insights."""
    await _orchestrate_insights(RunPeriod.WEEKLY)


@conditional_modal(
    app=app,
    image=image,
    secrets=secrets,
    timeout=1800,
    schedule=modal.Cron("0 7 1 * *"),  # First day of every month at 07:00 UTC
)
async def insights_cron_monthly():
    """Cron wrapper that runs MONTHLY insights."""
    await _orchestrate_insights(RunPeriod.MONTHLY)