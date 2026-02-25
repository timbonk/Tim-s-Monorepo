import json
import time
import uuid
from datetime import UTC, datetime
from typing import Any

import httpx
from fastapi import APIRouter, Request, Response
from livekit import api
from livekit.protocol.models import DataPacket
from livekit.protocol.room import SendDataRequest
from shared.utils.vault import get_secret_async

from api.external.twilio_validation import validate_twilio_webhook
from clients.giga_support_client import GigaSupportClient
from clients.redis_client import RedisClient
from communication_manager.types import WebhookConfig
from logger import GlobalLogger
from metrics.constants import CALL_INDEX_PREFIX, READ_ALIAS_SUFFIX
from metrics.elastic_client import ElasticClient
from metrics.utils import MetricsType
from utils.twilio_sms_utils import process_mms_media
from voice.pipeline.tools.send_sms.twilio_client import TwilioClientWrapper

from .dwr_messages import classify_dwr_reply

router = APIRouter()

def _get_org_index(org_id: str) -> str:
    return f"{CALL_INDEX_PREFIX}{org_id}{READ_ALIAS_SUFFIX}"


def _extract_reply_window_hours(agent_config: dict[str, Any] | None) -> int:
    """Extract reply_window_hours from agent_config dict; default to 24 if missing."""
    try:
        return ((agent_config.get("dwr") or {}).get("sms") or {}).get("reply_window_hours", 24)
    except Exception:
        return 24


async def _find_eligible_call(
    es: ElasticClient, index: str, to_number: str, from_number: str
) -> dict | None:
    # Find the most recent call matching numbers with capture_method=sms
    # We check if it already has a received_sid after fetching
    query = {
        "query": {
            "bool": {
                "must": [
                    # Match the dedicated SMS number stored under dwr.sms.phone_number
                    {"term": {"dwr.sms.phone_number": to_number}},
                    {"term": {"dwr.capture_method": "sms"}},
                    # Only calls from last 7 days
                    {"range": {"created_at": {"gte": "now-7d"}}},
                ],
                # Match customer number depending on call direction
                "should": [
                    {
                        "bool": {
                            "must": [
                                {"term": {"is_outbound": True}},
                                {"term": {"to_number": from_number}},
                            ]
                        }
                    },
                    {
                        "bool": {
                            "must": [
                                {
                                    # Check for both null and false of is_outbound
                                    "bool": {
                                        "should": [
                                            {"term": {"is_outbound": False}},
                                            {
                                                "bool": {
                                                    "must_not": [
                                                        {
                                                            "exists": {
                                                                "field": "is_outbound"
                                                            }
                                                        }
                                                    ]
                                                }
                                            },
                                        ],
                                        "minimum_should_match": 1,
                                    }
                                },
                                {"term": {"from_number": from_number}},
                            ]
                        }
                    },
                ],
                "minimum_should_match": 1,
            }
        },
        "sort": [{"dwr.sms.sent_at": {"order": "desc"}}],
        "size": 1,
        "_source": ["external_conversation_id", "call_id", "language", "agent_config", "dwr.sms.sent_at", "dwr.sms.received_sid"],
    }

    res = await es.client.search(index=index, body=query)
    hits = res.get("hits", {}).get("hits", [])

    if not hits:
        return None

    current_time_ms = int(time.time() * 1000)
    call_doc = hits[0].get("_source", {})
    call_id = call_doc.get("call_id")
    agent_config = call_doc.get("agent_config")
    sent_at = call_doc.get("dwr", {}).get("sms", {}).get("sent_at")
    received_sid = call_doc.get("dwr", {}).get("sms", {}).get("received_sid")

    # If this call already has a received_sid, ignore this message
    if received_sid:
        GlobalLogger.info(
            f"Call {call_id} already has a reply (received_sid={received_sid}), ignoring duplicate message"
        )
        return None

    if not sent_at:
        GlobalLogger.warning(f"No sent_at found for call_id={call_id}")
        return None

    reply_window_hours = _extract_reply_window_hours(agent_config)
    reply_window_ms = reply_window_hours * 60 * 60 * 1000

    # Check if current time is within reply window from sent_at
    if current_time_ms <= sent_at + reply_window_ms:
        return call_doc

    return None


