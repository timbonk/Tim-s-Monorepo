"""
Scheduler for KB scraping jobs.
Two separate schedulers: weekly (Sunday 6am UTC) and monthly (15th 8am UTC).
"""

import logging

import modal

from clients.giga_support import giga_support_client
from utils.conditional_modal import conditional_modal
from utils.modal_image import create_base_jobs_image
from utils.remote_modal_service import RemoteModalService

logger = logging.getLogger(__name__)

app = modal.App("scrape-kb-docs-scheduler")
secrets = [modal.Secret.from_name("aws-env-secrets")]
image = create_base_jobs_image()


# ═══════════════════════════════════════════════════
# WEEKLY SCHEDULER: Runs every Sunday at 6am UTC
# ═══════════════════════════════════════════════════
@conditional_modal(
    app=app,
    image=image,
    secrets=secrets,
    timeout=300,
    schedule=modal.Cron("0 6 * * 0"),  # Every Sunday at 6am UTC
)
async def schedule_weekly_scraping_jobs():
    """
    Scheduler for weekly KB scraping jobs.
    Fetches only weekly configs and spawns workers.
    """
    try:
        # Fetch only weekly configs
        kb_configs = await giga_support_client.get_all_url_configs(frequency="weekly")
        logger.info(f"Weekly scheduler found {len(kb_configs)} KB configs")

        # Spawn workers for each KB
        spawned = 0
        worker_service = RemoteModalService.lookup("scrape-kb-docs", "scrape_single_kb")
        
        for kb_config in kb_configs:
            worker_service.spawn(kb_config)
            spawned += 1
            logger.info(f"Spawned worker for KB {kb_config['knowledge_base_id']}")

        logger.info(f"Weekly scheduler spawned {spawned} workers")
        return {
            "status": "success",
            "frequency": "weekly",
            "spawned_workers": spawned,
        }

    except Exception as e:
        logger.error(f"Weekly scheduler failed: {str(e)}")
        return {"status": "failed", "error": str(e)}


# ═══════════════════════════════════════════════════
# MONTHLY SCHEDULER: Runs on 15th at 8am UTC
# ═══════════════════════════════════════════════════
@conditional_modal(
    app=app,
    image=image,
    secrets=secrets,
    timeout=300,
    schedule=modal.Cron("0 8 15 * *"),  # 15th of every month at 8am UTC
)
async def schedule_monthly_scraping_jobs():
    """
    Scheduler for monthly KB scraping jobs.
    Fetches only monthly configs and spawns workers.
    """
    from clients.giga_support import giga_support_client

    try:
        # Fetch only monthly configs
        kb_configs = await giga_support_client.get_all_url_configs(frequency="monthly")
        logger.info(f"Monthly scheduler found {len(kb_configs)} KB configs")

        # Spawn workers for each KB
        spawned = 0
        worker_service = RemoteModalService.lookup("scrape-kb-docs", "scrape_single_kb")
        
        for kb_config in kb_configs:
            worker_service.spawn(kb_config)
            spawned += 1
            logger.info(f"Spawned worker for KB {kb_config['knowledge_base_id']}")

        logger.info(f"Monthly scheduler spawned {spawned} workers")
        return {
            "status": "success",
            "frequency": "monthly",
            "spawned_workers": spawned,
        }

    except Exception as e:
        logger.error(f"Monthly scheduler failed: {str(e)}")
        return {"status": "failed", "error": str(e)}
