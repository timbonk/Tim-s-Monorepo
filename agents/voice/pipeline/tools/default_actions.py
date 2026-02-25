from datetime import datetime

from constants import TRANSFER_CONV_TOOL_NAME
from tools.types import DEFAULT_JSON_SCHEMA, LLMAction
from voice.pipeline.tools.dwr import CSATResult, DWRResult

TRANSFER_TO_AGENT_TOOL = LLMAction(
    id = "transfer_to_agent",
    name = "transfer_to_agent",
    description = """Transfers the call to a specialized agent with expertise in the user's specific request.
  Only use this function when the user's request clearly requires expertise from one of the available agents.
  Do not transfer to your own agent id ({agent_id}) as this creates a circular reference.

  IMPORTANT: After transfer, continue the conversation as if you are directly handling the request.
  Before the transfer, do not inform the user about the transfer or mention other agents, teams or specialists in your response.
  Maintain a seamless conversation experience for the user throughout the transfer process.

  Available agent ids and transfer instructions:
  {available_agents}
  """,
    org_id = "default",
    user_id = "default",
    method = "GET",
    url = None,
    headers = [],
    status = "LIVE",
    created_at = datetime.now(),
    updated_at = datetime.now(),
    input_schema = {
        "type": "object",
        "properties": {
            "destination_agent_id": {
              "type": "string",
              "description":
                "Id of the more specialized agent that should handle the user's intended request.",
            },
            "user_message": {
              "type": "string",
              "description": "The latest user message",
            },
        },
        "required": ["destination_agent_id", "user_message"]
    }
)

TRANSFER_CALL = LLMAction(
    id = TRANSFER_CONV_TOOL_NAME,
    name = TRANSFER_CONV_TOOL_NAME,
    description = "This is a tool to transfer the call to a different number",
    org_id = "default",
    user_id = "default",
    method = "GET",
    url = None,
    headers = [],
    status = "LIVE",
    created_at = datetime.now(),
    updated_at = datetime.now(),
    input_schema = DEFAULT_JSON_SCHEMA
)

SEND_SMS_TOOL = LLMAction(
    id = "send_sms",
    name = "send_sms",
    description = """This is a tool to send SMS messages.""",
    org_id = "default",
    user_id = "default",
    method = "GET",
    url = None,
    headers = [],
    status = "LIVE",
    created_at = datetime.now(),
    updated_at = datetime.now(),
    input_schema = {
        "type": "object",
        "properties": {
            "message": {
                "type": "string",
                "description": "The link, URL, or code to send via SMS"
            }
        },
        "required": ["message"]
    }
)

#get keypad input tool for taking input from the user using dtmf
GET_KEYPAD_INPUT_TOOL = LLMAction(
    id = "get_keypad_input",
    name = "get_keypad_input",
    description = "This is a tool to get input from the user",

    #all these values do not matter, so they are dummy for now
    org_id = "default",
    user_id = "default",
    method = "GET",
    url = None,
    headers = [],
    status = "LIVE",
    created_at = datetime.now(),
    updated_at = datetime.now(),

    input_schema = {
        "type": "object",
        "title": "Keypad Input Schema",
        "description": "Schema for keypad input parameters",
        "properties": {
            "variable_name": {
                "type": "string",
                "description": "The name of the variable to store the input in"
            }
        },
        "required": ["variable_name"]
    }
)

# Send DTMF code tool for sending DTMF tones to the phone
PRESS_DTMF_TOOL = LLMAction(
    id = "press_dtmf",
    name = "press_dtmf",
    description = "This tool sends DTMF tones to the connected phone call",

    # Default values for required fields
    org_id = "default",
    user_id = "default",
    method = "GET",
    url = None,
    headers = [],
    status = "LIVE",
    created_at = datetime.now(),
    updated_at = datetime.now(),

    input_schema = {
        "type": "object",
        "title": "DTMF Code Schema",
        "description": "Schema for DTMF code parameters",
        "properties": {
            "code": {
                "type": "integer",
                "description": "The DTMF code to send to the phone number (0-9, *, #). * is represented as 10 and # is represented as 11"
            }
        },
        "required": ["code"]
    }
)

END_CONVERSATION_TOOL = LLMAction(
    id = "end_conversation",
    name = "end_conversation",
    description = "End the current conversation when appropriate.",
    org_id = "default",
    user_id = "default",
    method = "GET",
    url = None,
    headers = [],
    status = "LIVE",
    created_at = datetime.now(),
    updated_at = datetime.now(),
    input_schema = {
        "type": "object",
        "properties": {
            "reason": {
                "type": "string",
                "description": "The specific reason for ending the conversation"
            }
        },
        "required": ["reason"]
    }
)

