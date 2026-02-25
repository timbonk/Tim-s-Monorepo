import json

from shared.enums import Models
from shared.schemas import OpenAIMessage

from agents.chat.guardrails.prompts.detection_prompt import GUARDRAIL_DETECTION_PROMPT
from agents.chat.guardrails.prompts.modify_response_prompt import MESSAGE_MODIFICATION_PROMPT
from agents.chat.guardrails.types import (
    Guardrail,
    GuardrailViolation,
    GuardrailViolationList,
    ModificationResponse,
)
from clients.router import router
from logger import GlobalLogger


class GuardrailEngine:
    def __init__(self, guardrails: list[Guardrail]):
        self.guardrails = guardrails

    async def check_for_violation(self, message: str) -> list[GuardrailViolation]:
        # Format all guardrails into a single string
        if self.guardrails == []:
            return []
        guardrail_string = "\n\n".join(
            [
                f"Guardrail name: {guardrail.name}\nGuardrail trigger: {guardrail.trigger}"
                for guardrail in self.guardrails
            ]
        )

        metadata = {"pipeline": "guardrail_detection", **GlobalLogger.get_llm_metadata()}
        response = await router.acompletion(
            model=Models.GPT_4O.value,
            messages=[
                {
                    "role": "system",
                    "content": GUARDRAIL_DETECTION_PROMPT.format(guardrails=guardrail_string),
                },
                {"role": "user", "content": f"Here is the message to check:\n{message}"},
            ],
            response_format=GuardrailViolationList,
            metadata=metadata,
        )

        response_text = response.choices[0].message.content
        try:
            response_json = json.loads(response_text)
            violations_list = GuardrailViolationList.model_validate(response_json)
            return violations_list.violations
        except Exception:
            return []

    async def modify_response(
        self,
        message: str,
        chat_history: list[OpenAIMessage],
        guardrail_violations: list[GuardrailViolation],
    ) -> str | None:
        """Modify the response to comply with the guardrails, return None if its not possible"""
        # Convert violations to a readable format for the prompt
        violations_str = "\n".join(
            [
                f"- Violation of '{v.name}':\n  Reasoning: {', '.join(v.reasoning_steps)}\n  Quoted text: {v.quoted_text or 'N/A'}"
                for v in guardrail_violations
            ]
        )

        # Convert chat history to a readable format
        chat_history_str = "\n".join([f"{msg.role}: {msg.content}" for msg in chat_history])

        metadata = {"pipeline": "guardrail_modification", **GlobalLogger.get_llm_metadata()}
        response = await router.acompletion(
            model=Models.GPT_4O.value,
            messages=[
                {
                    "role": "system",
                    "content": MESSAGE_MODIFICATION_PROMPT.format(violations=violations_str),
                },
                {
                    "role": "user",
                    "content": f"Here is the chat history:\n{chat_history_str} and the message to modify:\n{message}",
                },
            ],
            response_format=ModificationResponse,
            metadata=metadata,
        )

        try:
            response_text = response.choices[0].message.content
            response_json = json.loads(response_text)
            modification = ModificationResponse.model_validate(response_json)
            return modification.modified_message
        except Exception:
            return None
