"""Utility for applying small patch edits to an existing system-prompt using a lightweight LLM.

Only meant for the *minor-change* optimisation path inside PolicyService.
"""

from __future__ import annotations

import asyncio
import time
from logging import getLogger
from typing import List

from pydantic import BaseModel
from shared.enums import Models
from shared.schemas import OpenAIMessage

from agent_policies.prompts.patch_prompt_service_prompt import (
    PATCH_PROMPT_SERVICE_SYSTEM_PROMPT,
)
from clients.litellm import LiteLLMClient

logger = getLogger(__name__)


# ---------------------------------------------------------------------------
# Deterministic replacement helper – can be called directly or by an LLM
# ---------------------------------------------------------------------------


def str_replace(
    prompt: str, old_string: str, new_string: str, first_only: bool = True
) -> str:
    """Replace *old_string* with *new_string* inside *prompt*.

    Args:
        prompt: The full system prompt text.
        old_string: The exact substring to be replaced. It should be long enough to be unique
                    (ideally include 10–20 chars of surrounding context).
        new_string: The replacement string.
        first_only: If True (default) replace only the first occurrence; otherwise replace all.

    Returns:
        The updated prompt string.

    Raises:
        ValueError: If *old_string* is not found in *prompt*.
    """
    count = 1 if first_only else 0  # 0 ➜ replace all occurrences
    if old_string not in prompt:
        raise ValueError(
            "old_string not found in prompt; ensure you send enough context for a unique match"
        )

    updated = prompt.replace(old_string, new_string, count)
    return updated


# ---------------------------------------------------------------------------
# Pydantic model for structured response
# ---------------------------------------------------------------------------


class ReplaceResponse(BaseModel):
    old_string: str
    new_string: str
    too_big: bool = False


class PatchPromptService:
    """Generate a patched prompt by applying a small edit via Claude/Sonnet."""

    @staticmethod
    async def apply_patch(
        current_prompt: str,
        section_name: str,
        old_markdown: str,
        new_markdown: str,
    ) -> str:
        """Return a new prompt with *section_name* replaced by *new_markdown*.

        Args:
            current_prompt: Full existing system prompt.
            section_name: Human-readable name of the section (for model instruction).
            new_markdown: Replacement markdown.
            old_markdown: The original markdown for that section. This is provided
                solely as additional context to the LLM so it can more reliably identify the
                correct substring to replace.
        """
        start_time = time.time()
        logger.info(
            f"Starting patch operation for section '{section_name}' - current: {len(current_prompt)} chars, new: {len(new_markdown) if new_markdown else 0} chars"
        )

        replacement_text = new_markdown or ""  # empty string signals deletion

        if not replacement_text:
            logger.info(f"Deletion operation for section '{section_name}'")

        user_message = (
            f"<CURRENT_PROMPT>\n{current_prompt}\n</CURRENT_PROMPT>\n\n"
            f"<OLD_SECTION>\n{old_markdown}\n</OLD_SECTION>\n"
            f"<NEW_SECTION>\n{replacement_text}\n</NEW_SECTION>"
        )

        messages: List[OpenAIMessage] = [
            OpenAIMessage(role="system", content=PATCH_PROMPT_SERVICE_SYSTEM_PROMPT),
            OpenAIMessage(role="user", content=user_message),
        ]

        llm_start_time = time.time()
        fast_model = Models.CLAUDE_4_SONNET.value
        logger.info(
            f"Sending patch request using model '{fast_model}' (msg {len(user_message)} chars)..."
        )

        # Prefer structured response via LiteLLMClient; if it errors, caller will catch.
        structured: ReplaceResponse = await LiteLLMClient.get_structured_response(
            messages=messages,
            response_model=ReplaceResponse,
            model=fast_model,
            metadata={
                "pipeline": "policy_prompt_patch",
                "section_name": section_name,
            }
        )
        logger.info(
            f"Structured response received from LLM: too_big={structured.too_big}, "
            f"old_string_len={len(structured.old_string) if structured.old_string else 0}, "
            f"new_string_len={len(structured.new_string) if structured.new_string else 0}, "
            f"old_string_preview={structured.old_string[:80]!r}, "
            f"new_string_preview={structured.new_string[:80]!r}"
        )

        # handle too_big
        if structured.too_big:
            raise ValueError(
                "LLM indicated patch is too big; falling back to full generation."
            )

        result = str_replace(
            prompt=current_prompt,
            old_string=structured.old_string,
            new_string=structured.new_string,
        )

        end_time = time.time()
        logger.info(
            f"Patch completed in {end_time - start_time:.2f}s (Claude: {end_time - llm_start_time:.2f}s) - result: {len(result)} chars ({len(result) - len(current_prompt):+d})"
        )

        return result

    # Convenience synchronous wrapper (for unit tests)
    @staticmethod
    def apply_patch_sync(
        current_prompt: str,
        section_name: str,
        old_markdown: str,
        new_markdown: str,
    ) -> str:
        logger.info(f"Running synchronous patch for section '{section_name}'")
        return asyncio.run(
            PatchPromptService.apply_patch(
                current_prompt=current_prompt,
                section_name=section_name,
                new_markdown=new_markdown,
                old_markdown=old_markdown,
            )
        )
