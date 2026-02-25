# API endpoints.
# These will depend on redis client

import socket

from fastapi import APIRouter, Depends, HTTPException, Response

from agents.utils import get_chat_ticket_id
from api.auth import AuthenticatedUser, require_auth
from communication_manager.types import (
    CloseSessionRequest,
    ReceiveMessageRequest,
    TicketSession,
    TicketSessionRequest,
)
from communication_manager.webhooks.redis_client import WebhookRedisClient
from logger import GlobalLogger

router = APIRouter()
redis_client = WebhookRedisClient()

@router.post("/initiate-session")
async def initiate_session(
    request: TicketSessionRequest,
    user: AuthenticatedUser = Depends(require_auth),
) -> Response:
    """Initialize a new chat session"""
    org_id = user.org_id
    GlobalLogger.info(f"Initiating session for ticket_id: {request.ticket_id}, agent_id: {request.agent_id} org_id: {org_id}")
    try:
        # agent_config: dict = await GigaSupportClient.get_agent_details(agent_id=request.agent_id)
        # chat_config = ChatAgentConfig(**agent_config)

        # if not chat_config.is_public:
        #     success, error_message = await validate_authorization(authorization, chat_config.org_id)
        #     if not success:
        #         return Response(status_code=401, content=error_message)

        if not any([request.agent_id, request.agent_template_id]):
            raise HTTPException(status_code=400, detail="Either agent_id or agent_template_id must be provided")

        # Check if session already exists
        existing_session: bool = await redis_client.check_if_session_exists(org_id, request.ticket_id)
        if existing_session:
            GlobalLogger.info(f"Session already exists for ticket_id: {request.ticket_id}")
            return Response(status_code=200, content="Session already exists")

        # Create ticket session ID
        internal_ticket_id = get_chat_ticket_id()
        session: TicketSession = TicketSession(
            internal_ticket_id=internal_ticket_id,
            external_ticket_id=request.ticket_id,
            agent_id=request.agent_id,
            agent_template_id=request.agent_template_id,
            org_id=org_id,
            initialization_values=request.initialization_values,
            chat_history=request.chat_history,
            is_resumed=False,
            identity=None,
        )

        GlobalLogger.set_context(
            conversation_id=session.internal_ticket_id,
            external_conversation_id=session.external_ticket_id,
            ticket_medium="chat",
            channel="webhook",
            hostname=socket.gethostname(),
            org_id=session.org_id,
            agent_id=session.agent_id if session.agent_id else "",
            agent_template_id=session.agent_template_id if session.agent_template_id else "",
            agent_name="",
        )

        # Create new session
        GlobalLogger.info(f"Creating new session with data: {session.model_dump()}")
        await redis_client.add_session(session)

        GlobalLogger.info(f"Successfully initiated session for ticket_id: {request.ticket_id}")
        return Response(status_code=200, content="Session initiated successfully")
    except Exception as e:
        GlobalLogger.error(f"Error initiating session for ticket_id {request.ticket_id}: {e!s}")
        raise HTTPException(status_code=500, detail=str(e)) from e

@router.post("/close-session")
async def close_session(
    request: CloseSessionRequest,
    user: AuthenticatedUser = Depends(require_auth),
) -> Response:
    """Close an existing chat session"""
    org_id = user.org_id
    try:
        GlobalLogger.set_context(
            external_conversation_id=request.ticket_id,
            ticket_medium="chat",
            hostname=socket.gethostname(),
            org_id=org_id,
            channel="webhook",
        )

        GlobalLogger.info(f"Attempting to close session for ticket_id: {request.ticket_id}")

        # This should be atomic
        session_exists: bool = await redis_client.check_if_session_exists(org_id, request.ticket_id)
        if not session_exists:
            GlobalLogger.error(f"Session not found for ticket_id: {request.ticket_id}")
            raise HTTPException(status_code=404, detail="Session not found")

        GlobalLogger.info(f"Closing session with reason: {request.reason}, status: {request.status}")
        await redis_client.set_ticket_termination(org_id, request.ticket_id)
        GlobalLogger.info(f"Successfully closed session for ticket_id: {request.ticket_id}")

        return Response(status_code=200, content="Session closed successfully")
    except HTTPException:
        raise
    except Exception as e:
        GlobalLogger.error(f"Error closing session for ticket_id {request.ticket_id}: {e!s}")
        raise HTTPException(status_code=500, detail=str(e)) from e

@router.post("/receive-message")
async def receive_message(
    request: ReceiveMessageRequest,
    user: AuthenticatedUser = Depends(require_auth),
) -> Response:
    """Handle incoming message from user"""
    org_id = user.org_id
    try:
        GlobalLogger.set_context(
            external_conversation_id=request.ticket_id,
            ticket_medium="chat",
            hostname=socket.gethostname(),
            org_id=org_id,
            channel="webhook",
        )

        GlobalLogger.info(f"Received message for ticket_id: {request.ticket_id}, message_id: {request.message_id}")

        # Check session and message existence in a single atomic operation
        session_exists, message_exists = await redis_client.check_if_session_and_message_exist(
            org_id,
            request.ticket_id,
            request.message_id
        )

        if not session_exists:
            GlobalLogger.error(f"Session not found for ticket_id: {request.ticket_id}")
            raise HTTPException(status_code=404, detail="Session not found")

        if message_exists:
            GlobalLogger.info(f"Message {request.message_id} already processed for ticket_id: {request.ticket_id}")
            return Response(status_code=200, content="Message already processed")

        GlobalLogger.info(f"Adding message {request.message_id} to unprocessed queue for ticket_id: {request.ticket_id}")
        # Question: Why dont we use the message_id from the message itself?
        await redis_client.add_unprocessed_message(request, org_id)
        GlobalLogger.info(f"Successfully queued message {request.message_id} for ticket_id: {request.ticket_id}")
        return Response(status_code=200, content="Message queued successfully")
    except HTTPException:
        raise
    except Exception as e:
        GlobalLogger.error(f"Error processing message for ticket_id {request.ticket_id}: {e!s}")
        raise HTTPException(status_code=500, detail=str(e)) from e
