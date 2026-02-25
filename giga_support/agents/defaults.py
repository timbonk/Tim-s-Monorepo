from typing import Dict, List
from agents.constants import DefaultVoiceID
from constants import DEFAULT_TIMEZONE
from agents.types.base_types import VoiceProvider, VoiceSettings
from shared.constants import MIN_RECORDING_URL_EXPIRY_SECONDS
from .types import (
    WelcomeMessage, 
    AgentType, 
    HumanTransferConfig, 
    RecordingConfig,
    InactivityConfig,
    CloseTicketConfig,
    RAGConfig,
    Identity,
    IdentityConfig,
    RoutingStrategy,
    DTMFConfig,
    WarmTransferConfig,
    BackgroundSoundConfig,
    BackgroundSound,
    PolicyContradiction,
    Gender,
    RepeatSessionConfig,
    WelcomeMessageConfig,
    VoicemailConfig,
    SMSConfig,
    DWRConfig,
    SessionAnalysisConfig,
    CallDurationConfig,
    MCPConfig,
    MCPServerConfig,
    HallucinationDetectionConfig,
    DEFAULT_CLASSIFIER_PRIMARY_MODEL,
    DEFAULT_CLASSIFIER_BACKUP_MODEL,
    DEFAULT_CLASSIFIER_HEDGING_DELAY_MS,
)

from pydantic import BaseModel, Field


DEFAULT_CHAT_SCHEMA = {
    "type": "object",
    "properties": {},
    "required": []
}

DEFAULT_VOICE_SCHEMA = {
  "type": "object",
  "properties": {
    "to_number": {
      "type": "string",
      "description": "Your AI agent's phone number"
    },
    "from_number": {
      "type": "string",
      "description": "The phone number of the user the AI is speaking to"
    }
  }
}

DEFAULT_VOICE_INITIALIZATION_CODE = """
# Initialization Function for Phone Calls
# ---------------------------------------
# This function runs at the start of each conversation to set up initial variables.

# Input:
# - For phone calls: 'to_number' (agent's phone) and 'from_number' (customer's phone) are automatically provided
# - For web calls: these numbers will be None

# Output:
# - Returns a dictionary of values that will be available throughout the conversation

# Refer to 'https://docs.giga.ai/Docs/Build/advanced/initialization-code' for additional examples and details


# 1. Pull out the phone numbers (or get None on web calls)
agent_phone: str | None  = initialization_values.get("to_number")
customer_phone: str | None  = initialization_values.get("from_number")

# 2. Run your custom code here
# my_customer_preference = my_api_call(agent_phone)

# 3. Return dictionary with all information we want available in our global variables
# Values returned will be added to your global variables and can be used in API calls or interpolated into your policies
return {
    "user_id": "user_12345",
    "phone_number": customer_phone,
    "weather_forecast": "Sunny. 78°F/25°C",
  # "my_customer_preference": my_customer_preference
}
"""

DEFAULT_CHAT_INITIALIZATION_CODE = """
# Initialization Function for Chat Conversations
# ---------------------------------------------
# This function runs at the start of each conversation to set up initial variables.

# Input:
# - All values from your Input Schema are passed to this function
# - These values come from the initialization_values dictionary

# Output:
# - Returns a dictionary of values that will be available throughout the conversation

# Refer to 'https://docs.giga.ai/Docs/Build/advanced/initialization-code' for additional examples and details


# 1. Extract variables from the input schema
some_variable = initialization_values.get("your_input_schema_variable_1")
another_variable = initialization_values.get("your_input_schema_variable_2")

# 2. You can add any custom processing logic here
# For example:
# user_preference = my_api_call(some_variable)

# 3. Return dictionary with all information we want available in our global variables
# Values returned will be added to your global variables and can be used in API calls or interpolated into your policies
return {
    "some_variable": some_variable,
    "another_variable": another_variable
    # Add any additional variables you want to make available in global variables:
    # "user_preference": user_preference
}

"""

DEFAULT_POST_CONVERSATION_CODE = """
# Post Conversation Function
# ---------------------------------------------
# This function runs after the conversation ends.

# Input (Optional):
# - All values from your Global Variables Store you want passed to this function
# - These values come from the store_updates dictionary

# Refer to 'https://docs.giga.ai/Docs/Build/advanced/post-conversation-code' for additional examples and details


# 1. Extract variables from the global variables store (optional)
some_variable = store_updates.get("your_store_updates_variable_1")
another_variable = store_updates.get("your_store_updates_variable_2")

# 2. You can add any custom processing logic here
# For example:
# user_preference = my_api_call(some_variable)

# 3. End the post processing code
return "success"

"""

DEFAULT_AI_WELCOME_MESSAGE = {
    'text': 'Hi. How can I help you today?',
    'delay': 0
}

class DefaultLLMReasoningSchema(BaseModel):
    reasoning: str = Field(description="The reasoning behind the response")
    response: str = Field(description="The response to the user's query")

class DefaultOutputSchema(BaseModel):
    response: str = Field(description="The response to the user's query")

