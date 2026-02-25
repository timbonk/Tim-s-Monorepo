from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from agents.base.types import AgentType, SupportedChannel
from agents.reasoning.reasoning_agent import ReasoningAgent
from agents.reasoning.reasoning_config import ReasoningAgentConfig
from api.auth import AuthenticatedUser, require_auth
from api.models import ReasoningRunRequest, ReasoningRunResponse
from clients.giga_support_client import GigaSupportClient

router = APIRouter(tags=["reasoning"])


@router.post("/run", response_model=ReasoningRunResponse)
async def run_reasoning(
    req: ReasoningRunRequest,
    user: AuthenticatedUser = Depends(require_auth),
) -> ReasoningRunResponse:
    """Run a reasoning agent by template ID and return structured output."""
    try:
        # Fetch config from GigaSupport by template id, scoped to the authenticated org
        agent_config: dict[str, Any] = await GigaSupportClient.get_agent_details(
            agent_template_id=req.agent_template_id,
            org_id=user.org_id,
            channel=SupportedChannel.CHAT,
        )

        agent_config['agent_type'] = AgentType.REASONING.value

        cfg = ReasoningAgentConfig(**agent_config)

        agent = ReasoningAgent(
            reasoning_config=cfg,
            initialization_values=req.initialization_values or {},
        )
        await agent.initialize()

        result: dict[str, Any] = await agent.run(messages=req.messages)
        return ReasoningRunResponse(result=result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e
