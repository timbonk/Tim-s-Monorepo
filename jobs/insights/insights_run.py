import asyncio
import logging
import os
import traceback
from collections import Counter
from typing import Any, Dict, List, Tuple

import numpy as np
from shared.enums import Models
from shared.utils.embedding_utils import get_batched_gemini
from shared.utils.vault import get_secret

from clients.giga_support import giga_support_client
from clients.router import router
from common.clustering_utils import cluster_with_hdbscan, merge_similar_clusters
from common.conversation_utils import conv_to_str
from common.enums import TicketMedium
from insights.elastic_cache_client import store_insight_ticket_cache_batch
from insights.filtering_utils import (
    get_ticket_statistics,
    get_transcripts_from_dynamic_filter,
    get_transcripts_from_elastic,
)
from insights.insight_cache import local_cache
from insights.insight_constants import (
    BASE_CLUSTER_FRACTION,
    INSIGHT_LLM_BATCH_SIZE,
    MIN_CLUSTER_ABS,
    MIN_NOISE_CLUSTER_ABS,
    NOISE_CLUSTER_FRACTION,
    VOICE_RESPONSE_SEPARATOR,
)
from insights.insights_models import (
    ImprovementDirection,
    Insight,
    InsightRunItem,
    InsightTicketStatistics,
    InsightType,
    Ticket,
)
from insights.pca_analysis import run_pca_analysis
from insights.prompts.extract_potential_improvement import (
    EXTRACT_POTENTIAL_IMPROVEMENT_PROMPT,
    EXTRACT_POTENTIAL_IMPROVEMENT_USER_MESSAGE,
    PotentialImprovement,
)
from insights.prompts.ticket_summary_prompt import TICKET_SUMMARY_USER_MESSAGE

os.environ["GEMINI_API_KEY"] = get_secret("GEMINI_API_KEY")
os.environ["OPENAI_API_KEY"] = get_secret("OPENAI_API_KEY")

# Configure logger
logger = logging.getLogger('improve_resolution')

# Cache for agent policies to avoid multiple network calls
_POLICY_CACHE: Dict[str, str] = {}

