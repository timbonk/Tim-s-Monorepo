import asyncio
import html
import json
import re
import traceback
from typing import Any

import resend
from fastapi import APIRouter, Request, Response, status
from shared.schemas import OpenAIMessage
from shared.utils.vault import get_secret_async
from svix.webhooks import Webhook, WebhookVerificationError

from agents.chat.chat_session import ChatSession
from agents.chat.metrics.types import ChatStatus
from agents.utils import get_chat_ticket_id
from api.external.email_thread_service import EmailThreadService
from clients.giga_support_client import GigaSupportClient
from clients.redis_client import RedisClient
from communication_manager.types import ResponseType
from logger import GlobalLogger
from metrics.constants import EMAIL_INDEX_PREFIX
from metrics.elastic_client import ElasticClient
from metrics.utils import MetricsType

router = APIRouter()

# Redis-based dedupe to survive process restarts
_DEDUP_PREFIX = "resend:webhook:"
_DEDUP_TTL_SECONDS = 5 * 60
_redis_client = RedisClient()

# Background task tracking for fire-and-forget operations
_background_tasks: set[asyncio.Task] = set()


@router.post("/resend/webhook")
async def resend_webhook(request: Request) -> Response:
    """Handle Resend inbound webhooks (currently only email.received)."""
    raw_body: bytes = await request.body()

    svix_id = request.headers.get("svix-id")
    svix_timestamp = request.headers.get("svix-timestamp")
    svix_signature = request.headers.get("svix-signature")

    GlobalLogger.info(f"Resend headers: {request.headers}")
    GlobalLogger.info(f"Resend body: {await request.body()}")

    if not all([svix_id, svix_timestamp, svix_signature]):
        GlobalLogger.warning("Resend webhook missing Svix headers")
        return Response(status_code=status.HTTP_400_BAD_REQUEST, content="missing_svix_headers")

    signing_secret = await get_secret_async("RESEND_INBOUND_SIGNING_SECRET")
    if not signing_secret:
        GlobalLogger.error("Resend webhook signing secret not configured")
        return Response(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, content="signing_secret_missing")

    try:
        Webhook(signing_secret).verify(
            raw_body,
            {
                "svix-id": svix_id,
                "svix-timestamp": svix_timestamp,
                "svix-signature": svix_signature,
            },
        )
    except WebhookVerificationError:
        GlobalLogger.warning("Resend webhook signature verification failed", extra={"svix_id": svix_id})
        return Response(status_code=status.HTTP_401_UNAUTHORIZED, content="invalid_signature")
    except Exception as e:
        GlobalLogger.error(f"Resend webhook verification error: {e}", extra={"svix_id": svix_id})
        return Response(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, content="verification_error")

    try:
        payload: dict[str, Any] = json.loads(raw_body or b"{}")
    except Exception as e:
        GlobalLogger.warning(f"Resend webhook JSON parse error: {e}", extra={"svix_id": svix_id})
        return Response(status_code=status.HTTP_400_BAD_REQUEST, content="invalid_json")

    event_type = payload.get("type")
    if event_type != "email.received":
        GlobalLogger.info(
            f"Ignoring Resend event type: {event_type}",
            extra={"svix_id": svix_id},
        )
        return Response(status_code=status.HTTP_200_OK)

    if svix_id:
        try:
            redis_key = f"{_DEDUP_PREFIX}{svix_id}"
            was_set = await _redis_client.client.set(
                redis_key,
                "1",
                ex=_DEDUP_TTL_SECONDS,
                nx=True,
            )
            GlobalLogger.info(f"Resend dedup check: svix_id={svix_id}, was_set={was_set}")
            if not was_set:
                GlobalLogger.info("Duplicate Resend event skipped", extra={"svix_id": svix_id})
                return Response(status_code=status.HTTP_200_OK)
        except Exception as e:
            # Fail open on dedupe errors to avoid blocking processing
            GlobalLogger.warning(f"Resend dedupe Redis error: {e}", extra={"svix_id": svix_id})

    data: dict[str, Any] = payload.get("data", {}) or {}
    attachments = data.get("attachments") or []

    GlobalLogger.info(
        "Resend email.received event",
        extra={
            "svix_id": svix_id,
            "email_id": data.get("email_id"),
            "message_id": data.get("message_id"),
            "from": data.get("from"),
            "to": data.get("to"),
            "subject": data.get("subject"),
            "attachments_count": len(attachments),
            "created_at": data.get("created_at") or payload.get("created_at"),
        },
    )

    # Extract to_email (may be a list)
    to_email = data.get("to")
    if isinstance(to_email, list):
        to_email = to_email[0] if to_email else None

    if not to_email:
        GlobalLogger.warning("Resend webhook missing to address", extra={"svix_id": svix_id})
        return Response(status_code=status.HTTP_200_OK)

    # Look up agent via email routing
    try:
        agent_config = await GigaSupportClient.get_agent_details(
            email_address=to_email,
            channel="chat"
        )
    except Exception as e:
        # No route found - silently drop
        GlobalLogger.info(f"No email route for {to_email}, dropping: {e}", extra={"svix_id": svix_id})
        return Response(status_code=status.HTTP_200_OK)

    org_id = agent_config.get("org_id")
    from_email = data.get("from")
    email_id = data.get("email_id")
    message_id = data.get("message_id")

    if not org_id or not from_email or not email_id or not message_id:
        GlobalLogger.warning(
            "Missing required email fields",
            extra={
                "svix_id": svix_id,
                "has_org_id": bool(org_id),
                "has_from_email": bool(from_email),
                "has_email_id": bool(email_id),
                "has_message_id": bool(message_id),
            }
        )
        return Response(status_code=status.HTTP_200_OK)

    task = asyncio.create_task(
        _process_email(
            org_id=org_id,
            agent_config=agent_config,
            email_id=email_id,
            from_email=from_email,
            to_email=to_email,
            subject=data.get("subject") or "",
            message_id=message_id,
        )
    )
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)

    return Response(status_code=status.HTTP_200_OK)


