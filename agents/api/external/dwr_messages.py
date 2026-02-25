"""LLM-powered DWR message helpers."""

import json
from enum import StrEnum

from pydantic import BaseModel, ValidationError
from shared.enums import Models

from clients.router import router
from constants import DOORDASH_ORG_ID
from logger import GlobalLogger

ASYNC_CLASSIFIER_MODEL = Models.GPT_5_NANO.value


class DWRResult(StrEnum):
    YES = "yes"
    NO = "no"
    UNCLEAR = "unclear"


class DWRClassificationResponse(BaseModel):
    result: DWRResult
    feedback: str | None = None
    ack_message: str


# Org-specific DWR acknowledgment message mappings
ORG_DWR_ACK_MESSAGES: dict[str, dict[DWRResult, str]] = {
    DOORDASH_ORG_ID: {
        DWRResult.NO: "We're sorry to hear we couldn't help today. We'll get your feedback to the right team. If there's anything else we can help with, feel free to contact DoorDash Support directly.",
        DWRResult.YES: "Thank you for your response. We've noted it!",
        DWRResult.UNCLEAR: "This is not a monitored number. For more help, please reach out to DoorDash Support in the app.",
    },
}

async def classify_dwr_reply(
    body: str, language: str | None = None, org_id: str | None = None
) -> tuple[DWRResult, str | None, str]:
    """Use GPT-5 nano to classify a DWR SMS reply and craft an acknowledgement."""

    body = body or ""
    prompt_lines = [
        "You classify customer SMS replies for a Did-We-Resolve (DWR) question.",
        'Output strict JSON: {"result": "yes|no|unclear", "feedback": "...", "ack_message": "..."}.',
        "- result MUST be one of yes, no, unclear (lowercase).",
        "- Only include feedback when the customer explicitly provides additional details; otherwise set it to null.",
        "- Copy the customer's words verbatim when providing feedback (no paraphrasing).",
        "- Treat messages asking to stop, cancel, or unsubscribe as unclear.",
    ]

    # Inject org-specific ack messages if available
    if org_id and org_id in ORG_DWR_ACK_MESSAGES:
        org_ack_messages = ORG_DWR_ACK_MESSAGES[org_id]
        prompt_lines.append("- For ack_message, use the provided org-specific messages:")
        prompt_lines.append(f"  - If result is 'yes': {org_ack_messages[DWRResult.YES]}")
        prompt_lines.append(f"  - If result is 'no': {org_ack_messages[DWRResult.NO]}")
        prompt_lines.append(f"  - If result is 'unclear': {org_ack_messages[DWRResult.UNCLEAR]}")
    else:
        prompt_lines.append("- ack_message must be a short professional variation of 'Thank you for your feedback.' (<= 160 chars), no apologies or admissions.")

    if language:
        prompt_lines.append(f"Caller language: {language}")

    prompt = "\n".join(prompt_lines)
    user_content = f"SMS reply:\n```text\n{body or ''}\n```"

    try:
        response = await router.acompletion(
            model=ASYNC_CLASSIFIER_MODEL,
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": user_content},
            ],
            response_format=DWRClassificationResponse,
        )
        content = response.choices[0].message.content
        parsed = DWRClassificationResponse.model_validate(json.loads(content))

        result = parsed.result
        feedback = parsed.feedback.strip() if parsed.feedback else None
        ack = parsed.ack_message.strip()
        if not ack:
            raise ValueError("Ack message from classifier was empty")

        return result, feedback, ack
    except (ValidationError, json.JSONDecodeError) as err:
        GlobalLogger.warning(f"Failed to parse DWR classifier payload: {err}")
    except Exception as err:
        GlobalLogger.warning(f"LLM DWR classification failed: {err}")

    fallback_feedback = body.strip() or None
    fallback_ack = "Thank you for your feedback."
    return DWRResult.UNCLEAR, fallback_feedback, fallback_ack
