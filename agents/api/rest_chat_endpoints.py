"""
REST chat API endpoints for Coinbase and other REST integrations.
"""

import socket

from fastapi import APIRouter, Depends, HTTPException
from shared.schemas import OpenAIMessage

from agents.chat.chat_session import ChatSession
from agents.chat.exceptions import EndTicketSuccess, TransferSuccess
from agents.chat.metrics.types import ChatStatus
from agents.utils import get_chat_ticket_id
from api.auth import AuthenticatedUser, require_auth
from api.chat_helpers import (
    chat_metrics_client,
    get_agent_config,
    get_session_doc_by_ticket_id,
)
from communication_manager.session_coordination_store import SessionCoordinationStore
from communication_manager.types import (
    CloseSessionRequest,
    CloseSyncSessionResponse,
    InitiateSyncSessionResponse,
    ReceiveMessageRequest,
    ResponseType,
    SendSyncMessageResponse,
    SummarizeSyncSessionResponse,
    SyncMessage,
    TicketSessionRequest,
)
from constants import COINBASE_ORG_ID, DEV_GIGA_ORG_ID, LOCAL_GIGA_ORG_ID, PROD_GIGA_ORG_ID
from logger import GlobalLogger
from metrics.constants import CHAT_INDEX_PREFIX

router = APIRouter()
coordination_store = SessionCoordinationStore()

# Coinbase: transfer reasons (lowercase) -> bot_switch intents
_COINBASE_BOT_SWITCH_INTENTS: dict[str, str] = {
    "tax": "Tax",
}


