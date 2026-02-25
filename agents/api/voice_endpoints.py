import json
import random
import socket
import traceback

import jsonschema
from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import JSONResponse
from livekit import api
from shared.clients.analytics_client import AnalyticsClient

from agents.base.types import SupportedChannel
from api.auth import AuthenticatedUser, require_auth
from api.models import CallInitializeRequest, MakeCallRequest
from clients.giga_support_client import GigaSupportClient
from clients.redis_client import RedisClient
from livekit_worker import get_agent_name
from logger import GlobalLogger
from metrics.utils import get_current_time_ms
from utils.number_allocation import allocate_number
from voice.metrics.call_metrics_manager import CallMetricsManager

router = APIRouter()

@router.post("/make-call")
async def make_call(
    request: MakeCallRequest,
    user: AuthenticatedUser = Depends(require_auth),
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
):
    try:
        org_id = user.org_id
        call_id = f"outbound-{''.join(str(random.randint(0, 9)) for _ in range(10))}"

        GlobalLogger.set_context(
            hostname=socket.gethostname(),
            ticket_medium="voice",
            call_id=call_id,
            org_id=org_id,
        )

        # Check if the agent id or agent_template id exists in the same ORG
        try:
            agent_details = await GigaSupportClient.get_agent_details(
                agent_id=request.agent_id,
                agent_template_id=request.agent_template_id,
                org_id=org_id,
                channel=SupportedChannel.VOICE
            )
        except Exception as e:
            GlobalLogger.error(f"Error in get_agent_details: {e!s}")
            raise HTTPException(status_code=400, detail=str(e)) from None

        # Validate initialization_values against schema
        try:
            initialization_schema = agent_details.get("initialization_schema")
            if initialization_schema:
                jsonschema.validate(
                    request.initialization_values or {},
                    initialization_schema
                )
        except Exception as e:
            GlobalLogger.error(f"Error in validate_initialization_values: {e!s}")
            raise HTTPException(status_code=400, detail=str(e)) from None

        # Optional idempotency enforcement
        if idempotency_key:
            GlobalLogger.info(
                f"Idempotency key: {idempotency_key}, from_number: {request.from_number}, to_number: {request.to_number}"
            )
            try:
                redis_client = RedisClient()
                inserted: bool = await redis_client.set_idempotency_key(
                    org_id=org_id,
                    idempotency_key=idempotency_key,
                    ttl_seconds=300,  # 5-minute window
                )

                if not inserted:
                    return JSONResponse(
                        status_code=409,
                        content={"error": "Duplicate Idempotency-Key – outbound call already created"},
                    )
            except HTTPException:
                raise
            except Exception as e:
                GlobalLogger.error(f"Idempotency check failed, proceeding anyway: {e!s}")

        # Make a call by dispatching a worker into livekit
        room_metadata = {
            "outbound": True,
            "to_number": request.to_number,
            "from_number": request.from_number,
            "agent_id": request.agent_id,
            "agent_template_id": request.agent_template_id,
            "initialization_values": request.initialization_values,
            "org_id": org_id,
            "parent_call_id": request.parent_call_id
        }

        lkapi = api.LiveKitAPI()
        try:
            await lkapi.agent_dispatch.create_dispatch(
                api.CreateAgentDispatchRequest(
                    agent_name=get_agent_name(),
                    room=call_id,
                    metadata=json.dumps(room_metadata)
                )
            )
        finally:
            # Close LiveKit client to avoid unclosed aiohttp sessions
            await lkapi.aclose()

        # Create initial ES doc so clients can immediately poll for call status
        await CallMetricsManager.create_initial_call_doc(
            call_id=call_id,
            org_id=org_id,
            to_number=request.to_number,
            from_number=request.from_number,
            is_outbound=True,
            agent_id=request.agent_id,
            agent_template_id=request.agent_template_id,
            initialization_values=request.initialization_values,
            parent_call_id=request.parent_call_id,
        )

        # Double-write: PG via analytics service (fire-and-forget)
        AnalyticsClient.fire_and_forget(AnalyticsClient.create_conversation(
            conversation_id=call_id, org_id=org_id,
            medium="voice", status="started", channel="phone",
            agent_id=agent_details.get("id") or request.agent_id,
            agent_template_id=agent_details.get("agent_template_id") or request.agent_template_id,
            agent_name=agent_details.get("name"),
            agent_version=agent_details.get("version"),
            team_id=agent_details.get("team_id"),
            from_number=request.from_number, to_number=request.to_number,
            is_outbound=True, created_at=get_current_time_ms(),
            parent_conversation_id=request.parent_call_id,
            initialization_values=request.initialization_values,
        ))

        return JSONResponse(status_code=200, content={"call_id": call_id})
    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e)) from e

@router.post("/initialize")
async def initialize(
    request: CallInitializeRequest,
    user: AuthenticatedUser = Depends(require_auth),
):
    """Send initialization values to the agent before receiving a call for INBOUND calls."""
    try:
        org_id = user.org_id
        initialization_values = request.initialization_values or {}

        GlobalLogger.info(
            "Initialize request received",
            extra={
                "from_number": request.from_number,
                "agent_id": request.agent_id,
                "agent_template_id": request.agent_template_id,
                "initialization_values": initialization_values,
                "org_id": org_id,
            },
        )

        if initialization_values.get('external_conversation_id'):
            GlobalLogger.set_context(
                external_conversation_id=initialization_values.get('external_conversation_id'),
                org_id=org_id
            )
            GlobalLogger.info(
                f"Receiving initialization values with external conversation ID: {initialization_values.get('external_conversation_id')}, From Number: {request.from_number}, Org ID: {org_id}"
            )

        redis_client = RedisClient()
        if request.from_number:
            await redis_client.store_call_initialization_values(
                from_number=request.from_number,
                org_id=org_id,
                initialization_values=initialization_values
            )
            GlobalLogger.info("Returning success after storing initialization values in redis")
            return JSONResponse(status_code=200, content={"success": True})
        else:
            # No number provided - use high-level allocator
            # Agent targeting is required for rolling number allocation
            if not request.agent_id and not request.agent_template_id:
                return JSONResponse(
                    status_code=400,
                    content={"error": "agent_id or agent_template_id is required when from_number is not provided"}
                )

            rolling_phone_number = await allocate_number(
                org_id=org_id,
                redis_client=redis_client,
                agent_id=request.agent_id,
                agent_template_id=request.agent_template_id,
            )
            GlobalLogger.info(f"Fetched rolling phone number: {rolling_phone_number}")

            if rolling_phone_number:
                await redis_client.store_call_initialization_values(
                    from_number=rolling_phone_number,
                    org_id=org_id,
                    initialization_values=initialization_values
                )
                GlobalLogger.info("Returning rolling phone number after storing initialization values in redis")
                return JSONResponse(status_code=200, content={"gigaml_number": rolling_phone_number})

            return JSONResponse(status_code=400, content={"error": "No rolling phone number available"})
    except HTTPException:
        raise
    except Exception as e:
        GlobalLogger.error(f"Error in initialize endpoint: {e!s}")
        raise HTTPException(status_code=500, detail=str(e)) from e