async def run_insight(insight: Insight) -> Dict[str, Any]:
    """Execute a single STATIC insight and persist the run.

    For now the helper supports only *static* insights (Elastic-filter based).
    Returns the analytics service response after the InsightRun is stored.
    """

    # Build the optional Elastic filter from the insight definition (if any)
    elastic_filter = {}
    if insight.ticket_filter_config and insight.ticket_filter_config.elastic_filter:
        elastic_filter = insight.ticket_filter_config.elastic_filter

    # Handle agent template filtering
    if insight.agent_template_id:
        if insight.ticket_medium == TicketMedium.VOICE:
            # Voice tickets store agent_template_id directly
            elastic_filter['agent_template_id'] = insight.agent_template_id
            logger.info(f"Added agent template filter for voice insight {insight.id}: template_id={insight.agent_template_id}")
        else:
            # For chat/email tickets, ignore agent template filtering for now
            logger.info(f"Ignoring agent template filter for {insight.ticket_medium} insight {insight.id}: template_id={insight.agent_template_id} (not supported yet)")

    ticket_stats: InsightTicketStatistics = await get_ticket_statistics(
        insight,
        filters=elastic_filter,
        agent_template_id=(insight.agent_template_id if insight.ticket_medium == TicketMedium.VOICE else None),
    )

    transcripts: List[Ticket] = await get_transcripts_from_elastic(insight, filters=elastic_filter)

    # apply dynamic filter if any 
    if insight.ticket_filter_config and insight.ticket_filter_config.type == InsightType.DYNAMIC:
        transcripts = await get_transcripts_from_dynamic_filter(insight, transcripts)

        # update ticket stats 
        ticket_stats.tickets_with_signal = len(transcripts)
        ticket_stats.percentage_with_signal = (
            round((ticket_stats.tickets_with_signal / ticket_stats.total_examined * 100), 1)
            if ticket_stats.total_examined else 0.0
        )

    if not transcripts:
        logger.warning("No transcripts found for insight %s – nothing to analyse", insight.id)

        # Still create an empty run so UI shows zero state
        run_payload = {
            "insight": insight.id,
            "ticket_statistics": ticket_stats.model_dump(mode="json"),
            "items": [],
        }

        try:
            response = await giga_support_client.submit_insight_run(
                insight_id=insight.id,
                ticket_statistics=run_payload["ticket_statistics"],
                items=[],
                noise_ticket_ids=[],
            )
            return response
        except Exception as exc:
            logger.error("Failed to submit empty insight run: %s", exc, exc_info=True)
            raise

    # Prepare container for results
    potential_improvements: List[InsightRunItem]
    noise_ticket_ids: List[str] = []
    # Variables used only when clustering is enabled
    ticket_summaries: List[str] | None = None
    embeddings_array: Any | None = None

    # If clustering is disabled, return just the filtered tickets with no clustering
    if not insight.cluster_config.enabled:
        potential_improvements = [
            InsightRunItem(
                id="",
                insight_run_id="",
                title=insight.name,
                description=insight.description,
                expected_improvement=ticket_stats.percentage_with_signal,
                action_items=[],
                ticket_ids=[t.id for t in transcripts],
                improvement_direction=insight.improvement_direction
            )
        ]
    else:
        # Generate ticket summaries using the insight's summarization prompt
        # Keep GPT-4.1-mini for speed, but increase concurrency to 300
        ticket_summaries = await get_ticket_summaries(
            transcripts,
            insight.summarization_prompt,
            model=Models.GPT_4_1_MINI,
            batch_size=300,
        )

        min_cluster_size = max(MIN_CLUSTER_ABS, int(len(transcripts) * BASE_CLUSTER_FRACTION))
        logger.info(
            f"Using min_cluster_size of {min_cluster_size}"
            f" ({BASE_CLUSTER_FRACTION * 100:.1f}% of {len(transcripts)} tickets)"
        )

        potential_improvements, noise_ticket_ids, embeddings_array = await analyze_clusters(
            ticket_summaries,
            transcripts,
            ticket_stats,
            min_cluster_size,
            insight.org_id,
            insight.objective,
            insight.improvement_direction,
        )

    try:
        response = await giga_support_client.submit_insight_run(
            insight_id=insight.id,
            ticket_statistics=ticket_stats.model_dump(mode="json"),
            items=[item.model_dump(mode="json") for item in potential_improvements],
            noise_ticket_ids=noise_ticket_ids,
        )
        # Best-effort cache write (non-blocking for core flow). Only when clustering ran.
        if insight.cluster_config.enabled and ticket_summaries is not None and embeddings_array is not None:
            try:
                await store_insight_ticket_cache_batch(
                    org_id=insight.org_id,
                    insight_id=insight.id,
                    insight_run_id=str(response.get("id", "")),
                    summarization_prompt=insight.summarization_prompt,
                    ticket_ids=[t.id for t in transcripts],
                    summaries=ticket_summaries,
                    embeddings=(
                        embeddings_array.tolist() if hasattr(embeddings_array, "tolist") else embeddings_array
                    ),
                    created_at_iso=response.get("created_at"),
                )
            except Exception as cache_exc:
                logger.warning("Failed to cache summaries/embeddings: %s", cache_exc, exc_info=True)
        return response
    except Exception as exc:
        logger.error("Failed to submit insight run: %s", exc, exc_info=True)
        raise

