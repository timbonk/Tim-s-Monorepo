# tool manager for the LLM to get available tools 
from typing import Dict, List

from litmus.base_agent_config import BaseAgentConfig
from litmus.default_actions import (
    END_CONVERSATION_TOOL,
    GET_KEYPAD_INPUT_TOOL,
    SEND_SMS_TOOL,
    TRANSFER_CALL,
)


class ToolManager:
    def __init__(self, agent_config: BaseAgentConfig):
        self.agent_config = agent_config
        self.tools = []
        self._register_tools()

    def get_available_tools(self) -> List[Dict]:
        return self.tools
    
    def _register_tools(
        self
    ) -> None:
        # Register transfer tool if enabled
        if self.agent_config.human_transfer_config.enabled:
            transfer_tool = TRANSFER_CALL.model_copy()
            
            transfer_reasons = self.agent_config.human_transfer_config.transfer_reasons
            
            reason_descriptions = []
            for reason in transfer_reasons:
                reason_descriptions.append(f"- {reason.name}: {reason.description}")
            
            description = self.agent_config.human_transfer_config.instructions.strip() if self.agent_config.human_transfer_config.instructions.strip() else transfer_tool.description
            if reason_descriptions:
                description += "\nAvailable transfer reasons:\n" + "\n".join(reason_descriptions)
                
                # Create or update input schema with an enum of available reasons
                if "properties" not in transfer_tool.input_schema:
                    transfer_tool.input_schema["properties"] = {}
                    
                transfer_tool.input_schema["properties"]["reason"] = {
                    "type": "string",
                    "description": "The reason for transferring the call",
                    "enum": [reason.name for reason in transfer_reasons]
                }
                
                # Add required field if not present
                if "required" not in transfer_tool.input_schema:
                    transfer_tool.input_schema["required"] = []
                
                if "reason" not in transfer_tool.input_schema.get("required", []):
                    transfer_tool.input_schema["required"].append("reason")
            
            transfer_tool.description = description
            self.tools.append(transfer_tool.get_tool_information())
        
        # Register end conversation tool if enabled
        if self.agent_config.close_ticket_config and self.agent_config.close_ticket_config.enabled:
            end_conversation_tool = END_CONVERSATION_TOOL.model_copy()
            
            close_reasons = self.agent_config.close_ticket_config.close_reasons
            
            reason_descriptions = []
            for reason in close_reasons:
                reason_descriptions.append(f"- {reason.name}: {reason.description}")
            
            description = self.agent_config.close_ticket_config.instructions.strip() if self.agent_config.close_ticket_config.instructions.strip() else end_conversation_tool.description
            if reason_descriptions:
                description += "\nAvailable close reasons:\n" + "\n".join(reason_descriptions)
                end_conversation_tool.input_schema["properties"]["reason"]["enum"] = [
                    reason.name for reason in close_reasons
                ]
            
            end_conversation_tool.description = description
            self.tools.append(end_conversation_tool.get_tool_information())
        
        # Register keypad input tool if enabled
        if self.agent_config.allow_keypad_input_tool:
            self.tools.append(GET_KEYPAD_INPUT_TOOL.get_tool_information())
        
        # Register SMS tool if enabled
        if self.agent_config.allow_send_sms_tool:
            self.tools.append(SEND_SMS_TOOL.get_tool_information())
        
        # Register LLM actions that are available to the LLM
        for action in self.agent_config.actions:
            if action.is_available_to_llm:
                self.tools.append(action.get_tool_information())
        
        # register executable code blocks
        for code_block in self.agent_config.executable_code_blocks:
            if code_block.is_active:
                self.tools.append(code_block.get_tool_information())