@router.post("/initiate-session", response_model=InitiateSyncSessionResponse)
async def initiate_session(
    request: TicketSessionRequest,
    user: AuthenticatedUser = Depends(require_auth),
) -> InitiateSyncSessionResponse:
    """Initialize a new REST chat session"""
    org_id = user.org_id
    GlobalLogger.info(
        f"Initiating REST session for ticket_id: {request.ticket_id}, "
        f"agent_id: {request.agent_id}, org_id: {org_id}"
    )

    try:
        conversation_id = get_chat_ticket_id(prefix="rest_")

        GlobalLogger.set_context(
            external_conversation_id=request.ticket_id,
            ticket_medium="chat",
            channel="api",
            hostname=socket.gethostname(),
            org_id=org_id,
            agent_id=request.agent_id if request.agent_id else "",
            agent_template_id=request.agent_template_id if request.agent_template_id else "",
            agent_name="",
            conversation_id=conversation_id,
        )

        if not any([request.agent_id, request.agent_template_id]):
            raise HTTPException(
                status_code=400,
                detail="Either agent_id or agent_template_id must be provided",
            )
        # If chat history is provided, we don't need to send a welcome message
        user_login_flow = False
        if request.chat_history:
            request.send_welcome_message = False
            user_login_flow = True  # Very specific to coinbase login flow.

        # Check if session already exists
        existing_doc, external_conversation_id = await get_session_doc_by_ticket_id(
            org_id, request.ticket_id
        )
        if existing_doc and external_conversation_id:
            GlobalLogger.warning(
                f"Session already exists for {request.ticket_id}, returning existing session"
            )
            return InitiateSyncSessionResponse(message=None)

        # Fetch agent config
        agent_config = await get_agent_config(
            request.agent_id, request.agent_template_id, org_id=org_id
        )

        # Create ChatSession
        session = ChatSession(
            conversation_id=conversation_id,
            external_conversation_id=request.ticket_id,
            agent_config=agent_config,
            elastic_client=chat_metrics_client,
            org_id=org_id,
            from_number=None,
            to_number=None,
            channel="api",
        )

        # Initialize session with provided history and initialization values
        welcome_message = await session.initialize_new_session(
            initialization_values=request.initialization_values,
            initial_history=request.chat_history,
            send_welcome_message=request.send_welcome_message,
            user_login_flow=user_login_flow,
        )

        GlobalLogger.info(f"Successfully initiated REST session for ticket_id: {request.ticket_id}")
        return InitiateSyncSessionResponse(message=welcome_message)

    except HTTPException:
        raise
    except TransferSuccess:
        GlobalLogger.warning(
            f"Initial history triggered transfer for ticket_id {request.ticket_id}"
        )
        raise HTTPException(
            status_code=400,
            detail="Initial conversation history triggered a transfer. Cannot initialize session with this history.",
        ) from None
    except EndTicketSuccess:
        GlobalLogger.warning(
            f"Initial history triggered ticket close for ticket_id {request.ticket_id}"
        )
        raise HTTPException(
            status_code=400,
            detail="Initial conversation history triggered ticket closure. Cannot initialize session with this history.",
        ) from None
    except Exception as e:
        GlobalLogger.error(
            f"Error initiating REST session for ticket_id {request.ticket_id}: {e!s}"
        )
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.post("/send-message", response_model=SendSyncMessageResponse)
async def send_message(
    request: ReceiveMessageRequest,
    user: AuthenticatedUser = Depends(require_auth),
) -> SendSyncMessageResponse:
    """Send a message and get REST response for a given ticket_id"""
    org_id = user.org_id
    message_id = request.message.message_id
    GlobalLogger.info(
        f"Received REST message for ticket_id: {request.ticket_id}, message_id: {message_id}"
    )

    try:
        if not message_id:
            raise HTTPException(status_code=400, detail="message_id is required")

        GlobalLogger.set_context(
            external_conversation_id=request.ticket_id,
            ticket_medium="chat",
            channel="api",
            hostname=socket.gethostname(),
            org_id=org_id,
        )

        # Check response cache BEFORE lock (fast path for retries)
        cached = await coordination_store.get_cached_response(
            org_id, "rest", request.ticket_id, message_id
        )
        if cached:
            GlobalLogger.info(
                f"Returning cached response for message {message_id}, ticket_id: {request.ticket_id}"
            )
            return SendSyncMessageResponse.model_validate_json(cached)

        # Acquire lock
        lock_acquired = await coordination_store.acquire_lock(org_id, "rest", request.ticket_id)
        if not lock_acquired:
            raise HTTPException(status_code=409, detail="Session is already being processed")

        try:
            # Re-check cache after lock (race condition guard)
            cached = await coordination_store.get_cached_response(
                org_id, "rest", request.ticket_id, message_id
            )
            if cached:
                GlobalLogger.info(
                    f"Returning cached response (post-lock) for message {message_id}, ticket_id: {request.ticket_id}"
                )
                return SendSyncMessageResponse.model_validate_json(cached)

            # Get existing session doc
            doc, conversation_id = await get_session_doc_by_ticket_id(org_id, request.ticket_id)
            if not doc or not conversation_id:
                raise HTTPException(status_code=404, detail="Session not found")

            GlobalLogger.set_context(conversation_id=conversation_id)
            # Get agent config with fallback
            agent_config = doc.get("agent_config")
            if not agent_config:
                GlobalLogger.error(
                    f"No agent config found in ES document for {conversation_id}, fetching from API"
                )
                # Fallback: fetch from API if missing from ES doc
                agent_config = await get_agent_config(
                    agent_id=doc.get("agent_id"),
                    agent_template_id=doc.get("agent_template_id"),
                    org_id=org_id,
                )

            # Create ChatSession
            session = ChatSession(
                conversation_id=conversation_id,
                external_conversation_id=request.ticket_id,
                agent_config=agent_config,
                elastic_client=chat_metrics_client,
                org_id=org_id,
                from_number=None,
                to_number=None,
                channel="api",
            )

            # Load existing session state
            await session.load_existing_session(es_doc=doc)

            # Apply any store updates before processing the message
            session.apply_store_updates(request.store_updates)

            # Convert SyncMessage to OpenAIMessage
            user_message = OpenAIMessage(
                message_id=request.message.message_id,
                role=request.message.role,
                content=request.message.content,
            )

            # Process message
            result = await session.process_message(user_message)

            GlobalLogger.info(
                f"Successfully processed message {message_id} for ticket_id: {request.ticket_id}"
            )

            final_response_type = result.response_type
            metadata = None

            # Hardcoded bot switch response type for Coinbase and Giga local/dev/prod orgs
            if (
                (
                    org_id == COINBASE_ORG_ID
                    or org_id in [LOCAL_GIGA_ORG_ID, DEV_GIGA_ORG_ID, PROD_GIGA_ORG_ID]
                )
                and result.response_type == ResponseType.TRANSFER
                and result.transfer_reason
            ):
                intent = _COINBASE_BOT_SWITCH_INTENTS.get(result.transfer_reason.lower())
                if intent:
                    final_response_type = ResponseType.BOT_SWITCH
                    metadata = {"intent": intent}

            response = SendSyncMessageResponse(
                response_type=final_response_type,
                message=SyncMessage(
                    message_id=result.response_message.message_id,
                    role="assistant",
                    content=result.response_message.content,
                ),
                # Not sending this yet.
                # sources=result.response_message.sources,
                metadata=metadata,
            )

            # Cache the response for retries (non-fatal if Redis fails)
            try:
                await coordination_store.cache_response(
                    org_id, "rest", request.ticket_id, message_id, response.model_dump_json()
                )
            except Exception as cache_err:
                GlobalLogger.warning(
                    f"Failed to cache response for message {message_id}: {cache_err}"
                )

            return response
        finally:
            # Always release lock
            await coordination_store.release_lock(org_id, "rest", request.ticket_id)

    except HTTPException:
        raise
    except Exception as e:
        GlobalLogger.error(
            f"Error processing REST message for ticket_id {request.ticket_id}: {e!s}"
        )
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.put("/close-session", response_model=CloseSyncSessionResponse)
async def close_session(
    request: CloseSessionRequest,
    user: AuthenticatedUser = Depends(require_auth),
) -> CloseSyncSessionResponse:
    """Close a REST chat session"""
    org_id = user.org_id
    GlobalLogger.info(f"Closing REST session for ticket_id: {request.ticket_id}")

    try:
        GlobalLogger.set_context(
            external_conversation_id=request.ticket_id,
            ticket_medium="chat",
            channel="api",
            hostname=socket.gethostname(),
            org_id=org_id,
        )

        # Get existing session doc
        doc, conversation_id = await get_session_doc_by_ticket_id(org_id, request.ticket_id)
        if not doc or not conversation_id:
            raise HTTPException(status_code=404, detail="Session not found")

        GlobalLogger.set_context(conversation_id=conversation_id)
        # Check if already closed
        current_status = doc.get("status")
        if current_status != ChatStatus.PROCESSING:
            GlobalLogger.warning(f"Session {conversation_id} already in status {current_status}")
            return CloseSyncSessionResponse(success=True, message="Session already closed")

        # Get agent config with fallback
        agent_config = doc.get("agent_config")
        if not agent_config:
            # Fallback: fetch from API if missing from ES doc
            GlobalLogger.error(
                f"No agent config found in ES document for {conversation_id}, fetching from API"
            )
            agent_config = await get_agent_config(
                agent_id=doc.get("agent_id"),
                agent_template_id=doc.get("agent_template_id"),
                org_id=org_id,
            )

        # Create ChatSession
        session = ChatSession(
            conversation_id=conversation_id,
            external_conversation_id=request.ticket_id,
            agent_config=agent_config,
            elastic_client=chat_metrics_client,
            org_id=org_id,
            from_number=None,
            to_number=None,
            channel="api",
        )

        # Load existing session state
        await session.load_existing_session(es_doc=doc)

        # Close session
        success = await session.close_session(status=ChatStatus.USER_ENDED)

        if not success:
            raise HTTPException(status_code=500, detail="Failed to close session")

        GlobalLogger.info(f"Successfully closed REST session for ticket_id: {request.ticket_id}")
        return CloseSyncSessionResponse(success=True, message="Session closed successfully")

    except HTTPException:
        raise
    except Exception as e:
        GlobalLogger.error(f"Error closing REST session for ticket_id {request.ticket_id}: {e!s}")
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.get("/summarize/{ticket_id}", response_model=SummarizeSyncSessionResponse)
async def summarize_session(
    ticket_id: str,
    user: AuthenticatedUser = Depends(require_auth),
) -> SummarizeSyncSessionResponse:
    """Summarize a REST chat session"""
    org_id = user.org_id
    GlobalLogger.info(f"Summarizing REST session for ticket_id: {ticket_id}")

    try:
        GlobalLogger.set_context(
            external_conversation_id=ticket_id,
            ticket_medium="chat",
            channel="api",
            hostname=socket.gethostname(),
            org_id=org_id,
        )

        index = f"{CHAT_INDEX_PREFIX}{org_id}"
        try:
            docs = await chat_metrics_client.search_docs_by_field(
                index=index,
                field="external_conversation_id",
                value=ticket_id,
                size=1,
            )
        except Exception as exc:
            GlobalLogger.error(f"Error querying Elasticsearch for ticket_id {ticket_id}: {exc}")
            raise HTTPException(
                status_code=500,
                detail="Failed to fetch summary. Please try again later.",
            ) from exc

        if not docs:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found in session analysis records.",
            )

        session_analysis = docs[0].get("session_analysis") or {}
        summary = session_analysis.get("summary")
        if not summary:
            raise HTTPException(
                status_code=404,
                detail="Summary not available yet for this conversation.",
            )

        GlobalLogger.info(
            f"Successfully fetched summary from Elasticsearch for ticket_id: {ticket_id}"
        )
        return SummarizeSyncSessionResponse(summary=summary)

    except HTTPException:
        raise
    except Exception as e:
        GlobalLogger.error(f"Error summarizing REST session for ticket_id {ticket_id}: {e!s}")
        raise HTTPException(status_code=500, detail=str(e)) from e
