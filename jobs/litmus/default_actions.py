from datetime import datetime

from litmus.base_agent_config import DEFAULT_JSON_SCHEMA, LLMAction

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
    id = "transfer_conversation",
    name = "transfer_conversation",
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

DEFAULT_TOOL_NAMES = [
        TRANSFER_TO_AGENT_TOOL.name,
        TRANSFER_CALL.name,
        SEND_SMS_TOOL.name,
        GET_KEYPAD_INPUT_TOOL.name,
        PRESS_DTMF_TOOL.name,
        END_CONVERSATION_TOOL.name
    ]
