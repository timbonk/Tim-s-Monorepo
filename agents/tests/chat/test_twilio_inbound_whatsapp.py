from unittest.mock import AsyncMock, MagicMock, patch

import api.external.twilio_inbound_whatsapp as inbound_module
import chat_pump.spawn_service as spawn_module
from api.external.twilio_validation import TwilioConfig, TwilioWebhookData
from chat_pump.spawn_service import HandleResult

VALID_TWILIO_FORM = {
    "From": "+15551234567",
    "To": "+17178852778",
    "Body": "Hello, world!",
    "MessageSid": "SM_test_1214_to+17178852778_hey",
}

TEST_TWILIO_CONFIG = TwilioConfig(
    account_sid="AC_TEST",
    auth_token_secret_name="twilio-auth-token",
    messaging_service_sid="MG_TEST",
    org_id="org1",
)


async def _fake_validate(*args, **kwargs):
    return TwilioWebhookData(form=VALID_TWILIO_FORM, org_id="org1", config=TEST_TWILIO_CONFIG), None


def test_duplicate_message_returns_200_immediately(test_client, monkeypatch):
    """Duplicate MessageSid is idempotent - returns 200, no enqueue."""
    # Mock handle_message to return DUPLICATE
    handle_mock = AsyncMock(return_value=HandleResult.DUPLICATE)
    monkeypatch.setattr(inbound_module, "handle_message", handle_mock)
    monkeypatch.setattr(inbound_module, "validate_twilio_webhook", _fake_validate)

    response = test_client.post("/v1/external/twilio/inbound", data=VALID_TWILIO_FORM)

    assert response.status_code == 200
    handle_mock.assert_called_once()


def test_valid_message_enqueues_and_spawns_pump(test_client, monkeypatch):
    """Valid message enqueues to Redis and spawns pump."""
    # Mock handle_message to return SUCCESS
    handle_mock = AsyncMock(return_value=HandleResult.SUCCESS)
    monkeypatch.setattr(inbound_module, "handle_message", handle_mock)
    monkeypatch.setattr(inbound_module, "validate_twilio_webhook", _fake_validate)

    response = test_client.post("/v1/external/twilio/inbound", data=VALID_TWILIO_FORM)

    assert response.status_code == 200
    handle_mock.assert_called_once_with(
        org_id="org1",
        msg_id="SM_test_1214_to+17178852778_hey",
        channel="sms",
        from_number="+15551234567",
        to_number="+17178852778",
        body="Hello, world!",
        twilio_config=TEST_TWILIO_CONFIG,
    )


def test_enqueue_failure_returns_500(test_client, monkeypatch):
    """If enqueue fails, return 500."""
    handle_mock = AsyncMock(return_value=HandleResult.ENQUEUE_FAILED)
    monkeypatch.setattr(inbound_module, "handle_message", handle_mock)
    monkeypatch.setattr(inbound_module, "validate_twilio_webhook", _fake_validate)

    response = test_client.post("/v1/external/twilio/inbound", data=VALID_TWILIO_FORM)

    assert response.status_code == 500


def test_modal_spawn_retries_on_failure(monkeypatch):
    """If the first pump spawn fails via Modal, the spawn_service retries once."""
    modal_function = MagicMock()
    # First call raises, second call succeeds.
    modal_function.spawn = MagicMock(side_effect=[Exception("boom"), None])

    # Ensure not local mode in spawn_service so Modal path is taken
    monkeypatch.setattr(spawn_module, "IS_LOCAL", False)

    # Patch modal.Function.from_name inside spawn_service
    with patch("modal.Function") as mock_modal_function:
        mock_modal_function.from_name.return_value = modal_function

        spawn_module.spawn_pump_for_org("org1")

    assert modal_function.spawn.call_count == 2
