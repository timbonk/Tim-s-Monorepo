from __future__ import annotations

import asyncio
import json
import logging
import random
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from shared.enums import Models
from shared.schemas import OpenAIMessage
from shared.utils.embedding_utils import get_batched_gemini
from shared.utils.s3_client import S3Client

from clients.litellm import LiteLLMClient
from common.clustering_utils import cluster_with_hdbscan, merge_similar_clusters
from common.enums import TicketMedium
from insights.elastic_client import (
    elastic_client as insights_es_client,
)
from insights.elastic_client import (
    get_index_name,
)
from insights.elastic_client import (
    get_transcripts as insights_get_transcripts,
)
from insights.insight_constants import (
    INSIGHT_LLM_BATCH_SIZE,
    MIN_CLUSTER_ABS,
    MIN_NOISE_CLUSTER_ABS,
    NOISE_CLUSTER_FRACTION,
)
from insights.insights_models import Ticket
from insights.insights_run import get_ticket_summaries

from .intent_models import (
    ClusterCandidate,
    GenerateRequest,
    GenerateResult,
    LabelProposal,
)
from .prompts import (
    LABEL_CLUSTER_SYSTEM_PROMPT,
    LABEL_CLUSTER_USER_TEMPLATE,
    SUBINTENT_SUMMARIZATION_PROMPT,
)

logger = logging.getLogger("intents")


def _slugify_subintent_run(req: GenerateRequest) -> str:
    def norm_float(x: float) -> str:
        return f"{x:.6f}".rstrip("0").rstrip(".")

    parts = [
        f"org={req.org_id}",
        f"medium={req.ticket_medium}",
        f"level={req.level}",
        f"days={req.days_back}",
        f"limit={req.sample_limit}",
        f"min={norm_float(req.min_cluster_fraction)}",
        f"max_children={req.max_children_per_node or 0}",
    ]
    return "__".join(parts).lower().replace(" ", "_")


def _write_subintent_outputs_to_s3(req: GenerateRequest, result: GenerateResult, summary: Dict[str, Any]) -> None:
    try:
        bucket = "gigaml-internal"
        s3_client = S3Client(bucket_name=bucket)
        base = f"coinbase/subintent_generation/{_slugify_subintent_run(req)}"
        s3_client.put_object_sync(
            body=json.dumps(result.model_dump(mode="json"), indent=2),
            key=f"{base}/candidates.json",
            content_type="application/json",
        )
        s3_client.put_object_sync(
            body=json.dumps(summary, indent=2),
            key=f"{base}/summary.json",
            content_type="application/json",
        )
        logger.info("Wrote subintent outputs to s3://%s/%s/", bucket, base)
    except Exception as e:
        logger.error("Failed writing subintent outputs to S3: %s", e, exc_info=True)


async def _label_cluster(
    *,
    level: int,
    parent_intent: Optional[str],
    parent_path: List[str],
    example_summaries: List[str],
) -> LabelProposal:
    examples_str = "\n".join(f"- {s}" for s in example_summaries)
    user = LABEL_CLUSTER_USER_TEMPLATE.format(
        level=level,
        parent_intent=parent_intent or "<none>",
        parent_path=parent_path or [],
        examples=examples_str,
    )

    messages: List[OpenAIMessage] = [
        OpenAIMessage(role="system", content=LABEL_CLUSTER_SYSTEM_PROMPT),
        OpenAIMessage(role="user", content=user),
    ]

    proposal: LabelProposal = await LiteLLMClient.get_structured_response(
        messages=messages,
        response_model=LabelProposal,
        model=Models.GPT_4_1_MINI.value,
        reasoning_effort=None,
        metadata={"metadata": "intents_subintent_generation"}
    )
    return proposal


