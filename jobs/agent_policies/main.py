
import modal

from agent_policies.policy_models import PolicyUpdateRequest, PublishSharedPolicyRequest
from agent_policies.policy_service import PolicyService
from agent_policies.shared_policy_service import compute_and_persist_shared_policy
from utils.conditional_modal import conditional_modal
from utils.modal_image import create_base_jobs_image

app = modal.App('agent-policies')

secrets = [
    modal.Secret.from_name("aws-env-secrets")
]

image = create_base_jobs_image()

@conditional_modal(
    app=app,
    image=image,
    secrets=secrets,
    timeout=600  # 10 minutes
)
async def update_policy(request: PolicyUpdateRequest):
    """
    Updates the agent policy by completely regenerating the system prompt from scratch.
    This ensures that any changes to the policy are properly incorporated without relying 
    on incremental updates or comparisons with previous versions.
    """
    return await PolicyService.run(request)


@conditional_modal(
    app=app,
    image=image,
    secrets=secrets,
    timeout=300  # 5 minutes
)
async def publish_shared_policy(request: PublishSharedPolicyRequest):
    """
    Compute and persist version.computed for a published shared policy version.
    For SCENARIO policy_type, generates ScenarioSection with summary, scenario_prompt, and allowed_tools.
    """
    return await compute_and_persist_shared_policy(request)
