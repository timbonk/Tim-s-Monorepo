# Dashboard View Names
INTENTS_DRILLDOWN_VIEW_NAME = "Intents Drill Down"
GIGAML_ORG_IDS = [
    "f9c3404e-c56f-4f11-a273-9b146a0afa7c",
    "1c996ee8-581c-4b20-acf7-d4204dffa2f0",
    "da0364c3-44e9-4421-947f-e314f5246e12"
]

SENSITIVE_AGENT_CONFIG_KEYS = [
    "background_sound_config",
    "dynamic_speed",
    "dynamic_language",
    "identity_config.identities.voice_settings",
    "identity_config.probabilities",
    "identity_config.strategy",
    "llm_model",
    "min_silence_duration",
    "min_speech_duration_seconds",
    "org_id",
    "postprocessing_code",
    "preprocessing_code",
    "rag_config",
    "recording_config",
    "sensitivity_threshold",
    "smart_eou",
    "system_prompt",
    "transcription_config",
    "user_id",
    "voice_id",
    "voice_model",
    "voice_provider"
]

# Tickets Table
DEFAULT_VOICE_TICKET_TABLE_VIEW_COLUMNS = [
    "created_at",
    "session_analysis.sentiment",
    "agent_name",
    "from_number",
    "session_analysis.resolution_status",
    "duration_seconds",
]

DEFAULT_EMAIL_TICKET_TABLE_VIEW_COLUMNS = [
    "created_at",
    "conversation_id",
    "subject",
    "group",
    "ticket_type",
    "status",
    "duration_seconds",
]

DEFAULT_CHAT_TICKET_TABLE_VIEW_COLUMNS = [
    "created_at",
    "session_analysis.sentiment",
    "agent_name",
    "status",
    "duration_seconds",
]

# Charts
# Fields that should use percentage as y-axis
BAR_CHART_Y_AXIS_FIELDS = {
    "repeat_session": "percentage"
}

# Fields that should use specific y-axis types for line charts
LINE_CHART_Y_AXIS_FIELDS = {
    "api_metrics.status": "percentage_decimal",
    "api_metrics.duration_ms": "duration_ms", 
    "api_metrics.name": "count",
    "duration_seconds": "duration"
}
