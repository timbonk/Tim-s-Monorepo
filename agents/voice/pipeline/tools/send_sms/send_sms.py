from typing import Any

from shared.utils.vault import get_secret

from clients.giga_support_client import GigaSupportClient
from communication_manager.types import TwilioConfig
from logger import GlobalLogger
from voice.pipeline.tools.send_sms.twilio_client import TwilioClientWrapper
from voice.pipeline.voice_config import VoiceAgentConfig


class SendSMSManager:
    def __init__(
        self,
        config: VoiceAgentConfig,
        store: Any,
        twilio_number: str | None = None,
        customer_number: str | None = None,
    ):
        self.store = store
        self.config = config
        self.from_number = twilio_number
        self.to_number = customer_number
        self.twilio_client: TwilioClientWrapper | None = None

    async def _init_client(self) -> None:
        org_id = self.config.org_id
        try:
            cfg_raw = await GigaSupportClient.get_twilio_config(org_id)
            cfg = TwilioConfig.model_validate(cfg_raw)
            account_sid = cfg.account_sid
            secret_name = cfg.auth_token_secret_name
            messaging_service_sid = cfg.messaging_service_sid

            if not (account_sid and secret_name and messaging_service_sid):
                raise ValueError("Missing required Twilio config fields for org")

            auth_token = get_secret(secret_name)
            if not auth_token:
                raise ValueError("Auth token secret returned empty")

            self.twilio_client = TwilioClientWrapper(
                account_sid=account_sid,
                auth_token=auth_token,
                messaging_service_sid=messaging_service_sid,
                from_number=self.from_number,
                to_number=self.to_number,
            )
        except Exception as e:
            GlobalLogger.error(f"Twilio init failed: {e}")

    async def send_sms(self, message: str) -> str:
        """Tool interface for sending SMS"""
        GlobalLogger.info("Inside send sms method")
        try:
            if self.twilio_client is None:
                await self._init_client()
            if self.twilio_client is None:
                return "Failed to send SMS: could not initialize Twilio client"

            success = await self.twilio_client.send_message(message)
            GlobalLogger.info(f"Twilio send response: {success}")
            return "Successfully sent SMS" if success else "Failed to send SMS"
        except Exception as e:
            GlobalLogger.error(f"Failed to send SMS: {e!s}")
            return f"Failed to send SMS: {e!s}"