async def _process_email(
    org_id: str,
    agent_config: dict,
    email_id: str,
    from_email: str,
    to_email: str,
    subject: str,
    message_id: str,
) -> None:
    """Process inbound email and generate agent response."""
    try:
        GlobalLogger.set_context(
            org_id=org_id,
            from_email=from_email,
            to_email=to_email,
            email_id=email_id,
            channel="email",
        )
        GlobalLogger.info(f"Processing inbound email from {from_email} to {to_email}, email_id: {email_id}")

        resend.api_key = await get_secret_async("RESEND_API_KEY")
        email_data = await asyncio.to_thread(resend.Emails.Receiving.get, email_id)

        GlobalLogger.info(f"Email data: {email_data}")

        # Extract threading headers from API response (webhook doesn't have them)
        api_headers = email_data.get("headers", {}) or {}
        in_reply_to = api_headers.get("in-reply-to") or api_headers.get("In-Reply-To")
        references_raw = api_headers.get("references") or api_headers.get("References") or ""

        # Resend returns references as JSON array string, not space-separated
        if references_raw.startswith("["):
            try:
                reference_ids = json.loads(references_raw)
            except json.JSONDecodeError:
                reference_ids = [r.strip() for r in references_raw.split() if r.strip()]
        else:
            reference_ids = [r.strip() for r in references_raw.split() if r.strip()]

        es = ElasticClient(MetricsType.EMAIL)
        thread_service = EmailThreadService(es, org_id)
        existing_doc = await thread_service.find_thread(in_reply_to, reference_ids)

        if existing_doc:
            conversation_id = existing_doc.get("conversation_id")
            GlobalLogger.set_context(conversation_id=conversation_id)
            await thread_service.append_message_id(conversation_id, message_id)
            session = ChatSession(
                conversation_id=conversation_id,
                agent_config=agent_config,
                elastic_client=es,
                org_id=org_id,
                index_prefix=EMAIL_INDEX_PREFIX,
                channel="email",
            )
            await session.load_existing_session(existing_doc)
            await session.update_status(ChatStatus.PROCESSING)
        else:
            conversation_id = get_chat_ticket_id(prefix="email_")
            GlobalLogger.set_context(conversation_id=conversation_id)

            channel_metadata = {
                "email_from": {"email": from_email},
                "email_to": [{"email": to_email}],
                "subject": subject,
                "thread_message_ids": [message_id],
            }

            session = ChatSession(
                conversation_id=conversation_id,
                agent_config=agent_config,
                elastic_client=es,
                org_id=org_id,
                index_prefix=EMAIL_INDEX_PREFIX,
                channel_metadata=channel_metadata,
                channel="email",
            )
            await session.initialize_new_session(send_welcome_message=False)

        formatted_content = _format_email_for_llm(email_data, subject)
        user_message = OpenAIMessage(
            message_id=message_id or email_id,
            role="user",
            content=[{"type": "text", "text": formatted_content}],
        )

        # 6. Process message through agent
        result = await session.process_message(user_message)

        # 7. Send email reply (Phase 2)
        if result.response_type == ResponseType.MESSAGE:
            response_text = result.response_message.get_text_content()
            if response_text:
                from_name = agent_config.get("email_from_name") or "Support"
                reply_subject = subject if subject.lower().startswith("re:") else f"Re: {subject}"
                thread_refs = await thread_service.get_thread_references(conversation_id)

                successful, sent_message_id = await _send_email_reply(
                    from_address=f"{from_name} <{to_email}>",
                    to_email=from_email,
                    subject=reply_subject,
                    body_html=_format_response_as_html(response_text),
                    in_reply_to=message_id,
                    references=thread_refs,
                )

                if sent_message_id:
                    await thread_service.append_message_id(conversation_id, sent_message_id)
                if successful:
                    await session.update_status(ChatStatus.AWAITING_CUSTOMER)
    except Exception as e:
        GlobalLogger.error(f"Error processing inbound email: {e}, traceback: {traceback.format_exc()}")


