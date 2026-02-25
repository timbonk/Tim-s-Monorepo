from pydantic import BaseModel
from typing import Literal


class SMSConfig(BaseModel):
    """SMS configuration for automated SMS sending during voice calls.

    Attributes:
        enabled (bool): Whether SMS functionality is enabled.
        send_on_call_start (bool): Send SMS when call starts (outbound notification).
        call_start_sms_instructions (str): Instructions for call start SMS.
        send_if_unanswered (bool): Send SMS when call is missed/unanswered.
        unanswered_sms_instructions (str): Instructions for missed call SMS.
        send_if_answered (bool): Send SMS when call was answered.
        answered_sms_instructions (str): Instructions for answered call SMS.
    """

    enabled: bool = False
    send_on_call_start: bool = False
    call_start_sms_instructions: str = (
        "Send this message to the user: Hello, this is {agent_name} from {org_name}. "
        "I'm calling to assist you—when you have a moment, please answer the call. Thank you!"
    )
    send_if_unanswered: bool = False
    unanswered_sms_instructions: str = (
        "Send this message to the user: Hi there! Sorry I missed you. "
        "This is your AI assistant - I'll follow up soon."
    )
    send_if_answered: bool = False
    answered_sms_instructions: str = (
        "Send this message to the user: Thank you for speaking with me today. "
        "Let me know if there's anything else I can help with."
    )


class VoicemailConfig(BaseModel):
    """Voicemail behaviour configuration.

    Attributes:
        enabled (bool): Whether voicemail handling is turned on.
        instructions (str): Default voicemail text to send/play.
    """

    enabled: bool = False
    instructions: str = (
        "Send this message to the user: Hi there! Sorry I missed you. "
        "This is your AI assistant - I'll follow up soon."
    )