async def generate_for_level(req: GenerateRequest) -> GenerateResult:
    """Generate subintent proposals for a single level across all relevant groups.

    Groups are inferred from existing ticket fields:
      - level=1: (intent)
      - level=2: (intent, l1)
      - level=3: (intent, l1, l2)
      - level=4: (intent, l1, l2, l3)
      - level=5: (intent, l1, l2, l3, l4)
    Only tickets missing the target level are included in grouping for that level.
    """

    medium = TicketMedium(req.ticket_medium)

    # Fetch a superset of recent tickets; grouping and filtering happen in-memory using mget of metadata
    transcripts: List[Ticket] = await insights_get_transcripts(
        medium=medium,
        org_id=req.org_id,
        count=req.sample_limit,
        filters={},
        days_back=req.days_back,
    )

    logger.info(
        "Intents: fetched %d tickets for org=%s medium=%s (days_back=%d, sample_limit=%d)",
        len(transcripts), req.org_id, medium.value, req.days_back, req.sample_limit
    )

    if not transcripts:
        return GenerateResult(candidates=[])

    summaries = await get_ticket_summaries(
        transcripts,
        SUBINTENT_SUMMARIZATION_PROMPT,
        model=Models.GPT_5_NANO,
        batch_size=500,
    )
    logger.info("Intents: generated %d summaries", len(summaries))

    # Embeddings
    embeddings = np.array(await get_batched_gemini(summaries, max_batch_size=100))
    try:
        logger.info("Intents: embeddings shape = (%d, %d)", embeddings.shape[0], embeddings.shape[1])
    except Exception:
        logger.info("Intents: embeddings generated (shape unavailable)")

    # Build a map from ticket id to index position
    transcript_ids = [t.id for t in transcripts]
    id_to_pos: Dict[str, int] = {tid: i for i, tid in enumerate(transcript_ids)}

    # Fetch minimal metadata for grouping via mget
    index_name = get_index_name(medium, req.org_id)
    try:
        mget_body = {"ids": transcript_ids}
        mget_resp = await insights_es_client.mget(index=index_name, body=mget_body, _source_includes=["intent", "subintent_levels"])  # type: ignore[attr-defined]
        docs = mget_resp.get("docs", [])
    except Exception as e:
        logger.error("Failed to mget ticket metadata: %s", e, exc_info=True)
        docs = []

    # Group based on requested level; ONLY require parent levels to exist.
    # Do NOT exclude tickets that already have the target level set (allows overwrite/audit flows).
    def build_group_key(src: Dict[str, Any]) -> Optional[Tuple]:
        """
        Returns a tuple of (intent, l1, ..., l{level-1}) if all required parts exist,
        else None. Example: level=3 -> (intent, l1, l2).
        """
        intent = src.get("intent")
        if not intent:
            return None

        sub = src.get("subintent_levels") or {}

        parts: List[str] = [intent]
        for i in range(1, req.level):
            val = sub.get(f"l{i}")
            if not val:
                return None
            parts.append(val)

        return tuple(parts)

    groups: Dict[Tuple, List[int]] = {}
    for d in docs:
        if not d.get("found"):
            continue
        src = d.get("_source", {})
        doc_id = d.get("_id")
        pos = id_to_pos.get(doc_id)
        if pos is None:
            # If _id is not the same as our ticket id, try to locate by domain id
            # Attempt fallback by matching the id field within source if present
            # Otherwise skip
            continue
        key = build_group_key(src)
        if key is None:
            continue
        groups.setdefault(key, []).append(pos)

    logger.info("Intents: built %d groups for level=%d", len(groups), req.level)

    candidates: List[ClusterCandidate] = []
    semaphore = asyncio.Semaphore(INSIGHT_LLM_BATCH_SIZE)

    # Process each group independently
    for group_key, idx_list in groups.items():
        if len(idx_list) < 2:
            continue

        logger.info("Intents: processing group=%s size=%d", group_key, len(idx_list))
        group_embeddings = embeddings[idx_list]
        g_min_cluster_size = max(
            MIN_CLUSTER_ABS, int(len(idx_list) * req.min_cluster_fraction)
        )
        g_labels, g_stats = cluster_with_hdbscan(group_embeddings, min_cluster_size=g_min_cluster_size)

        # Noise re-clustering for group
        try:
            noise_idx = np.where(g_labels == -1)[0]
            if len(noise_idx) >= 2:
                small_min = max(MIN_NOISE_CLUSTER_ABS, int(len(idx_list) * NOISE_CLUSTER_FRACTION))
                leaf_labels, leaf_stats = cluster_with_hdbscan(
                    group_embeddings[noise_idx],
                    min_cluster_size=small_min,
                    min_samples=1,
                    cluster_selection_method="leaf",
                )
                if np.any(leaf_labels != -1):
                    max_existing = max([lbl for lbl in g_labels if lbl != -1]) if np.any(g_labels != -1) else -1
                    offset = max_existing + 1
                    g_labels[noise_idx] = np.where(leaf_labels != -1, leaf_labels + offset, -1)
                    for orig_leaf_id, st in leaf_stats.items():
                        gid = orig_leaf_id + offset
                        st_points = [noise_idx[i] for i in st["point_indices"]]
                        g_stats[gid] = {**st, "point_indices": st_points, "exemplar_idx": noise_idx[st["exemplar_idx"]]}
        except Exception as e:
            logger.warning("Group noise re-clustering failed: %s", e, exc_info=True)

        mg_labels, mg_stats = merge_similar_clusters(g_labels, g_stats, group_embeddings, similarity_threshold=0.95)
        logger.info("Intents: group=%s clusters_after_merge=%d (min_size=%d)", group_key, len(mg_stats), g_min_cluster_size)

        parent_intent = group_key[0]
        parent_path = [] if req.level == 1 else [x for x in group_key[1:] if x is not None]

        async def emit_for_cluster(cid: int, st: Dict[str, Any]) -> Optional[ClusterCandidate]:
            local_points = st["point_indices"]
            if len(local_points) < g_min_cluster_size:
                return None
            global_points = [idx_list[p] for p in local_points]
            k = min(10, len(local_points))
            ex_local = random.sample(local_points, k=k) if k > 0 else []
            ex_global = [idx_list[p] for p in ex_local]
            example_summaries = [summaries[i] for i in ex_global]
            ticket_ids_all = [transcript_ids[i] for i in global_points]

            async with semaphore:
                try:
                    proposal = await _label_cluster(
                        level=req.level,
                        parent_intent=parent_intent,
                        parent_path=parent_path,
                        example_summaries=example_summaries,
                    )
                except Exception as e:
                    logger.error("Labeling failed for group %s cluster %s: %s", group_key, cid, e)
                    return None

            candidate = ClusterCandidate(
                level=req.level,
                parent_intent=parent_intent,
                parent_path=parent_path,
                cluster_id_path=[cid],
                size=len(global_points),
                ticket_ids_all=ticket_ids_all,
                example_summaries=example_summaries,
                label=proposal.label,
                rationale=proposal.rationale,
            )
            logger.info(
                "Intents: group=%s emitted candidate size=%d label=%s",
                group_key,
                candidate.size,
                candidate.label,
            )
            return candidate

        results = await asyncio.gather(*[emit_for_cluster(cid, st) for cid, st in mg_stats.items()])
        group_candidates = [c for c in results if c]
        group_candidates.sort(key=lambda c: c.size, reverse=True)
        if req.max_children_per_node and req.max_children_per_node > 0:
            group_candidates = group_candidates[: req.max_children_per_node]
        candidates.extend(group_candidates)

    # Final summary logs
    try:
        logger.info(
            "Intents: finished level=%d; total_groups=%d; total_candidates=%d",
            req.level, len(groups), len(candidates)
        )
        # Full output log grouped by parent intent/path (may be large)
        grouped_output: Dict[str, Any] = {}
        for c in candidates:
            key = f"{c.parent_intent}::{','.join(c.parent_path) if c.parent_path else ''}"
            if key not in grouped_output:
                grouped_output[key] = {
                    "parent_intent": c.parent_intent,
                    "parent_path": c.parent_path,
                    "candidates": []
                }
            grouped_output[key]["candidates"].append({
                "level": c.level,
                "size": c.size,
                "label": c.label,
                "rationale": c.rationale,
                "ticket_ids_all": c.ticket_ids_all,
                "example_summaries": c.example_summaries,
            })

        logger.info("Intents: full result (grouped) = %s", json.dumps(grouped_output, ensure_ascii=False))
    except Exception:
        pass

    result = GenerateResult(candidates=candidates)

    # Build compact summary for S3 for quick inspection
    try:
        grouping_preview: Dict[str, Any] = {}
        for key, idxs in groups.items():
            grouping_preview[str(key)] = {
                "size": len(idxs),
            }
        # Build groups of labels per parent for easy reading
        grouped_candidates: Dict[Tuple[str, Tuple[str, ...]], List[ClusterCandidate]] = {}
        for c in candidates:
            key = (c.parent_intent or "<none>", tuple(c.parent_path))
            grouped_candidates.setdefault(key, []).append(c)

        groups_summary: List[Dict[str, Any]] = []
        for (pi, pp), cands in grouped_candidates.items():
            ordered = sorted(cands, key=lambda x: x.size, reverse=True)
            groups_summary.append({
                "parent_intent": pi,
                "parent_path": list(pp),
                "count": len(ordered),
                "labels": [
                    {"label": c.label, "rationale": c.rationale, "size": c.size}
                    for c in ordered
                ],
            })

        summary_payload = {
            "org_id": req.org_id,
            "ticket_medium": req.ticket_medium,
            "level": req.level,
            "days_back": req.days_back,
            "sample_limit": req.sample_limit,
            "min_cluster_fraction": req.min_cluster_fraction,
            "max_children_per_node": req.max_children_per_node,
            "num_groups": len(groups),
            "num_candidates": len(candidates),
            "groupings": grouping_preview,
            "groups": groups_summary,
        }
    except Exception:
        summary_payload = {"error": "failed to build summary"}

    _write_subintent_outputs_to_s3(req, result, summary_payload)
    return result



