import traceback

import modal

from litmus.litmus_models import RunTestsRequest
from litmus.litmus_service import LitmusService
from logger import GlobalLogger
from utils.conditional_modal import conditional_modal
from utils.modal_image import create_base_jobs_image

app = modal.App('litmus')

secrets = [
    modal.Secret.from_name("aws-env-secrets")
]

image = create_base_jobs_image()

@conditional_modal(
    app=app,
    image=image,
    secrets=secrets,
    timeout=1200  # 20 minutes
)
async def run_tests(request: RunTestsRequest):
    try:
        result = await LitmusService.run(request)
        GlobalLogger.info(f"Test results: {result}")
        return {"status": "success"}
    except Exception as e:
        error_msg = f"Error in test run job: {str(e)}"
        GlobalLogger.error(f"{error_msg}\nTraceback: {traceback.format_exc()}")
        return {"status": "error", "message": error_msg}