def default_welcome_message_config(agent_type: AgentType) -> Dict:
    if agent_type == AgentType.REASONING:
        return {}

    return WelcomeMessageConfig(
        welcome_messages=[
            WelcomeMessage(**DEFAULT_AI_WELCOME_MESSAGE).model_dump()
        ]
    ).model_dump()

def default_output_schema(agent_type: AgentType) -> Dict | None:
    if agent_type == AgentType.CHAT:
        return None
    if agent_type == AgentType.VOICE:
        return None
    if agent_type == AgentType.REASONING:
        return DefaultOutputSchema.model_json_schema()
    
def default_llm_reasoning_schema(agent_type: AgentType) -> Dict | None:
    if agent_type == AgentType.CHAT:
        return None
    if agent_type == AgentType.VOICE:
        return None
    if agent_type == AgentType.REASONING:
        return DefaultLLMReasoningSchema.model_json_schema()

def default_human_transfer_config() -> Dict:
    return HumanTransferConfig(
        enabled = False,
        transfer_reasons = []
).model_dump()

def default_dtmf_config() -> Dict:
    return DTMFConfig().model_dump()

def default_close_ticket_config() -> Dict:
    return CloseTicketConfig(
        enabled = True,
        close_reasons = [
            {
                "name": "Customer satisfied",
                "description": "The customer explicitly confirmed their issue is resolved said they dont need help with anything else and the conversation reached a natural conclusion"
            }
        ]
    ).model_dump()

def default_recording_config(agent_type: AgentType) -> Dict:
    if agent_type in [AgentType.VOICE, AgentType.MULTI_MODAL]:
        return RecordingConfig(
            record_audio=True,
            save_chat_history=True,
            redact_pii=False,
            recording_url_expiry_seconds=MIN_RECORDING_URL_EXPIRY_SECONDS,
        ).model_dump()

    #return false false for all other usecases
    return RecordingConfig(
        record_audio=False,
        save_chat_history=True,
        redact_pii=False,
        recording_url_expiry_seconds=MIN_RECORDING_URL_EXPIRY_SECONDS,
    ).model_dump()

def default_inactivity_config() -> Dict:
    return InactivityConfig(
        enabled=True,
        use_dynamic_timeout=True,  # Default to current AI-powered behavior
        close_at_end=True,
        min_timeout=15,
        max_timeout=120,
        steps=[
            # Include default timeout values for when fixed mode is enabled
            {"timeout": 30, "sample_messages": ["Hello, are you still there?"]},
            {"timeout": 60, "sample_messages": ["Please reach out if you need any further assistance."]},
        ],
        # Always include an initial config to avoid null cases
        initial={
            "enabled": False,
            "timeout": 10,
            "close_at_end": False,
            "steps": [
                {
                    "sample_messages": [
                        "Hey, sorry I may not be able to hear you. Are you able to speak louder or talk closer to your phone?"
                    ]
                }
            ],
        },
    ).model_dump()

def get_default_rag_config() -> Dict:
    return RAGConfig(final_doc_count=0, kb_configs=[]).model_dump()

def get_default_identity_config(agent_type: AgentType = AgentType.VOICE) -> Dict:
    """Default identity configuration for the agent"""
    if agent_type in [AgentType.VOICE, AgentType.MULTI_MODAL]:
        return IdentityConfig(
            strategy=RoutingStrategy.RANDOM,
            identities=[
                Identity(
                    agent_name="Marissa",
                    gender=Gender.FEMALE,
                    timezone=DEFAULT_TIMEZONE,
                    voice_model=None,
                    voice_settings=VoiceSettings(
                        voice_id=DefaultVoiceID.MARISSA,
                        voice_provider=VoiceProvider.ELEVENLABS,
                        voice_speed=0.8,
                    )
                )
            ],
            probabilities={0: 1.0}  # 100% probability for the single identity
        ).model_dump()

    return IdentityConfig(
        strategy=RoutingStrategy.RANDOM,
        identities=[
            Identity(
                agent_name="Marissa",
                gender=Gender.FEMALE,
                timezone=DEFAULT_TIMEZONE,
                voice_model=None,
            )
        ],
        probabilities={0: 1.0}  # 100% probability for the single identity
    ).model_dump()

def default_background_sound_config() -> Dict:
    return BackgroundSoundConfig(
        sound=BackgroundSound.NONE,
        volume=1.0
    ).model_dump()

def default_voicemail_config() -> Dict:
    """Default voicemail configuration with instructions."""
    return VoicemailConfig(enabled=False).model_dump()

def default_sms_config() -> Dict:
    """Default SMS configuration for automated SMS sending."""
    return SMSConfig(enabled=False).model_dump()

def default_dwr_config() -> Dict:
    """Default DWR configuration (voice + SMS)."""
    return DWRConfig(enabled=False).model_dump(mode="json")

def default_call_duration_config() -> Dict:
    return CallDurationConfig(
        enabled=False, 
        max_duration_minutes=60,
        transfer_on_max_duration=False,
        transfer_phone_number=""
    ).model_dump()

def default_translation_config() -> Dict:
    """Deprecated translation config default kept for historical migration imports."""
    return {
        "enabled": False,
        "switch_margin": 0.1,
    }

