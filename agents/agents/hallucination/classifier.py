"""
Hallucination classifier - detects hallucinations in LLM responses.

Used by both voice and chat agents.
"""

import json

from shared.schemas import OpenAIMessage

from agents.hallucination.constants import (
    DETECTION_TIMEOUT,
    HALLUCINATION_MODEL,
    THINKING_CONFIG,
)
from agents.hallucination.prompts import HALLUCINATION_DETECTION_PROMPT
from agents.hallucination.types import HallucinationResult
from clients.router import router
from logger import GlobalLogger


async def classify_hallucination(messages: list[OpenAIMessage]) -> HallucinationResult:
    """
    Classify whether the last assistant message contains hallucinations.

    Uses the v50 prompt adapted for real-time detection.

    Args:
        messages: List of OpenAIMessage (standard format used throughout codebase).
                  The last message is the assistant response to check.

    Returns:
        HallucinationResult with is_hallucination = True or False
    """
    if not messages:
        return HallucinationResult(is_hallucination=False)

    GlobalLogger.info(
        "[Hallucination] Starting classification",
        extra={"message_count": len(messages)}
    )

    try:
        # Build the user message content from the conversation
        user_content = _build_user_message(messages)

        # Create the messages for the classifier
        classifier_messages = [
            {"role": "system", "content": HALLUCINATION_DETECTION_PROMPT},
            {"role": "user", "content": user_content},
        ]

        # Build metadata from global context (call_id, org_id, etc. set at request start)
        metadata = {"pipeline": "hallucination", **GlobalLogger.get_llm_metadata()}

        # Call the LLM with structured output via router (has fallbacks + elastic logging)
        response = await router.acompletion(
            model=HALLUCINATION_MODEL,
            messages=classifier_messages,
            response_format=HallucinationResult,
            thinking=THINKING_CONFIG,
            timeout=DETECTION_TIMEOUT,
            metadata=metadata,
        )

        # Parse the response directly into HallucinationResult
        content = response.choices[0].message.content
        response_json = json.loads(content)
        result = HallucinationResult.model_validate(response_json)

        GlobalLogger.info(
            "[Hallucination] Classification result",
            extra={
                "is_hallucination": result.is_hallucination,
                "severity": result.severity,
                "reason": result.reason[:200] if result.reason else None,
            }
        )

        return result

    except json.JSONDecodeError as e:
        GlobalLogger.error(f"[Hallucination] Failed to parse response as JSON: {e}")
        return HallucinationResult(is_hallucination=False)
    except Exception as e:
        GlobalLogger.error(f"[Hallucination] Classification error: {e}")
        # On error, default to not hallucinating (fail open)
        return HallucinationResult(is_hallucination=False)


def _build_user_message(messages: list[OpenAIMessage]) -> str:
    """
    Build the user message for the classifier from the conversation messages.

    Extracts:
    - System Prompt (already interpolated with variables)
    - Transcript of user/assistant/tool messages

    Uses msg.get_text_content() to handle both string and multimodal content.
    """
    system_prompt = ""
    transcript_lines = []

    for msg in messages:
        text = msg.get_text_content() or ""
        if msg.role == "system":
            system_prompt = text
        elif msg.role in ("user", "assistant", "tool"):
            role_label = {"user": "User", "assistant": "Assistant", "tool": "Tool Result"}.get(msg.role, msg.role)
            transcript_lines.append(f"{role_label}: {text}")

    transcript = "\n".join(transcript_lines)

    return f"""**System Prompt:**
```text
{system_prompt}
```

**Transcript:**
```text
{transcript}
```"""
