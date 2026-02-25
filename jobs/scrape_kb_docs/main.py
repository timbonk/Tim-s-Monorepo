import logging

import modal

from scrape_kb_docs.workflow import WorkflowManager
from utils.conditional_modal import conditional_modal
from utils.modal_image import create_base_jobs_image

logger = logging.getLogger(__name__)

app = modal.App("scrape-kb-docs")
secrets = [modal.Secret.from_name("aws-env-secrets")]
image = create_base_jobs_image()


# ═══════════════════════════════════════════════════
# WORKER: Processes single KB (runs in parallel)
# ═══════════════════════════════════════════════════
@conditional_modal(
    app=app,
    image=image,
    secrets=secrets,
    timeout=3600,  # 1 hour per KB
)
async def scrape_single_kb(kb_config: dict):
    """
    Worker that processes a single KB.
    Multiple instances run in parallel.
    """
    kb_id = kb_config["knowledge_base_id"]

    logger.info(f"Worker starting for KB {kb_id}")

    workflow = WorkflowManager()

    try:
        await workflow.process_kb_config(kb_config)
        logger.info(f"Worker completed successfully for KB {kb_id}")
        return {"status": "success", "kb_id": kb_id}

    except Exception as e:
        error_msg = f"Failed to scrape KB {kb_id}: {str(e)}"
        logger.error(error_msg)
        return {"status": "failed", "kb_id": kb_id, "error": str(e)}