def default_hallucination_detection_config() -> Dict:
    """Default hallucination detection config: disabled."""
    return HallucinationDetectionConfig(enabled=False).model_dump(mode="json")

def get_default_schema(agent_type: AgentType = AgentType.VOICE) -> Dict:
    """
    Get the default schema used for both chat and voice agents
    """
    if agent_type in [AgentType.CHAT, AgentType.REASONING]:
        return DEFAULT_CHAT_SCHEMA
    elif agent_type in [AgentType.VOICE, AgentType.MULTI_MODAL]:
        return DEFAULT_VOICE_SCHEMA
    else:
        raise ValueError(f"Invalid agent type: {agent_type}")

def default_initialization_code(agent_type: AgentType = AgentType.VOICE) -> str:
    if agent_type == AgentType.CHAT:
        return DEFAULT_CHAT_INITIALIZATION_CODE
    elif agent_type in [AgentType.VOICE, AgentType.MULTI_MODAL]:
        return DEFAULT_VOICE_INITIALIZATION_CODE
    elif agent_type == AgentType.REASONING:
        return ""
    else:
        raise ValueError(f"Invalid agent type: {agent_type}")
    
def default_post_conversation_code() -> str:
    return DEFAULT_POST_CONVERSATION_CODE

def default_warm_transfer_config() -> Dict:
    return WarmTransferConfig(
        enabled = False,
        instructions = "",
        default_outbound_trunk_sid = ""
    ).model_dump()

def get_default_contradictions() -> Dict:
    return PolicyContradiction(
        contradictions=[],
        confusion_rating=0,
        notes=""
    ).model_dump(mode = "json")

def get_default_system_prompt_config() -> Dict:
    # Sectional prompt config default – full shape to satisfy validators everywhere
    return {
        "enabled": True,
        "base_prompt": "",
        "always_on_tools": [],
        "scenarios": [],
        "classifier_primary_model": DEFAULT_CLASSIFIER_PRIMARY_MODEL,
        "classifier_backup_model": DEFAULT_CLASSIFIER_BACKUP_MODEL,
        "enable_classifier_hedging": True,
        "classifier_hedging_delay_ms": DEFAULT_CLASSIFIER_HEDGING_DELAY_MS,
    }

def get_default_repeat_session_config() -> Dict:
    return RepeatSessionConfig(
        enabled = False,
        lookback_minutes = 30,
        fields_to_match = ["from_number"]
    ).model_dump(mode = "json")

def get_default_session_analysis_config() -> Dict:
    """Default session analysis configuration with sentiment categories and resolution statuses"""
    return SessionAnalysisConfig(
        sentiment_categories={
            "very_happy": "User expresses satisfaction, gratitude, or positive sentiment. Shows any clear signs of happiness or appreciation for the service or interaction. Most needs appear to have been addressed, though perfection is not required.",
            "happy": "User is satisfied with the resolution and service. Their needs were met adequately. Even if they are transferred, the conversation was successful.",
            "neutral": "User neither expresses strong satisfaction nor dissatisfaction directed at the agent. This includes successful transfers, unresolved issues without agent-directed frustration, or mild expressions of dissatisfaction not aimed at the agent.",
            "unhappy": "User expresses significant frustration or anger specifically directed towards the AI agent or the interaction itself. This indicates a strong negative reaction to the service provided by the agent."
        },
        resolution_statuses={
            "resolved": "Clear, unambiguous evidence shows the user's issue was satisfactorily addressed.",
            "abandoned": "The user's issue was not resolved and the conversation ended without a transfer.",
            "not_applicable": "The conversation did not involve an issue needing resolution (e.g., casual chat, no clear request)."
        }
    ).model_dump()

def get_default_mcp_config() -> Dict:
    return MCPConfig(
        enabled = False,
        servers = []
    ).model_dump(mode = "json")

def get_default_max_tool_calls(agent_type: AgentType) -> int:
    """
    Get default max tool calls per turn based on agent type.
    
    Args:
        agent_type: The type of agent (CHAT, VOICE, MULTI_MODAL, REASONING)
    
    Returns:
        int: Default max tool calls for the given agent type
    """
    from agents.constants import DEFAULT_MAX_TOOL_CALLS_CHAT, DEFAULT_MAX_TOOL_CALLS_VOICE
    
    if agent_type == AgentType.CHAT or agent_type == AgentType.REASONING:
        return DEFAULT_MAX_TOOL_CALLS_CHAT
    elif agent_type == AgentType.VOICE or agent_type == AgentType.MULTI_MODAL:
        return DEFAULT_MAX_TOOL_CALLS_VOICE
    else:
        # Fallback to chat default
        return DEFAULT_MAX_TOOL_CALLS_CHAT


def get_default_llm_model() -> Dict:
    """Return default LLM model configuration.
    
    Returns a fresh dict each time to avoid mutable default issues.
    Used by both the Agent model and migrations.
    """
    from shared.enums import Models, ReasoningEffort
    return {
        "model": Models.GPT_5_2.value,
        "reasoning_effort": ReasoningEffort.NONE.value,
        "verbosity": None
    }