@local_cache
async def get_summary(
    transcript: Ticket,
    summarization_prompt: str,
    model: Models = Models.GPT_4_1_MINI,
) -> str:
    """
    Get the transfer summary for a single transcript.

    Parameters
    - summarization_prompt: system prompt for summarization
    - model: optional LLM model selector (defaults to GPT_4_1_MINI)
    """
    user_prompt = TICKET_SUMMARY_USER_MESSAGE.format(conversation=conv_to_str(transcript.conversation))
    messages = [
        {"role": "system", "content": summarization_prompt},
        {"role": "user", "content": user_prompt}
    ]
    
    model_name = model.value if hasattr(model, "value") else str(model)
    kwargs = {
        "model": model,
        "messages": messages,
        "max_completion_tokens": 2048,
    }

    # Temperature handling
    if "gpt-5" not in model_name:
        kwargs["temperature"] = 0.0

    # GPT-5-specific extras (gpt-5.1 and gpt-5.2 don't support "minimal", only "none")
    if "gpt-5" in model_name and "gpt-5.1" not in model_name and "gpt-5.2" not in model_name:
        kwargs["reasoning_effort"] = "minimal"
        kwargs["allowed_openai_params"] = ["reasoning_effort"]
    elif "gpt-5.1" in model_name or "gpt-5.2" in model_name:
        kwargs["reasoning_effort"] = "none"
        kwargs["allowed_openai_params"] = ["reasoning_effort"]

    response = await router.acompletion(**kwargs)
    return response.choices[0].message.content.strip()

