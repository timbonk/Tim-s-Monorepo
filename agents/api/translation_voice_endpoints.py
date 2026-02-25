import json
import random

from fastapi import APIRouter, Depends, HTTPException
from livekit import api
from pydantic import BaseModel, Field

from api.auth import AuthenticatedUser, require_auth
from clients.redis_client import RedisClient
from constants import COINBASE_ORG_ID, DEV_GIGA_ORG_ID, PROD_GIGA_ORG_ID
from livekit_worker import get_agent_name
from logger import GlobalLogger
from utils.number_allocation import allocate_number
from voice.metrics.call_metrics_manager import CallMetricsManager


class InitiateTranslationRequest(BaseModel):
    target_number: str = Field(..., description="Target phone number in E.164 format")
    from_number: str | None = Field(
        None,
        description="Agent phone number in E.164 format. If omitted, a rolling number is allocated.",
    )
    ingress_url: str
    egress_url: str
    initialization_values: dict = Field(default_factory=dict)
    agent_id: str | None = None
    agent_template_id: str | None = None
    parent_call_id: str | None = None

class InitiateTranslationResponse(BaseModel):
    call_id: str
    from_number: str

class GetInitializationValuesResponse(BaseModel):
    initialization_values: dict

router = APIRouter()
ALLOWED_ORG_IDS = {COINBASE_ORG_ID, DEV_GIGA_ORG_ID, PROD_GIGA_ORG_ID}


@router.post(
    "/initiate-translation-outbound", response_model=InitiateTranslationResponse
)
async def initiate_translation(
    request: InitiateTranslationRequest,
    user: AuthenticatedUser = Depends(require_auth),
):
    """
    Initiates a translation outbound call:
    1. Validates the request is from a permitted org
    2. Uses the provided from_number or allocates a rolling number
    3. Makes an outbound call to target_number from the chosen number
    4. Returns the number used
    """
    org_id = user.org_id

    # Check if the request is from an allowed org
    if org_id not in ALLOWED_ORG_IDS:
        GlobalLogger.error(
            f"Unauthorized request from org_id for voice translation outbound endpoints: {org_id}"
        )
        raise HTTPException(status_code=403, detail="Unauthorized")

    if not request.agent_id and not request.agent_template_id:
        raise HTTPException(
            status_code=400,
            detail="Either agent_id or agent_template_id must be provided",
        )

    # Generate call ID
    call_id = f"outbound-{''.join(str(random.randint(0, 9)) for _ in range(10))}"

    GlobalLogger.set_context(
        org_id=org_id,
        call_id=call_id,
        ticket_medium="voice",
    )

    redis_client = RedisClient()
    from_number = request.from_number
    rolling_phone_number = None
    if not from_number:
        # Fetch a rolling phone number for the agent template
        rolling_phone_number = await allocate_number(
            org_id=org_id,
            redis_client=redis_client,
            agent_id=request.agent_id,
            agent_template_id=request.agent_template_id,
        )

        if not rolling_phone_number:
            GlobalLogger.error(
                "No rolling phone number available for translation outbound agent"
            )
            raise HTTPException(status_code=400, detail="No rolling phone number available")
        from_number = rolling_phone_number
        GlobalLogger.info(
            f"Allocated rolling phone number: {rolling_phone_number} for translation outbound"
        )
    else:
        GlobalLogger.info(
            "Using provided from_number for translation outbound",
            extra={"from_number": from_number},
        )

    # store the original initialization values in redis
    await redis_client.store_customer_specific_kv(
        org_id=org_id,
        key=f"translation:original_initialization_values:{from_number}",
        value=json.dumps(request.initialization_values),
        expiry_seconds=3600
    )

    # ---------- THIS IS A DUPLICATION OF THE `make-call` endpoint -----------
    # Include translation URLs in initialization values
    initialization_values = {
        "ingress_websocket_url": request.ingress_url,
        "egress_websocket_url": request.egress_url,
        "mute": True,
    }

    # Prepare room metadata for LiveKit dispatch
    room_metadata = {
        "outbound": True,
        "to_number": request.target_number,
        "from_number": from_number,
        "agent_id": request.agent_id,
        "agent_template_id": request.agent_template_id,
        "initialization_values": initialization_values,
        "org_id": org_id,
        "parent_call_id": request.parent_call_id,
    }

    # Dispatch the outbound call via LiveKit
    lkapi = api.LiveKitAPI()
    try:
        await lkapi.agent_dispatch.create_dispatch(
            api.CreateAgentDispatchRequest(
                agent_name=get_agent_name(),
                room=call_id,
                metadata=json.dumps(room_metadata),
            )
        )
    finally:
        # Close LiveKit client to avoid unclosed aiohttp sessions
        await lkapi.aclose()

    # Create initial ES doc for call tracking
    await CallMetricsManager.create_initial_call_doc(
        call_id=call_id,
        org_id=org_id,
        to_number=request.target_number,
        from_number=from_number,
        is_outbound=True,
        agent_id=request.agent_id,
        agent_template_id=request.agent_template_id,
        initialization_values=initialization_values,
        parent_call_id=request.parent_call_id,
    )

    GlobalLogger.info(
        "Translation outbound call initiated",
        extra={
            "call_id": call_id,
            "to_number": request.target_number,
            "from_number": from_number,
        },
    )

    return InitiateTranslationResponse(
        call_id=call_id,
        from_number=from_number,
    )


@router.get(
    "/get-translation-initialization-values", response_model = GetInitializationValuesResponse
)
async def get_translation_initialization_values(
    phone_number: str,
    user: AuthenticatedUser = Depends(require_auth),
):
    """Returns the original initialization values of the original call"""
    org_id = user.org_id

    if org_id not in ALLOWED_ORG_IDS:
        GlobalLogger.error(
            f"Unauthorized request from org_id for voice translation outbound endpoints: {org_id}"
        )
        raise HTTPException(status_code=403, detail="Unauthorized")

    redis_client = RedisClient()
    # fetch the original initialization values from redis
    original_initialization_values = await redis_client.get_customer_specific_kv(
        org_id=org_id,
        key=f"translation:original_initialization_values:{phone_number}",
    )
    if not original_initialization_values:
        GlobalLogger.error(f"No original initialization values found for phone number: {phone_number} and org_id: {org_id}")
        raise HTTPException(status_code=404, detail="No original initialization values found")

    return GetInitializationValuesResponse(initialization_values=json.loads(original_initialization_values))