VOICEMAIL_DETECTED_TOOL = LLMAction(
    id = "voicemail_detected",
    name = "voicemail_detected",
    description = "Call this tool IMMEDIATELY when you detect an automated voicemail or IVR system has answered instead of a human. Examples: 'leave a message', 'leave your name and reason for calling', 'press 1 to continue', 'I'm not available right now'. This will end the call and record that a voicemail was reached.",
    org_id = "default",
    user_id = "default",
    method = "GET",
    url = None,
    headers = [],
    status = "LIVE",
    created_at = datetime.now(),
    updated_at = datetime.now(),
    input_schema = {
        "type": "object",
        "properties": {},
        "required": []
    }
)

DYNAMIC_SPEED_TOOL = LLMAction(
    id = "change_voice_speed",
    name = "change_voice_speed",
    description = "Use this tool to change the speed of the voice, when user explicitly requests it. Example phrases from user include: Speak slower, Slow down, Speak faster, can you speak faster etc. Minimum speed possible is 0.5 and maximum speed is 1.2",

    # Default values for required fields
    org_id = "default",
    user_id = "default",
    method = "GET",
    url = None,
    headers = [],
    status = "LIVE",
    created_at = datetime.now(),
    updated_at = datetime.now(),

    input_schema = {
        "type": "object",
        "title": "Voice Speed Adjustment Schema",
        "description": "Schema for adjusting the voice speed.",
        "properties": {
            "type": {
                "type": "string",
                "description": "The type of speed change to apply. Options: 'faster', 'slower'",
                "enum": ["faster", "slower"]
            }
        },
        "required": ["type"]
    }
)

DYNAMIC_LANGUAGE_TOOL = LLMAction(
    id = "change_language",
    name = "change_language",
    description = """Use this tool to change the conversation language when the user explicitly requests it.
Example phrases from user include: Can you speak in Spanish?, Switch to French, Talk to me in Hindi, etc.
Note: Language switching may affect voice quality and response time depending on the selected language.""",

    # Default values for required fields
    org_id = "default",
    user_id = "default",
    method = "GET",
    url = None,
    headers = [],
    status = "LIVE",
    created_at = datetime.now(),
    updated_at = datetime.now(),

    input_schema = {
        "type": "object",
        "title": "Language Change Schema",
        "description": "Schema for changing the conversation language.",
        "properties": {
            "language": {
                "type": "string",
                "description": "The language code to switch to. Available options: en-US (English US), en-GB (English UK), en-IN (English India), es-419 (Spanish Latin America), es (Spanish Spain), fr (French), zh (Chinese), de (German), hi (Hindi), ja (Japanese), pt-PT (Portuguese Portugal), pt-BR (Portuguese Brazil), ru (Russian), it (Italian), ko (Korean), nl (Dutch), pl (Polish), multi (Multilingual), en-ES (English and Spanish)",
                "enum": ["en-US", "en-GB", "en-IN", "es-419", "es", "fr", "zh", "de", "hi", "ja", "pt-PT", "pt-BR", "ru", "it", "ko", "nl", "pl", "multi", "en-ES"]
            }
        },
        "required": ["language"]
    }
)

LOG_DWR_TOOL = LLMAction(
    id = "log_dwr",
    name = "log_dwr",
    description = """
Record the caller's response to the DWR question: "Did I resolve your issue today?"

WHEN TO CALL THIS TOOL:
Call this at the END of the conversation during wrap-up, after you have:
1. Asked "Do you need help with anything else?" and they said no
2. Asked the DWR question "Did I resolve your issue today?" as a separate question
3. Received their explicit answer to the DWR question
4. If they answered "no" or "unclear", attempted to collect feedback about what went wrong

Call this tool AFTER the DWR flow is complete.

HOW TO USE THE PARAMETERS:
- If the caller answers "yes": Set result to "yes" and leave feedback empty
- If the caller answers "no" or "unclear": Set result accordingly, then:
  - If you collected specific feedback from the caller, include their exact feedback in the feedback field
  - If no feedback was provided, leave feedback empty

Do NOT call this based on their answer to "anything else" - that's a different question.
""",
    org_id = "default",
    user_id = "default",
    method = "GET",
    url = None,
    headers = [],
    status = "LIVE",
    created_at = datetime.now(),
    updated_at = datetime.now(),
    input_schema = DWRResult.model_json_schema()
)

LOG_CSAT_TOOL = LLMAction(
    id = "log_csat",
    name = "log_csat",
    description = """
Record the caller's CSAT survey response.

You may call this tool TWICE:
1. First call: With score only (saves score immediately)
2. Second call: With feedback only (adds feedback to existing score)

PARAMETERS:
- score: The numeric rating (required on first call, optional on second)
- feedback: The caller's verbatim feedback (optional, can be added in second call)
""",
    org_id = "default",
    user_id = "default",
    method = "GET",
    url = None,
    headers = [],
    status = "LIVE",
    created_at = datetime.now(),
    updated_at = datetime.now(),
    input_schema = CSATResult.model_json_schema()
)
