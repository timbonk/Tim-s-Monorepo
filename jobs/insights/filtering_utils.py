from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

# Standard library
from typing import Any, Dict, List, Literal

from pydantic import BaseModel
from shared.enums import Models  # Re-use central model enum

# LiteLLM for async completion
from clients.router import router
from common.conversation_utils import conv_to_str
from insights.elastic_client import get_ticket_stats, get_transcripts
from insights.enums import RunPeriod

# Project imports
from insights.insights_models import Insight, InsightTicketStatistics, Ticket
from insights.prompts.llm_filter_prompt import FILTER_SYSTEM_PROMPT, FILTER_USER_MESSAGE

# Configure local logger
logger = logging.getLogger("insights.filtering_utils")

# How many parallel LLM calls for filtering – keep small / cheap model
DYNAMIC_FILTER_CONCURRENCY = 100

class _FilterResponse(BaseModel):
    reasoning: str
    answer: Literal["yes", "no"]

async def get_ticket_statistics(
    insight: Insight,
    filters: Dict[str, Any] | None = None,
    *,
    agent_template_id: str | None = None,
) -> InsightTicketStatistics:
    """
    Get statistics about how many tickets were examined to find a specific 
    number of transferred tickets
    
    Args:
        insight: Insight object
        filters: Optional additional filters for the query
        
    Returns:
        InsightTicketStatistics containing total_examined, tickets_with_signal and percentage_with_signal
    """
    # Default to run_period-based window (daily, weekly, monthly)
    if insight.run_period == RunPeriod.DAILY:
        days_back = 1
    elif insight.run_period == RunPeriod.WEEKLY:
        days_back = 7
    else:
        # Default (MONTHLY or anything else) → 30 days
        days_back = 30

    # If an absolute start date is provided, compute an override (inclusive)
    start_override = getattr(insight, "start_date_override", None)
    if start_override:
        today_utc = datetime.now(timezone.utc).date()
        computed_days = (today_utc - start_override).days + 1
        if computed_days > 0:
            days_back = computed_days

    stats = await get_ticket_stats(
        medium=insight.ticket_medium,
        org_id=insight.org_id,
        transferred_count=insight.sample_size,
        days_back=days_back,
        is_amazon_connect=insight.is_amazon_connect,
        filters=filters,
        agent_template_id=agent_template_id,
    )
    
    logger.info(
        "Ticket stats: examined %s tickets, percentage with signal %.2f%%",
        stats.total_examined,
        stats.percentage_with_signal,
    )
    
    return stats

async def get_transcripts_from_elastic(insight: Insight, filters: Dict[str, Any] | None = None) -> List[Ticket]:
    """
    Get the transcripts of the calls/chats for the past count based on the medium
    
    Args:
        insight: Insight object
        filters: Optional additional filters for the query
        
    Returns:
        List of transcripts with their metadata
    """
    # Default days_back from run period
    if insight.run_period == RunPeriod.DAILY:
        days_back = 1
    elif insight.run_period == RunPeriod.WEEKLY:
        days_back = 7
    else:
        days_back = 30

    # Override with absolute start date if provided (inclusive)
    start_override = getattr(insight, "start_date_override", None)
    if start_override:
        today_utc = datetime.now(timezone.utc).date()
        computed_days = (today_utc - start_override).days + 1
        if computed_days > 0:
            days_back = computed_days

    transcripts = await get_transcripts(
        medium=insight.ticket_medium,
        org_id=insight.org_id,
        count=insight.sample_size,
        days_back=days_back,
        filters=filters,
        is_amazon_connect=insight.is_amazon_connect
    )

    return transcripts

async def get_transcripts_from_dynamic_filter(
    insight: Insight,
    transcripts: List[Ticket],
) -> List[Ticket]:
    """Apply an *LLM classifier* so only tickets matching the Insight's
    ``llm_based_filter`` remain.

    • The filter text is a natural-language description provided by analysts.
    • We send each ticket's conversation to a cheap model (o3 / gpt-3.5-turbo)
      and ask for a one-token YES / NO answer.

    Args:
        insight: Current Insight definition (expects ``ticket_filter_config.llm_based_filter``).
        transcripts: Preliminary list of tickets fetched via Elastic.

    Returns:
        A subset of ``transcripts`` that matched the LLM filter – or the original
        list when no LLM filter is configured.
    """

    if not transcripts:
        return []

    llm_filter: str | None = None
    if insight.ticket_filter_config is not None:
        # ticket_filter_config is a Pydantic object, not a dict
        llm_filter = getattr(insight.ticket_filter_config, "llm_based_filter", None)

    if not llm_filter:
        # No LLM filter configured ⇒ keep everything
        return transcripts

    logger.info(
        "Running LLM filter on %d transcripts for insight %s", len(transcripts), insight.id
    )

    semaphore = asyncio.Semaphore(DYNAMIC_FILTER_CONCURRENCY)

    system_msg = FILTER_SYSTEM_PROMPT

    async def _passes_filter(ticket: Ticket) -> bool:
        user_prompt = FILTER_USER_MESSAGE.format(
            filter_text=llm_filter,
            conversation=conv_to_str(ticket.conversation),
        )
        async with semaphore:
            try:
                resp = await router.acompletion(
                    model=Models.GPT_4_1_MINI,
                    messages=[
                        {"role": "system", "content": system_msg},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=0.0,
                    max_tokens=1024,
                    response_format=_FilterResponse,
                )

                from typing import Any as _Any
                resp_any: _Any = resp  # type: ignore
                raw = resp_any.choices[0].message.content.strip()

                try:
                    parsed: _FilterResponse = _FilterResponse.model_validate_json(raw)
                    return parsed.answer.lower() == "yes"
                except Exception:
                    # Fallback to naive yes/no check
                    lower = raw.lower()
                    return lower.startswith("yes") or lower.startswith("y")
            except Exception as exc:  # pragma: no cover – lenient fallback
                logger.error("LLM filter error for ticket %s: %s", ticket.id, exc)
                return False

    results = await asyncio.gather(*[_passes_filter(t) for t in transcripts])

    filtered = [t for t, keep in zip(transcripts, results) if keep]

    logger.info(
        "LLM filter kept %d / %d transcripts (%.1f%%)",
        len(filtered),
        len(transcripts),
        (len(filtered) / len(transcripts) * 100) if transcripts else 0,
    )

    return filtered