async def get_ticket_summaries(
    transcripts: List[Ticket],
    summarization_prompt: str,
    model: Models = Models.GPT_4_1_MINI,
    batch_size: int = 50,
) -> List[str]:
    """
    Get the transfer summaries for the transcripts.

    Parameters
    - summarization_prompt: system prompt for summarization
    - model: optional LLM model selector (defaults to GPT_4_1_MINI)
    - batch_size: concurrency limit for simultaneous summaries (default 50)
    """
    # Use a semaphore to limit concurrency and process results as they complete
    concurrency = batch_size if batch_size and batch_size > 0 else 50
    semaphore = asyncio.Semaphore(concurrency)

    # Pre-allocate to preserve ordering with transcripts
    ticket_summaries: List[str] = [""] * len(transcripts)

    async def summarize_one(idx: int, transcript: Ticket) -> None:
        async with semaphore:
            try:
                summary = await get_summary(transcript, summarization_prompt, model=model)
            except Exception as exc:  # pragma: no cover — robust per-item handling
                logger.error(
                    "Summaries: failed for ticket %s: %s",
                    getattr(transcripts[idx], "id", "<unknown>"),
                    exc,
                    exc_info=True,
                )
                summary = ""
            ticket_summaries[idx] = summary

    tasks = [asyncio.create_task(summarize_one(i, t)) for i, t in enumerate(transcripts)]

    completed = 0
    progress_stride = max(1, len(tasks) // 10)  # log ~10 progress updates
    for fut in asyncio.as_completed(tasks):
        await fut
        completed += 1
        if completed == 1 or completed % progress_stride == 0 or completed == len(tasks):
            logger.info("Summaries: %d/%d completed (concurrency=%d)", completed, len(tasks), concurrency)

    # Log a single sample summary
    try:
        if transcripts and ticket_summaries:
            sample_ticket_id = getattr(transcripts[0], "id", "<unknown>")
            logger.info("Summaries: sample ticket %s => %s", sample_ticket_id, ticket_summaries[0])
    except Exception:
        logger.exception("Failed to log sample summary")

    return ticket_summaries

def format_cluster_data_for_prompt(
    cluster_id: int,
    all_clusters_stats: Dict[int, Dict],
    ticket_summaries: List[str],
    transcripts: List[Ticket],
    sample_size: int = 10,
    top_clusters: int = 5
) -> str:
    """
    Format cluster data for the prompt, including context from other clusters
    
    Args:
        cluster_id: Current cluster being analyzed
        all_clusters_stats: Statistics for all clusters
        ticket_summaries: List of all transfer summaries
        transcripts: List of all transcripts
        sample_size: Number of examples to include per cluster
        top_clusters: Number of other clusters to include for context
        
    Returns:
        Formatted string with cluster data for the prompt
    """
    result = []
    
    # Get the current cluster's data
    current_indices = all_clusters_stats[cluster_id]['point_indices']
    current_size = len(current_indices)
    
    # Format current cluster data
    result.append(f"## CURRENT CLUSTER (Cluster {cluster_id}, {current_size} tickets)")
    result.append("### Ticket Summaries:")
    
    # Add sample_size summaries from the current cluster
    for i, idx in enumerate(current_indices[:sample_size]):
        result.append(f"{i+1}. {ticket_summaries[idx]}")
    
    result.append("\n### Sample Conversations:")
    # Add sample_size transcripts from the current cluster
    for i, idx in enumerate(current_indices[:min(sample_size, len(current_indices))]):
        if idx < len(transcripts):
            result.append(f"{i+1}. ```\n{conv_to_str(transcripts[idx].conversation)}\n```")
    
    # Get the top clusters by size (excluding the current one)
    other_clusters = [(cid, len(stats['point_indices'])) 
                      for cid, stats in all_clusters_stats.items() 
                      if cid != cluster_id]
    other_clusters.sort(key=lambda x: x[1], reverse=True)
    top_other_clusters = other_clusters[:top_clusters]
    
    # Add data from other top clusters for context
    if top_other_clusters:
        result.append("\n## OTHER TOP CLUSTERS (For Context)")
        
        for other_id, size in top_other_clusters:
            result.append(f"\n### Cluster {other_id} ({size} tickets)")
            other_indices = all_clusters_stats[other_id]['point_indices']
            
            result.append("#### Top Ticket Summaries:")
            # Add up to 5 summaries from each other cluster
            for i, idx in enumerate(other_indices[:min(5, len(other_indices))]):
                result.append(f"{i+1}. {ticket_summaries[idx]}")
    
    return "\n".join(result)

async def analyze_clusters(
    ticket_summaries: List[str],
    transcripts: List[Ticket],
    insight_stats: InsightTicketStatistics,
    min_cluster_size: int,
    org_id: str,
    objective: str,
    improvement_direction: ImprovementDirection,
    precomputed_embeddings: Any | None = None,
) -> Tuple[List[InsightRunItem], List[str], Any]:
    """
    Analyze the clusters of transfer summaries to identify improvement opportunities
    
    Args:
        ticket_summaries: List of summaries
        transcripts: List of transcript objects
        min_cluster_size: Minimum size of clusters for HDBSCAN
        org_id: Organization ID
        
    Returns:
        List of potential improvement items
    """
    logger.info(f"Analyzing {len(ticket_summaries)} summaries using HDBSCAN clustering")

    # Define sizing thresholds up front
    base_min_cluster_size = min_cluster_size  # first-pass clustering threshold
    small_min_cluster_size = max(MIN_NOISE_CLUSTER_ABS, int(len(transcripts) * NOISE_CLUSTER_FRACTION))  # ~0.5 % of data, ≥2

    policy_map: Dict[str, str] = {}
    for t in transcripts:
        if t.agent_id and t.system_prompt and t.system_prompt.strip():
            text = t.system_prompt.strip()
            if VOICE_RESPONSE_SEPARATOR in text:
                text = text.split(VOICE_RESPONSE_SEPARATOR)[0].rstrip()
            if len(text) > 80000:
                text = text[:80000]
            policy_map.setdefault(t.agent_id, text)

    print(f"Have {len(policy_map)} policies")

    # Use precomputed embeddings when provided (preview path). Otherwise compute.
    if precomputed_embeddings is not None:
        try:
            embeddings = precomputed_embeddings
            if not hasattr(embeddings, "shape"):
                embeddings = np.array(embeddings)
        except Exception:
            # Fallback to computing if provided embeddings are invalid
            precomputed_embeddings = None

    if precomputed_embeddings is None:
        # Combine transfer reason with summary for embedding
        embedding_texts = []
        for i, summary in enumerate(ticket_summaries):
            if i < len(transcripts) and hasattr(transcripts[i], 'transfer_reason') and transcripts[i].transfer_reason:
                embedding_text = f"Transfer reason: {transcripts[i].transfer_reason}, Summary: {summary}"
            else:
                embedding_text = summary
            embedding_texts.append(embedding_text)

        # Get embeddings using Gemini batched API (3072-dim, much faster than per-item)
        embeddings = np.array(await get_batched_gemini(
            embedding_texts,
            max_batch_size=100,
        ))
    
    # Apply HDBSCAN clustering
    cluster_labels, cluster_stats = cluster_with_hdbscan(
        embeddings,
        min_cluster_size=base_min_cluster_size,
    )

    try:
        noise_indices = np.where(cluster_labels == -1)[0]
        noise_ratio = len(noise_indices) / float(len(cluster_labels)) if len(cluster_labels) else 0.0

        if len(noise_indices) >= 2:  # need at least 2 points to cluster
            logger.info(
                "Running second-pass HDBSCAN on %d noise points (%.2f%%) using leaf mode and min_cluster_size=%d",
                len(noise_indices),
                noise_ratio * 100,
                small_min_cluster_size,
            )

            noise_embeddings = embeddings[noise_indices]

            leaf_labels, leaf_stats = cluster_with_hdbscan(
                noise_embeddings,
                min_cluster_size=small_min_cluster_size,
                min_samples=1,
                cluster_selection_method="leaf",
            )

            # If leaf clustering found at least one cluster (label >= 0)
            if np.any(leaf_labels != -1):
                max_existing_cluster = (
                    max([lbl for lbl in cluster_labels if lbl != -1])
                    if np.any(cluster_labels != -1)
                    else -1
                )

                # Remap leaf cluster IDs so they don't collide with first-pass IDs
                leaf_id_offset = max_existing_cluster + 1
                remapped_labels = np.where(
                    leaf_labels != -1,
                    leaf_labels + leaf_id_offset,
                    -1,
                )

                # Inject remapped labels back into main label array
                cluster_labels[noise_indices] = remapped_labels

                # Merge statistics – convert local indices to global indices
                for orig_leaf_id, stats in leaf_stats.items():
                    global_leaf_id = orig_leaf_id + leaf_id_offset

                    global_point_indices = [noise_indices[i] for i in stats["point_indices"]]
                    exemplar_global_idx = noise_indices[stats["exemplar_idx"]]

                    cluster_stats[global_leaf_id] = {
                        **stats,
                        "point_indices": global_point_indices,
                        "exemplar_idx": exemplar_global_idx,
                    }

                logger.info(
                    "Second-pass clustering produced %d additional clusters",
                    len([k for k in leaf_stats.keys()]),
                )
            else:
                logger.info("Second-pass clustering found no clusters inside noise points – keeping original results")

    except Exception as noise_exc:  # pragma: no cover – best-effort enhancement
        logger.warning("Noise re-clustering failed: %s", noise_exc, exc_info=True)

    # Then merge similar clusters
    merged_labels, merged_stats = merge_similar_clusters(
        cluster_labels, 
        cluster_stats, 
        embeddings,
        similarity_threshold=0.95
    )

    # Create potential improvements based on clusters
    potential_improvements: List[InsightRunItem] = []
    
    # Get transcript IDs for reference
    transcript_ids = [t.id for t in transcripts]
    # We'll compute excluded tickets as those not part of any kept cluster item
    included_indices: set[int] = set()
    
    # Dictionary to store improvement titles by cluster ID for PCA visualization
    cluster_titles = {}

    semaphore = asyncio.Semaphore(INSIGHT_LLM_BATCH_SIZE)  # tune concurrency as needed

    async def process_cluster(cluster_id: int, stats: Dict[int, Dict], improvement_direction: ImprovementDirection):
        """Process a single cluster and return an InsightRunItem."""
        indices = stats["point_indices"]
        if len(indices) < small_min_cluster_size:
            return None  # Skip small clusters

        # Determine the majority agent for this cluster (if any)
        majority_agent_id: str | None = None
        agent_ids = [transcripts[i].agent_id for i in indices if transcripts[i].agent_id]
        if agent_ids:
            majority_agent_id = Counter(agent_ids).most_common(1)[0][0]

        # Fetch the policy text once per agent id
        policy_text = policy_map.get(majority_agent_id or "", "")

        # Format the cluster data with context from other clusters
        formatted_cluster_data = format_cluster_data_for_prompt(
            cluster_id=cluster_id,
            all_clusters_stats=merged_stats,
            ticket_summaries=ticket_summaries,
            transcripts=transcripts,
            sample_size=10,
            top_clusters=5
        )

        if policy_text:
            formatted_cluster_data = (
                "## AGENT POLICY (dominant in cluster)\n" + policy_text + "\n\n" + formatted_cluster_data
            )

        # Get the transcript IDs associated with this cluster
        cluster_transcript_ids = [transcript_ids[i] for i in indices if i < len(transcript_ids)]

        llm_prompt = EXTRACT_POTENTIAL_IMPROVEMENT_USER_MESSAGE.format(
            ticket_summaries=formatted_cluster_data,
            objective=objective or ""
        )

        system_prompt = EXTRACT_POTENTIAL_IMPROVEMENT_PROMPT.format(
            objective=objective or ""
        )

        async with semaphore:
            try:
                response = await router.acompletion(
                    model=Models.O3.value,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": llm_prompt}
                    ],
                    temperature=1.0,
                    response_format=PotentialImprovement
                )
            except Exception as e:
                logger.error(f"Error fetching Gemini response for cluster {cluster_id}: {e}, traceback: {traceback.format_exc()}")
                return None

        # Parse the LLM response
        assistant_reply = response.choices[0].message.content.strip()
        try:
            improvement_data: PotentialImprovement = PotentialImprovement.model_validate_json(assistant_reply)
        except Exception:
            logger.error(
                "Failed to parse Gemini response for cluster %s. Raw response: %s",
                cluster_id,
                assistant_reply,
                exc_info=True,
            )
            return None

        # Calculate impact percentage relative to ALL finished tickets examined
        impact_percentage = (len(indices) / insight_stats.total_examined * 100) if insight_stats.total_examined else 0.0

        # Create the improvement item
        improvement = InsightRunItem(
            id="",
            insight_run_id="",
            title=improvement_data.title,
            description=improvement_data.description,
            expected_improvement=round(impact_percentage, 1),
            action_items=improvement_data.action_items,
            ticket_ids=cluster_transcript_ids,
            category=improvement_data.category,
            improvement_direction=improvement_direction
        )
        return (cluster_id, improvement)

    # Launch Gemini calls concurrently for all clusters
    cluster_tasks = [process_cluster(cid, stats, improvement_direction) for cid, stats in merged_stats.items()]
    cluster_results = await asyncio.gather(*cluster_tasks)

    for result in cluster_results:
        if result is None:
            continue
        cid, improvement = result
        potential_improvements.append(improvement)
        cluster_titles[cid] = improvement.title
        # Mark indices from clusters that we actually kept (large enough and parsed OK)
        try:
            for idx in merged_stats[cid]["point_indices"]:
                included_indices.add(idx)
        except Exception:
            pass

    # ------------------------------------------------------------------------
    # Sort improvements by expected impact
    potential_improvements.sort(key=lambda x: (x.expected_improvement or 0), reverse=True)

    # Run PCA analysis after we have the improvement titles
    try:
        run_pca_analysis(
            embeddings=np.array(embeddings),
            cluster_labels=merged_labels,
            ticket_ids=[t.id for t in transcripts],
            summaries=ticket_summaries,
            output_dir="insights/pca_outputs/",
            cluster_titles=cluster_titles
        )
    except Exception as exc:  # pylint: disable=broad-except
        logger.warning("PCA analysis failed: %s", exc, exc_info=True)

    #print all the potential improvements
    for improvement in potential_improvements:
        logger.info("--------------------------------")
        logger.info(f"Title: {improvement.title}")
        logger.info(f"Description: {improvement.description}")
        logger.info(f"Expected Improvement: {improvement.expected_improvement}")
        logger.info(f"Action Items: {improvement.action_items}")
        logger.info("--------------------------------")
    
    try:
        # Any transcript index not included in a kept cluster is considered "noise/excluded"
        excluded_indices = [i for i in range(len(transcripts)) if i not in included_indices]
        noise_ticket_ids: List[str] = [transcript_ids[i] for i in excluded_indices if i < len(transcript_ids)]
    except Exception:
        noise_ticket_ids = []

    return potential_improvements, noise_ticket_ids, embeddings
