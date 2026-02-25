"""Shared Twilio webhook validation utilities."""

from dataclasses import dataclass

from fastapi import Request, Response
from shared.utils.vault import get_secret_async
from twilio.request_validator import RequestValidator

from clients.giga_support_client import GigaSupportClient
from communication_manager.types import TwilioConfig
from logger import GlobalLogger

# WhatsApp numbers are prefixed with "whatsapp:"
WHATSAPP_PREFIX = "whatsapp:"


@dataclass
class TwilioWebhookData:
    """Validated Twilio webhook data."""
    form: dict
    org_id: str
    config: TwilioConfig


async def validate_twilio_webhook(request: Request) -> tuple[TwilioWebhookData | None, Response | None]:
    """Validate Twilio webhook and return parsed data or error response.

    Returns:
        (TwilioWebhookData, None) on success
        (None, Response) on error
    """
    # 1. Get org_id and Twilio config
    form = dict((await request.form()).items())
    to_number = form.get("To")
    # Strip whatsapp: prefix for config lookup (DB stores numbers without prefix)
    lookup_number = to_number[len(WHATSAPP_PREFIX):] if to_number and to_number.startswith(WHATSAPP_PREFIX) else to_number
    try:
        cfg_raw = await GigaSupportClient.get_twilio_config(org_id=None, phone_number=lookup_number)
        cfg = TwilioConfig.model_validate(cfg_raw)
    except Exception as e:
        GlobalLogger.error(f"Failed to get Twilio config: {e}")
        return None, Response(status_code=400, content="Unable to resolve organization")

    # 2. Validate Twilio signature
    auth_token = await get_secret_async(cfg.auth_token_secret_name)
    validator = RequestValidator(auth_token)
    twilio_sig = request.headers.get("X-Twilio-Signature")
    url = str(request.url)

    if not validator.validate(url, form, twilio_sig):
        GlobalLogger.warning("Invalid Twilio signature")
        return None, Response(status_code=403)

    return TwilioWebhookData(form=form, org_id=cfg.org_id, config=cfg), None