def _get_email_body(email_data: dict) -> str:
    """Extract email body, preferring text over HTML for cleaner LLM processing."""
    text_body = (email_data.get('text') or '').strip()
    html_body = (email_data.get('html') or '').strip()

    # Prefer text if it has meaningful content
    # Fall back to HTML if text is suspiciously short compared to HTML
    # (some clients send minimal text like "View in browser" with full HTML)
    if text_body and (not html_body or len(text_body) > len(html_body) * 0.3):
        return text_body

    # HTML fallback - strip tags for cleaner LLM input
    if html_body:
        # Remove style/script blocks entirely
        clean = re.sub(r'<(style|script)[^>]*>.*?</\1>', '', html_body, flags=re.DOTALL | re.IGNORECASE)
        # Remove HTML tags
        clean = re.sub(r'<[^>]+>', ' ', clean)
        # Decode HTML entities
        clean = html.unescape(clean)
        # Normalize whitespace
        clean = re.sub(r'\s+', ' ', clean).strip()
        return clean

    return ''


def _format_email_for_llm(email_data: dict, subject: str) -> str:
    """Format email with metadata header for LLM processing."""
    header = f"""--- EMAIL METADATA ---
From: {email_data.get('from', 'Unknown')}
To: {email_data.get('to', 'Unknown')}
CC: {email_data.get('cc') or 'None'}
BCC: {email_data.get('bcc') or 'None'}
Subject: {subject}
Date: {email_data.get('created_at', 'Unknown')}
--- EMAIL BODY ---
"""
    body = _get_email_body(email_data)
    return header + body


async def _send_email_reply(
    from_address: str,
    to_email: str,
    subject: str,
    body_html: str,
    in_reply_to: str,
    references: list[str],
) -> tuple[bool, str | None]:
    """Send email reply via Resend. Returns (success, message_id) tuple."""
    try:
        ref_chain = list(references)
        if in_reply_to and in_reply_to not in ref_chain:
            ref_chain.append(in_reply_to)

        params = {
            "from": from_address,
            "to": [to_email],
            "subject": subject,
            "html": body_html,
            "headers": {
                "In-Reply-To": in_reply_to,
                "References": " ".join(ref_chain),
            },
        }

        response = await asyncio.to_thread(resend.Emails.send, params)
        email_id = response.get("id")
        if not email_id:
            return False, None

        # Fetch the sent email to get the actual Message-ID header
        sent_email = await asyncio.to_thread(resend.Emails.get, email_id)
        return True, sent_email.get("message_id")
    except Exception as e:
        GlobalLogger.error(f"Failed to send email reply: {e}")
        return False, None


def _format_response_as_html(text: str) -> str:
    """Convert plain text response to simple HTML."""
    escaped = html.escape(text)
    return f"<div style='font-family: sans-serif;'>{escaped.replace(chr(10), '<br>')}</div>"
