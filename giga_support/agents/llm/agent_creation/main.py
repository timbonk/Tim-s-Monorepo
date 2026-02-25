import litellm 
from agents.llm.agent_creation.prompts.agent_creation import SYSTEM_PROMPT, USER_PROMPT
from enums import LLM
from agents.llm.agent_creation.types import AgentCreationResponse
from logger import Backend


def get_agent_creation_response(initial_policies: str) -> AgentCreationResponse:
    """
    Process documentation through LLM to generate policies, variables, and code blocks.
    
    Returns:
        AgentCreationResponse containing policies, variables, and code_blocks
    """
    messages = [
        {
            'role': 'system',
            'content': SYSTEM_PROMPT
        },
        {
            'role': 'user',
            'content': USER_PROMPT.format(policies=initial_policies)
        }
    ]

    Backend.info(f"LLM input messages: {messages}")

    try:
        response = litellm.completion(
            model=LLM.CLAUDE_4_5_OPUS,
            messages=messages,
            temperature=0,
            max_tokens=32000,
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "agent_creation_response",
                    "strict": True,
                    "schema": AgentCreationResponse.model_json_schema()
                }
            }
        )

        raw_content = response.choices[0].message.content
        Backend.info(f"LLM raw output: {raw_content}")

        parsed_response = AgentCreationResponse.model_validate_json(raw_content)

        Backend.info(f"LLM parsed response: {parsed_response}")
        Backend.info(f"Generated {len(parsed_response.policies)} policies, {len(parsed_response.variables)} variables, {len(parsed_response.code_blocks)} code blocks")

        return parsed_response
        
    except Exception as e:
        Backend.error(f"Error getting agent creation response: {e}")
        raise e