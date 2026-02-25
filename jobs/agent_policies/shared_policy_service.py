from logging import getLogger
from traceback import format_exc
from typing import Any, Dict

from agent_policies.policy_models import BlockNote, PublishSharedPolicyRequest
from agent_policies.sectional_prompt_service import SectionalPromptService
from clients.giga_support import giga_support_client
from litmus.default_actions import DEFAULT_TOOL_NAMES

logger = getLogger(__name__)


async def compute_and_persist_shared_policy(request: PublishSharedPolicyRequest) -> Dict[str, Any]:
    """
    Compute version.computed for a shared policy version and persist it back to giga_support.
    
    For SCENARIO policy_type:
    - Parses blocks_snapshot into BlockNote
    - Generates ScenarioSection (summary, scenario_prompt, allowed_tools)
    - Copies runtime_condition_expr into ScenarioSection for runtime gating
    - Writes computed payload to version.computed
    
    Returns:
        dict with success status and computed payload
    """
    try:
        logger.info(
            f"Computing shared policy version: template_id={request.template_id}, "
            f"version_id={request.version_id}, policy_type={request.policy_type}"
        )

        computed_payload: Dict[str, Any] = {}

        if request.policy_type.upper() == "SCENARIO":
            computed_payload = await _compute_scenario(request)
        else:
            logger.warning(f"Unsupported policy_type '{request.policy_type}'; skipping computation")
            computed_payload = {"policy_type": request.policy_type}

        # Persist computed to giga_support
        await giga_support_client.shared_policy_version_update_computed(
            version_id=request.version_id,
            org_id=request.org_id,
            computed=computed_payload,
        )

        logger.info(f"Successfully computed and persisted version {request.version_id}")
        return {"success": True, "version_id": request.version_id, "computed": computed_payload}

    except Exception as e:
        logger.error(
            f"Failed to compute shared policy version {request.version_id}: {e}\n{format_exc()}"
        )
        # Write error state to version.computed so UI can show failure
        try:
            await giga_support_client.shared_policy_version_update_computed(
                version_id=request.version_id,
                org_id=request.org_id,
                computed={"error": str(e), "policy_type": request.policy_type, "status": "failed"},
            )
        except Exception as persist_exc:
            logger.error(f"Failed to persist error state: {persist_exc}")
        raise


async def _compute_scenario(request: PublishSharedPolicyRequest) -> Dict[str, Any]:
    """
    Generate ScenarioSection for a SCENARIO shared policy.
    Directly reuses SectionalPromptService._build_single_scenario.
    
    Returns computed payload:
    {
        "policy_type": "SCENARIO",
        "scenario_section": ScenarioSection
    }
    """
    try:
        # Normalize into a BlockNote (accepts either an instance or a dict)
        block_note = BlockNote.model_validate(request.blocks_snapshot)

        if not block_note.blocks or not block_note.markdown.strip():
            raise ValueError(f"Empty content for version {request.version_id}")

        # Directly call the extracted static method (no agent actions for shared templates)
        scenario_section = await SectionalPromptService._build_single_scenario(
            scn=block_note,
            agent_actions=[],
            executable_code_blocks=[],
            verify_tool_membership=False,
        )

        if not scenario_section:
            raise ValueError(f"Failed to build scenario section for version {request.version_id}")

        # Defense-in-depth: strip all default tools from shared policy allowed_tools
        denylist = set(DEFAULT_TOOL_NAMES)
        scenario_section.allowed_tools = [
            name for name in scenario_section.allowed_tools
            if name not in denylist
        ]

        # Version-level source of truth for runtime gating expression.
        scenario_section.runtime_condition_expr = (request.runtime_condition_expr or "").strip()

        return {
            "policy_type": "SCENARIO",
            "scenario_section": scenario_section.model_dump(mode="json"),
        }

    except Exception as e:
        logger.error(f"Failed to compute SCENARIO for version {request.version_id}: {e}\n{format_exc()}")
        raise