@router.post("/twilio/inbound-sms")
async def inbound_sms(request: Request):
    # 1. Validate webhook and get data
    webhook_data, error_response = await validate_twilio_webhook(request)
    if error_response:
        return error_response

    form = webhook_data.form
    org_id = webhook_data.org_id
    cfg = webhook_data.config

    # 2. Extract message data
    if form.get("OptOutType"):
        GlobalLogger.info(f"Customer opted out of DWR: OptOutType: {form.get('OptOutType')}")
        return Response(status_code=200)

    from_number = form.get("From")
    to_number = form.get("To")
    body = form.get("Body", "")
    message_sid = form.get("MessageSid")
    received_at_ms = int(time.time() * 1000)

    GlobalLogger.info(f"Inbound SMS received for org_id={org_id} from={from_number} to={to_number} body={body} message_sid={message_sid} received_at_ms={received_at_ms}")

    # 3. Check Redis for active call (realtime SMS/MMS context)
    redis_client = RedisClient()
    active_call = await redis_client.get_active_call(
        org_id=org_id,
        customer_e164=from_number
    )

    if active_call and active_call.get("room", False):
        # Branch 1: Send SMS/MMS to live call via LiveKit
        GlobalLogger.info(
            f"Active call found for SMS/MMS from {from_number} - routing to LiveKit room",
            extra={
                "org_id": org_id,
                "customer_e164": from_number,
                "room": active_call.get("room"),
                "message_sid": message_sid,
            }
        )

        # Process MMS media if present
        images = []
        try:
            # Use Twilio credentials to download media
            account_sid = await get_secret_async("TWILIO_ACCOUNT_SID")
            if cfg and cfg.account_sid:
                account_sid = cfg.account_sid

            images = await process_mms_media(
                form=form,
                account_sid=account_sid,
                auth_token=await get_secret_async(cfg.auth_token_secret_name),
                org_id=org_id,
                call_id=active_call.get("room", ""),  # Use room name as call_id for S3 key
                message_sid=message_sid,
            )
        except Exception as e:
            GlobalLogger.error(
                f"Error processing MMS media, continuing with text only: {e}",
                extra={"error": str(e)}
            )

        # Build SMS/MMS payload for LiveKit
        sms_payload = {
            "type": "sms",  # Always use "sms" type; presence of images indicates MMS
            "from": from_number,
            "to": to_number,
            "body": body,
            "message_sid": message_sid,
            "received_at": received_at_ms,
        }

        # Add images if present (indicates MMS)
        if images:
            sms_payload["images"] = images

        GlobalLogger.info(
            f"Built {'MMS' if images else 'SMS'} payload for LiveKit delivery",
            extra={
                "has_images": len(images) > 0,
                "num_images": len(images),
                "room": active_call.get("room"),
            }
        )

        # Send to LiveKit room via data packet
        livekit_client = None
        try:
            livekit_client = api.LiveKitAPI()

            # Build SendDataRequest - broadcast to room, topic filter ensures only agent receives
            send_data_request = SendDataRequest(
                room=active_call.get("room", ""),
                data=json.dumps(sms_payload).encode(),
                kind=DataPacket.Kind.RELIABLE,
                topic="external.context",
            )

            await livekit_client.room.send_data(send=send_data_request)

            GlobalLogger.info(
                f"Successfully sent {'MMS' if images else 'SMS'} to LiveKit room",
                extra={
                    "room": active_call["room"],
                    "message_sid": message_sid,
                    "payload_size": len(json.dumps(sms_payload)),
                    "num_images": len(images),
                }
            )
        except Exception as e:
            GlobalLogger.error(
                f"Failed to send {'MMS' if images else 'SMS'} to LiveKit room: {e}",
                extra={
                    "room": active_call.get("room"),
                    "error": str(e),
                }
            )
            # Continue anyway - don't fail the webhook
            # The message was received, just couldn't deliver to agent
        finally:
            # Close LiveKit client to avoid unclosed aiohttp sessions
            if livekit_client is not None:
                try:
                    await livekit_client.aclose()
                except Exception as e:
                    GlobalLogger.warning(
                        f"Failed to close LiveKitAPI client: {e}",
                        extra={"error": str(e)}
                    )

        return Response(status_code=200)

    # Branch 2: No active call - run existing DWR path
    GlobalLogger.info(
        f"No active call found for SMS from {from_number} - running DWR path",
        extra={
            "org_id": org_id,
            "from_number": from_number,
            "to_number": to_number,
        }
    )

    index = _get_org_index(org_id)

    es = ElasticClient(metrics_type=MetricsType.CALL)

    try:
        call_doc = await _find_eligible_call(es, index, to_number, from_number)
        if not call_doc:
            GlobalLogger.info(
                f"No eligible call found for inbound SMS From={from_number} To={to_number}"
            )
            return Response(status_code=200)

        call_id = call_doc.get("call_id")
        external_conversation_id = call_doc.get("external_conversation_id")
        language = call_doc.get("language")
        sent_at = call_doc.get("dwr", {}).get("sms", {}).get("sent_at")

        result, feedback, ack_message = await classify_dwr_reply(body, language, org_id=org_id)

        # Build partial update while preserving sent_* fields
        update_doc = {
            "dwr": {
                "result": result,
                "feedback": feedback,
                "capture_method": "sms",
                "verbatim_response": body,
                "sms": {
                    "received_at": received_at_ms,
                    "received_sid": message_sid,
                },
            }
        }

        await es.update_doc_optimized(alias=index, id=call_id, doc=update_doc)
        GlobalLogger.info(
            f"Updated DWR via inbound SMS for call_id={call_id} result={result}"
        )

        # Fetch webhook config and send DWR response if configured
        webhook_config = None
        if org_id:
            try:
                webhook_config_dict = await GigaSupportClient.get_webhook_config(org_id=org_id)
                webhook_config = WebhookConfig(**webhook_config_dict)
            except Exception as e:
                GlobalLogger.info(f"Could not fetch webhook config for org_id={org_id}: {e}")

        # Send webhook if configured - use dedicated DWR SMS webhook endpoint
        if webhook_config and webhook_config.dwr_sms:
            try:
                # Use sent_at if available, otherwise fallback to received_at_ms
                sent_timestamp_ms = sent_at if sent_at else received_at_ms
                sent_dt = datetime.fromtimestamp(sent_timestamp_ms / 1000, tz=UTC)
                survey_sent_timestamp = sent_dt.isoformat().replace("+00:00", "Z")

                received_dt = datetime.fromtimestamp(received_at_ms / 1000, tz=UTC)
                survey_received_timestamp = received_dt.isoformat().replace("+00:00", "Z")

                async with httpx.AsyncClient() as client:
                    event_data = {
                        "call_id": external_conversation_id if external_conversation_id else call_id,
                        "payload": {
                            "event": "dwr_sms_response",
                            "call_data": {
                                "survey_raw_event": {
                                    "survey_sent_timestamp": survey_sent_timestamp,
                                    "survey_received_timestamp": survey_received_timestamp,
                                    "response_id": f"{uuid.uuid3(uuid.NAMESPACE_DNS, call_id + 'response')}_gigaML",
                                    "survey_sent_id": f"{uuid.uuid3(uuid.NAMESPACE_DNS, call_id + 'survey')}_gigaML",
                                    "qa": [
                                        {
                                            "question_id": "1",
                                            "verbatim_response": body,
                                            "response": result.value
                                        }
                                    ],
                                    "capture_method": "sms"
                                }
                            }
                        }
                    }
                    url = webhook_config.dwr_sms.url.replace("{ticket_id}", call_id)
                    response = await client.post(
                        url,
                        headers=webhook_config.dwr_sms.headers,
                        json=event_data
                    )
                    response.raise_for_status()
                    GlobalLogger.info(f"DWR response sent via SMS webhook for call_id={call_id} result={result.value}")
            except Exception as e:
                GlobalLogger.warning(f"Failed to send DWR SMS webhook for call_id={call_id}: {e}")

        # Optional acknowledgement – avoid overriding STOP/HELP automated responses
        try:
            # Flipping the number to send back the acknowledgement
            # Reuse per-org creds if available; otherwise wrapper will error if not provided
            if cfg:
                account_sid = cfg.account_sid
                secret_name = cfg.auth_token_secret_name
                messaging_service_sid = cfg.messaging_service_sid
                auth_token = await get_secret_async(secret_name) if secret_name else None
            else:
                # Fallback to global creds
                account_sid = await get_secret_async("TWILIO_ACCOUNT_SID")
                auth_token = await get_secret_async("TWILIO_AUTH_TOKEN")
                messaging_service_sid = await get_secret_async("TWILIO_MESSAGING_SERVICE_SID")

            GlobalLogger.info(f"Sending acknowledgement SMS for call_id={call_id} with message: {ack_message}")
            async with TwilioClientWrapper(
                account_sid=account_sid,
                auth_token=auth_token,
                messaging_service_sid=messaging_service_sid,
                from_number=to_number,
                to_number=from_number,
            ) as twilio_client_wrapper:
                await twilio_client_wrapper.send_message(ack_message)
        except Exception as e:
            GlobalLogger.warning(f"Ack SMS failed (non-blocking): {e}")

        return Response(status_code=200)

    except Exception as e:
        GlobalLogger.error(f"Inbound SMS processing error: {e}")
        return Response(status_code=500)
