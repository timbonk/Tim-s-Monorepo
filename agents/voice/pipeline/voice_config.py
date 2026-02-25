from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ValidationError, model_validator

# Re-export from shared for backward compatibility
from shared.enums import Language, TranscriptionService, VoiceProvider

from agents.base.base_config import BaseAgentConfig
from agents.base.types import (
    AgentType,
    BackgroundSoundConfig,
    CallDurationConfig,
    CloseConfig,
    DTMFConfig,
    DWRConfig,
    HumanTransferConfig,
    InactivityConfig,
    RAGConfig,
    SMSConfig,
    VoicemailConfig,
)
from logger import GlobalLogger


class ConversationStartMode(Enum):
    USER_FIRST = "HUMAN_FIRST"
    AI_FIRST = "AI_FIRST"
    STATIC = "STATIC"


class AgentTransferableToRelationship(BaseModel):
    id: str
    from_agent: str
    to_agent: str
    transfer_instructions: str

class TranscriptionConfig(BaseModel):
    service: TranscriptionService
    prompt: str | None = None
    smart_format: bool = True
    zero_data_retention: bool = False


    @model_validator(mode='after')
    def validate_prompt(self):
        # Ensure prompt is None for non-GPT-4O transcription services
        if self.service not in [TranscriptionService.GPT_4O_TRANSCRIBER, TranscriptionService.GPT_4O_MINI_TRANSCRIBER]:
            self.prompt = None
        return self

#warm transfer config
class WarmTransferConfig(BaseModel):
    """Configuration for handling warm transfers. What to say to the agent before handing off the call"""
    enabled: bool = False
    instructions: str = ""
    default_outbound_trunk_sid: str = ""  # Default trunk SID to use for web calls (when outbound_trunk_sid is empty)

class VoiceAgentConfig(BaseAgentConfig):
    """Everything you need to run a single voice agent's pipeline. Should be provided from the backend"""

    agent_type: Literal[AgentType.VOICE] = AgentType.VOICE

    #for VAD
    min_silence_duration: float = 0.4
    min_speech_duration_seconds: float = 0.3
    sensitivity_threshold: float = 0.8

    #for TTS
    voice_id: str = "xlZUmEAVvodwMwBwnSV6"
    initial_speaker: ConversationStartMode = ConversationStartMode.AI_FIRST
    starting_static_message: str | None = None
    voice_provider: VoiceProvider = VoiceProvider.ELEVENLABS

    # voice_speed is now in identity_config.voice_settings.voice_speed

    #transfer config
    human_transfer_config: HumanTransferConfig
    should_transfer_using_sip_refer: bool = False
    warm_transfer_config: WarmTransferConfig = WarmTransferConfig()

    # End conversation config
    close_ticket_config: CloseConfig

    #system tool calls
    allow_keypad_input_tool: bool = False
    allow_send_sms_tool: bool = False

    # dtmf config
    dtmf_config: DTMFConfig

    #background sound config
    background_sound_config: BackgroundSoundConfig

    #Inactivity config
    inactivity_config: InactivityConfig
    # Max call duration config
    call_duration_config: CallDurationConfig = CallDurationConfig()

    #language
    language: Language = Language.EN_US

    #rag config for voice
    rag_config: RAGConfig | None = None

    #sip information
    outbound_trunk_sid: str = "" #empty for web calls

    transferable_to_agents: list[AgentTransferableToRelationship] = []
    all_possible_transferable_agents: list['VoiceAgentConfig'] = []

    # Words that we want to boost in transcription
    boosted_words: list[str] = []

    #transcription config
    transcription_config: TranscriptionConfig

    #eou config - gemini eou or not
    smart_eou: bool = False

    # dynamic speech speed config
    dynamic_speed: bool = False

    # dynamic language config
    dynamic_language: bool = False

    enable_hedged_llm_requests: bool = False

    # Voicemail configuration
    voicemail_config: VoicemailConfig = VoicemailConfig()

    # SMS configuration
    sms_config: SMSConfig = SMSConfig()

    # DWR configuration (voice + SMS follow-up)
    dwr_config: DWRConfig = DWRConfig()

def create_voice_agent_config(
    agent_details: dict[str, Any],
) -> VoiceAgentConfig:
    """Build VoiceAgentConfig from server payload.

    Note: team_id is provided at top level by the backend (giga_support).
    """
    if 'all_possible_transferable_agents' in agent_details:
        all_possible_transferable_agents = agent_details['all_possible_transferable_agents']
        del agent_details['all_possible_transferable_agents']
    else:
        all_possible_transferable_agents = []

    del agent_details['voice_config']['id']

    # Extract agent_template_id before popping agent_template
    agent_template = agent_details.get('agent_template', {})
    agent_template_id = agent_template.get('id') if isinstance(agent_template, dict) else None

    # pop from agent details to avoid validation error
    _ = agent_details.pop('agent_template', None)

    try:
        config = VoiceAgentConfig(**agent_details, **agent_details['voice_config'], agent_template_id=agent_template_id)
    except ValidationError as e:
        GlobalLogger.error(f"Error creating voice agent config: {e.errors()}")
        raise e

    if all_possible_transferable_agents and len(all_possible_transferable_agents) > 0:
        config.all_possible_transferable_agents = [
            create_voice_agent_config(agent) for agent in all_possible_transferable_agents
        ]
    return config
