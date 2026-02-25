"""Twilio WhatsApp and SMS inbound webhook endpoint.

Validates Twilio webhooks and delegates message handling to spawn_service.
Returns 200 immediately to meet Twilio's webhook SLA (<500ms).
"""
import os

import httpx
from fastapi import APIRouter, Request, Response
from shared.utils.vault import get_secret_async

from api.external.twilio_validation import WHATSAPP_PREFIX, validate_twilio_webhook
from chat_pump.spawn_service import HandleResult, handle_message
from logger import GlobalLogger

router = APIRouter()
TYPING_INDICATOR_URL = os.getenv(
    "TWILIO_TYPING_URL",
    "https://messaging.twilio.com/v2/Indicators/Typing.json",
)


@router.post("/twilio/inbound")
async def inbound_message(request: Request):
    """Handle inbound WhatsApp and SMS messages from Twilio."""
    # 1. Validate webhook and get data
    webhook_data, error_response = await validate_twilio_webhook(request)
    if error_response:
        return error_response

    form = webhook_data.form
    org_id = webhook_data.org_id
    cfg = webhook_data.config

    # 2. Extract message data
    from_number = form.get("From")
    to_number = form.get("To")
    body = form.get("Body", "")
    message_sid = form.get("MessageSid")

    missing = [k for k, v in {
        "From": from_number,
        "To": to_number,
        "MessageSid": message_sid,
    }.items() if not v]

    if missing:
        GlobalLogger.error(f"Missing required fields: {missing}")
        return Response(status_code=400, content=f"Missing required fields: {missing}")

    # Detect channel based on whatsapp: prefix
    is_whatsapp = from_number and from_number.startswith(WHATSAPP_PREFIX)
    channel = "whatsapp" if is_whatsapp else "sms"

    GlobalLogger.set_context(
        from_number=from_number,
        to_number=to_number,
        message_sid=message_sid,
        org_id=org_id,
        channel=channel
    )

    GlobalLogger.info(f"{channel.upper()} message received for org_id={org_id}")

    # 3. Handle message (idempotency check, enqueue, spawn pump)
    result = await handle_message(
        org_id=org_id,
        msg_id=message_sid,
        channel=channel,
        from_number=from_number,
        to_number=to_number,
        body=body,
        twilio_config=cfg,
    )

    if result == HandleResult.DUPLICATE:
        return Response(status_code=200)

    if result == HandleResult.ENQUEUE_FAILED:
        return Response(status_code=500)

    # 4. Send typing indicator (WhatsApp only - fire and forget)
    if is_whatsapp:
        try:
            auth_token = await get_secret_async(cfg.auth_token_secret_name)
            async with httpx.AsyncClient(timeout=2.0) as client:
                await client.post(
                    url=TYPING_INDICATOR_URL,
                    auth=(cfg.account_sid, auth_token),
                    data={
                        "messageId": str(message_sid),
                        "channel": "whatsapp"
                    }
                )
        except Exception as e:
            # Non-blocking - don't fail webhook for typing indicator
            GlobalLogger.warning(f"Failed to send typing indicator: {e}")

    # 5. Return 200 immediately (fast response to Twilio)
    return Response(status_code=200)
