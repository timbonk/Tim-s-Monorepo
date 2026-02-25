"""
Internal API endpoints for service-to-service communication.

These endpoints use Authorization: Bearer <token> header for authentication
and are called by internal services like the jobs cron jobs.
"""

import socket

from fastapi import APIRouter, HTTPException, Security

from agents.chat.chat_session import ChatSession
from agents.chat.metrics.types import ChatStatus
from api.auth import require_service_auth
from api.chat_helpers import (
    chat_metrics_client,
    get_agent_config,
    get_session_doc_by_conversation_id,
)
from communication_manager.session_coordination_store import SessionCoordinationStore
from communication_manager.types import (
    CloseSyncSessionResponse,
    InternalCloseSessionRequest,
)
from logger import GlobalLogger

router = APIRouter()
coordination_store = SessionCoordinationStore()


@router.put("/close-session", response_model=CloseSyncSessionResponse)
async def close_session_internal(
    request: InternalCloseSessionRequest,
    _: str = Security(require_service_auth({"jobs"})),
) -> CloseSyncSessionResponse:
    """Close a chat session by conversation_id (internal auth).

    This endpoint is used by the stale session cleanup cron job to close
    inactive sessions across all ChatSession-based channels:
    - API (rest_*)
    - WhatsApp (whatsapp_*)
    - SMS (sms_*)
    - Email (email_*)

    Uses conversation_id directly for lookup (ES document ID).
    Requires Authorization: Bearer <token> header.

    Note: This does NOT work for WebSocket-based sessions which use Redis
    signaling instead of direct ES updates.
    """
    GlobalLogger.info(f"[Internal] Closing session: {request.conversation_id}")

    try:
        GlobalLogger.set_context(
            conversation_id=request.conversation_id,
            ticket_medium="chat",
            channel="internal",
            hostname=socket.gethostname(),
            org_id=request.org_id,
        )

        # Get session doc by conversation_id directly
        doc = await get_session_doc_by_conversation_id(request.org_id, request.conversation_id)

        if not doc:
            GlobalLogger.warning(f"Session not found: {request.conversation_id}")
            raise HTTPException(status_code=404, detail="Session not found")

        # Check if already closed
        current_status = doc.get("status")
        if current_status != ChatStatus.PROCESSING:
            GlobalLogger.info(f"Session {request.conversation_id} already in status {current_status}")
            return CloseSyncSessionResponse(success=True, message="Session already closed")

        # Determine channel from conversation_id prefix for locking
        channel = "api"  # default
        if request.conversation_id.startswith("whatsapp_"):
            channel = "whatsapp"
        elif request.conversation_id.startswith("sms_"):
            channel = "sms"
        elif request.conversation_id.startswith("email_"):
            channel = "email"

        # Try to acquire lock - if session is actively being used, skip closing
        external_id = doc.get("external_conversation_id") or request.conversation_id
        lock_acquired = await coordination_store.acquire_lock(
            request.org_id, channel, external_id
        )

        if not lock_acquired:
            # Session is actively being used, skip closing (will retry next cron run)
            GlobalLogger.info(f"Session {request.conversation_id} is locked (active use), skipping close")
            return CloseSyncSessionResponse(success=True, message="Session in active use, skipped")

        try:
            # Get agent config with fallback
            agent_config = doc.get("agent_config")
            if not agent_config:
                GlobalLogger.error(f"No agent config in ES doc for {request.conversation_id}, fetching from API")
                agent_config = await get_agent_config(
                    agent_id=doc.get("agent_id"),
                    agent_template_id=doc.get("agent_template_id"),
                    org_id=request.org_id,
                )

            # Create ChatSession
            session = ChatSession(
                conversation_id=request.conversation_id,
                external_conversation_id=external_id,
                agent_config=agent_config,
                elastic_client=chat_metrics_client,
                org_id=request.org_id,
                from_number=doc.get("from_number"),
                to_number=doc.get("to_number"),
            )

            # Load existing session state and close
            # Use AGENT_ENDED since this is system-initiated (stale timeout), not user-initiated
            await session.load_existing_session(es_doc=doc)
            success = await session.close_session(status=ChatStatus.AGENT_ENDED)

            if not success:
                raise HTTPException(status_code=500, detail="Failed to close session")
        finally:
            # Always release lock
            await coordination_store.release_lock(request.org_id, channel, external_id)

        GlobalLogger.info(f"[Internal] Successfully closed session: {request.conversation_id}")
        return CloseSyncSessionResponse(success=True, message="Session closed successfully")

    except HTTPException:
        raise
    except Exception as e:
        GlobalLogger.error(f"[Internal] Error closing session {request.conversation_id}: {e!s}")
        raise HTTPException(status_code=500, detail=str(e)) from e

