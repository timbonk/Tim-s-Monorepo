from constants import TRANSFER_CONV_TOOL_NAME

TRANSFER_TOOL = {
    "type": "function",
    "function": {
        "name": TRANSFER_CONV_TOOL_NAME,
        "description": "Transfer to a human agent when needed.",
        "parameters": {
            "type": "object",
            "properties": {
                "reason": {
                    "type": "string",
                    "description": "The specific reason for transferring to a human agent"
                }
            },
            "required": ["reason"]
        }
    }
}

END_CONVERSATION_TOOL = {
    "type": "function",
    "function": {
        "name": "end_conversation",
        "description": "End the current conversation when appropriate.",
        "parameters": {
            "type": "object",
            "properties": {
                "reason": {
                    "type": "string",
                    "description": "The specific reason for ending the conversation"
                }
            },
            "required": ["reason"]
        }
    }
}
