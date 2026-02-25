from typing import Optional, Tuple, Dict, Any, cast

from django.http import JsonResponse
from rest_framework import status

from analytics.serializers import CreateInsightSerializer
from analytics.models import Insight
from analytics.llm.summarization import get_summarization_prompt
from analytics.llm.models import SummarizationPromptResponse

DEFAULT_GENERIC_SUMMARY_PROMPT = (
    "Provide a concise 2-3 sentence summary of the conversation."
)

def _generate_summarisation_prompt(
    *,
    objective: str,
    ticket_filter_config: Optional[dict],
) -> Tuple[str, bool, Optional[str]]:
    """Return (prompt, needs_clarification, question)."""

    summarization_prompt: SummarizationPromptResponse = get_summarization_prompt(
        objective,
        ticket_filter_config=ticket_filter_config,
    )

    if summarization_prompt.extra_clarification_needed:
        return "", True, summarization_prompt.question_to_ask_user

    return str(summarization_prompt.summary_prompt or ""), False, None

def update_insight_definition(
    *,
    insight: Insight,
    body_dict: Dict[str, Any],
) -> Tuple[Optional[Insight], Optional[JsonResponse]]:
    """Return (updated_insight, error_response)."""

    # Cluster config / objective
    cluster_cfg: dict = body_dict.get("cluster_config", insight.cluster_config or {}) or {}
    clustering_enabled: bool = cluster_cfg.get("enabled", True)

    # Map legacy field name to canonical `objective`
    what_user_wants: Optional[str] = body_dict.pop("what_does_user_want_to_know", None)
    if what_user_wants is not None:
        body_dict["objective"] = what_user_wants

    if clustering_enabled and not body_dict.get("objective") and not insight.objective:
        return (
            None,
            JsonResponse(
                {
                    "error": "'objective' is required when clustering is enabled",
                    "details": {"objective": ["This field is required."]},
                },
                status=status.HTTP_400_BAD_REQUEST,
            ),
        )

    # Fail-fast: validate the incoming data before we do any heavy lifting (like LLM calls)
    serializer = CreateInsightSerializer(insight, data=body_dict, partial=True)
    if not serializer.is_valid():
        return (
            None,
            JsonResponse(
                {"error": "Invalid data", "details": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            ),
        )

    # Prompt logic pre-save
    intended_objective: str = body_dict.get("objective", insight.objective or "")
    intended_filter_cfg: Optional[dict] = body_dict.get(
        "ticket_filter_config", insight.ticket_filter_config
    )

    # Decide prompt to save
    if not clustering_enabled:
        summarization_prompt_to_save = (
            insight.summarization_prompt or DEFAULT_GENERIC_SUMMARY_PROMPT
        )
    else:
        needs_regen = (
            intended_objective != insight.objective
            or intended_filter_cfg != insight.ticket_filter_config
        )

        if needs_regen:
            new_prompt, need_clarification, question = _generate_summarisation_prompt(
                objective=intended_objective,
                ticket_filter_config=intended_filter_cfg,
            )

            if need_clarification:
                return (
                    None,
                    JsonResponse(
                        {
                            "extra_clarification_needed": True,
                            "question_to_ask_user": question,
                        },
                        status=status.HTTP_200_OK,
                    ),
                )

            summarization_prompt_to_save = new_prompt
        else:
            summarization_prompt_to_save = insight.summarization_prompt

    # Fallback prompt
    summarization_prompt_to_save = (
        summarization_prompt_to_save or DEFAULT_GENERIC_SUMMARY_PROMPT
    )

    # Save (serializer already validated above)
    updated_insight = cast(Insight, serializer.save(
        summarization_prompt=summarization_prompt_to_save,
    ))

    return updated_insight, None 