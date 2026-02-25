import logging
from typing import List

from insights.elastic_cache_client import fetch_cached_summaries_embeddings
from insights.elastic_client import get_field_mappings, get_transcripts
from insights.insights_models import InsightPreviewRequest, InsightTicketStatistics, Ticket
from insights.insights_run import analyze_clusters

logger = logging.getLogger("insights.preview")

async def run_insight_preview(request: InsightPreviewRequest) -> dict:
    """Core logic for insights preview (cache-first, non-persisted).

    Steps:
      1) Filter provided ticket_ids by intent/subintents in ES
      2) MGET transcripts minimal fields by filtered ids
      3) Cache-first summaries/embeddings; compute misses and write back
      4) Cluster + generate actionables
      5) Return ephemeral items + stats
    """
    logger.info(
        "[run_insight_preview] start org_id=%s run_id=%s insight_id=%s medium=%s intent=%s sub_intents=%s ticket_ids=%s",
        request.org_id,
        request.run_id,
        request.insight_id,
        getattr(request.ticket_medium, "value", str(request.ticket_medium)),
        request.intent,
        request.sub_intents,
        len(request.ticket_ids or []),
    )

    # 1) Filter provided ticket_ids by intent/subintents in ES
    # TODO comment out the org_id and use the request.org_id
    # org_id = "da5f987a-59ad-42b6-95bd-483c80256ff4"
    
    fields = get_field_mappings(request.ticket_medium)
    filtered_ids: List[str] = []
    try:
        # Build filters dict consistent with our transcript utility
        filters = {}
        if request.ticket_ids:
            filters[fields["id_field"]] = request.ticket_ids
        if request.intent:
            filters["intent"] = request.intent
        if request.sub_intents:
            for i, val in enumerate(request.sub_intents[:5]):
                if val:
                    filters[f"subintent_levels.l{i+1}"] = val

        logger.info(
            "[run_insight_preview] get_transcripts filters=%s size=%s",
            filters,
            len(request.ticket_ids or []),
        )
        transcripts_all = await get_transcripts(
            medium=request.ticket_medium,
            # org_id = org_id,
            org_id=request.org_id,
            count=len(request.ticket_ids or []),
            filters=filters,
            days_back=36500,
            is_amazon_connect=bool(getattr(request, "is_amazon_connect", False)),
        )
        filtered_ids = [t.id for t in transcripts_all]
    except Exception as e:
        logger.error("[run_insight_preview] ES filter/get_transcripts failed: %s", e, exc_info=True)
        filtered_ids = []
        transcripts_all = []

    if not filtered_ids:
        logger.info("[run_insight_preview] no filtered ids returned (is_filtered=%s)", bool(request.intent or request.sub_intents))
        return {
            "items": [],
            "ticket_statistics": {"total_examined": 0, "tickets_with_signal": 0, "percentage_with_signal": 0.0},
            "is_filtered": bool(request.intent or request.sub_intents),
        }

    # 2) Cache-first: fetch summaries/embeddings for all filtered ids
    cached = await fetch_cached_summaries_embeddings(
        # org_id = org_id,
        org_id=request.org_id,
        insight_id=request.insight_id,
        summarization_prompt=request.summarization_prompt,
        ticket_ids=filtered_ids,
    )
    # Determine cached ids in filtered order
    cached_ids = [tid for tid in filtered_ids if cached.get(tid) and cached[tid].get("summary")]
    logger.info("[run_insight_preview] cache summary hits=%s of %s", len(cached_ids), len(filtered_ids))

    if not cached_ids:
        # Nothing usable right now; skip LLM/embedding work. We'll add misses computation later.
        return {
            "items": [],
            "ticket_statistics": {"total_examined": len(filtered_ids), "tickets_with_signal": 0, "percentage_with_signal": 0.0},
            "is_filtered": bool(request.intent or request.sub_intents),
        }

    # 2b) Attach transcripts to the cached hits only (from step-1 results)
    transcripts_by_id = {t.id: t for t in transcripts_all}
    # Align transcripts and summaries in cached_ids order
    transcripts: List[Ticket] = []
    summaries: List[str] = []
    for tid in cached_ids:
        t = transcripts_by_id.get(tid)
        if not t:
            continue
        transcripts.append(t)
        summaries.append(cached[tid]["summary"]) 

    # Stats anchored to filtered set but reflect usable tickets as tickets_with_signal
    total_examined = len(filtered_ids)
    tickets_with_signal = len(transcripts)
    pct_with_signal = round((tickets_with_signal / total_examined * 100), 1) if total_examined else 0.0
    stats = InsightTicketStatistics(total_examined=total_examined, tickets_with_signal=tickets_with_signal, percentage_with_signal=pct_with_signal)
    logger.info(
        "[run_insight_preview] usable_transcripts=%s / filtered_ids=%s pct_with_signal=%.2f",
        len(transcripts),
        total_examined,
        pct_with_signal,
    )

    # 3) If clustering disabled, mirror full run behavior
    if not request.cluster_config.enabled:
        return {
            "items": [
                {
                    "id": "",
                    "insight_run_id": "",
                    "title": "",
                    "description": "",
                    "expected_improvement": stats.percentage_with_signal,
                    "action_items": [],
                    "ticket_ids": [t.id for t in transcripts],
                    "improvement_direction": request.improvement_direction,
                }
            ],
            "ticket_statistics": stats.model_dump(mode="json"),
            "is_filtered": bool(request.intent or request.sub_intents),
        }

    # 4) Cluster/actionables using cached summaries; embeddings will be recomputed inside
    # Prepare optional embeddings array from cache aligned to summaries
    precomputed = [cached[tid].get("embedding") for tid in cached_ids]

    items, noise_ids, _ = await analyze_clusters(
        ticket_summaries=summaries,
        transcripts=transcripts,
        insight_stats=stats,
        min_cluster_size=max(3, int(len(transcripts) * 0.01)),
        org_id=request.org_id,
        objective=request.objective,
        improvement_direction=request.improvement_direction,
        precomputed_embeddings=precomputed,
    )
    logger.info("[run_insight_preview] analyze_clusters items=%s noise=%s", len(items), len(noise_ids or []))

    return {
        "items": [it.model_dump(mode="json") for it in items],
        "ticket_statistics": stats.model_dump(mode="json"),
        "is_filtered": bool(request.intent or request.sub_intents),
    }


