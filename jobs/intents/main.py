import modal

from utils.conditional_modal import conditional_modal
from utils.modal_image import create_base_jobs_image

from .intent_models import GenerateRequest
from .service import generate_for_level

app = modal.App("intents")
image = create_base_jobs_image()
secrets = [modal.Secret.from_name("aws-env-secrets")]


@conditional_modal(app=app, image=image, secrets=secrets, timeout=10800)
async def generate_subintents(request: GenerateRequest) -> dict:
    result = await generate_for_level(request)
    return {"status": "success", "result": result.model_dump(mode="json")}


