import pytest

from clients.giga_support_client import GigaSupportClient
from communication_manager.types import TwilioConfig
from voice.pipeline.tools.send_sms.send_sms import SendSMSManager


class _FakeConfig:
    def __init__(self, org_id: str):
        self.org_id = org_id


ORG_ID = "879dd605-437a-4fa6-ad08-f3e0a5c552b3"
FROM_NUMBER = "+14722138277"
TO_NUMBER = "+16266186969"
MESSAGE = "[E2E] Hello from Twilio E2E test"


@pytest.mark.e2e
@pytest.mark.network
@pytest.mark.asyncio
async def test_get_twilio_config_and_send_sms_e2e():
    """E2E test that hits real services: fetches Twilio config and sends an SMS.

    - ORG_ID: org id to test
    - FROM_NUMBER: E.164 org phone number (owned by this org)
    - TO_NUMBER: E.164 recipient number (your test handset)
    - MESSAGE: message body to send
    """

    # Fetch config from policy backend
    cfg_raw = await GigaSupportClient.get_twilio_config(ORG_ID)
    cfg = TwilioConfig.model_validate(cfg_raw)
    assert cfg.account_sid
    assert cfg.auth_token_secret_name
    assert cfg.messaging_service_sid

    # Send an SMS using the agents pipeline helper
    mgr = SendSMSManager(
        config=_FakeConfig(ORG_ID),
        store={},
        twilio_number=FROM_NUMBER,
        customer_number=TO_NUMBER,
    )
    result = await mgr.send_sms(MESSAGE)
    assert result.startswith("Successfully")
