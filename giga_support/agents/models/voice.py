from django.db import models

from agents.types import Language, PhoneNumberProvider
from agents.utils import enum_to_choices
from agents.defaults import (
    default_dtmf_config,
    default_background_sound_config,
    default_warm_transfer_config,
    default_voicemail_config,
    default_sms_config,
    default_dwr_config,
    default_call_duration_config,
)
from .helpers import (
    get_default_mobile_number_id,
    get_utc_now,
    default_transcription_config,
)


class MobileNumbers(models.Model):
    PROVIDER_CHOICES = [
        (PhoneNumberProvider.TWILIO, PhoneNumberProvider.TWILIO),
        (PhoneNumberProvider.TELNYX, PhoneNumberProvider.TELNYX),
    ]
    id = models.CharField(
        max_length=100, primary_key=True, default=get_default_mobile_number_id, editable=False
    )
    number = models.CharField(max_length=100, default='')
    agent_id = models.CharField(max_length=100, default='', null=True, blank=True)
    agent_template_id = models.CharField(max_length=100, default='')
    agent_name = models.CharField(max_length=100, default='')  # Storing for easy retrieval
    active = models.BooleanField(default=True)  # Check if the number is active or not
    org_id = models.CharField(max_length=100, default='')
    inbound_trunk_sid = models.CharField(max_length=100, default='')
    outbound_trunk_sid = models.CharField(
        max_length=100, null=True, blank=True
    )  # New field for outbound trunk
    provider = models.CharField(
        max_length=50, choices=PROVIDER_CHOICES, default=PhoneNumberProvider.TWILIO
    )

    # Fields used for round-robin assignment of numbers
    last_assigned_at = models.DateTimeField(
        null=True, blank=True, db_index=True, default=get_utc_now
    )
    assignment_counter = models.BigIntegerField(default=0, db_index=True)

    # Default initialization values used when attaching number to an agent
    default_initialization_values = models.JSONField(default=dict)

    # Description for the mobile number
    description = models.CharField(max_length=500, default='', blank=True)

    # WhatsApp sender SID from Twilio Senders API (if set, WhatsApp is enabled)
    whatsapp_sender_sid = models.CharField(max_length=100, default='', blank=True)
    # WhatsApp sender status (CREATING, ONLINE, OFFLINE, etc.)
    whatsapp_sender_status = models.CharField(max_length=50, default='', blank=True)

    # Can assign mobile number to an experiment
    experiment = models.OneToOneField(
        'Experiment',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='mobile_number',
    )

    # Track whether this number has been migrated to org's Twilio subaccount
    migrated_to_subaccount = models.BooleanField(default=False)


class VoiceConfig(models.Model):
    agent = models.OneToOneField(
        'Agent', on_delete=models.CASCADE, related_name='voice_settings'
    )

    language = models.CharField(
        max_length=255, choices=enum_to_choices(Language), default=Language.EN_US
    )

    # vad config
    min_silence_duration = models.FloatField(default=0.4)
    min_speech_duration_seconds = models.FloatField(
        default=0.2
    )  # 50ms of speech is too less for VAD
    sensitivity_threshold = models.FloatField(default=0.7)

    # configs required to transfer the call to some other agent
    should_transfer_using_sip_refer = models.BooleanField(default=False)
    warm_transfer_config = models.JSONField(default=default_warm_transfer_config)

    # extra field for special system actions
    allow_keypad_input_tool = models.BooleanField(default=False)
    allow_send_sms_tool = models.BooleanField(default=False)
    dtmf_config = models.JSONField(default=default_dtmf_config)

    # Background sounds
    background_sound_config = models.JSONField(default=default_background_sound_config)

    # transcription options
    transcription_config = models.JSONField(default=default_transcription_config)

    # eou config - boolean for now
    smart_eou = models.BooleanField(
        default=False
    )  # default false for new customers because its expensive

    # dynamic speed
    dynamic_speed = models.BooleanField(
        default=False
    )  # dynamically change speed of the voice depending on what user says

    # requests hedging - VERY VERY EXPENSIVE. ENABLE ONLY FOR DEMOS IF NEEDED
    enable_hedged_llm_requests = models.BooleanField(default=False)

    # dynamic language - since multilingual doesnt work that well
    dynamic_language = models.BooleanField(default=False)

    # voicemail configuration
    voicemail_config = models.JSONField(default=default_voicemail_config)

    # SMS configuration
    sms_config = models.JSONField(default=default_sms_config)

    # DWR configuration
    dwr_config = models.JSONField(default=default_dwr_config)

    # Max call duration configuration
    call_duration_config = models.JSONField(default=default_call_duration_config)
