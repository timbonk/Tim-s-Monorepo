import logging
import traceback
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

from elasticsearch import AsyncElasticsearch
from shared.utils.vault import get_secret

from common.enums import TicketMedium
from constants import READ_ALIAS_SUFFIX, ElasticIndexPrefix
from elastic.client import ElasticClient
from insights.insight_utils import _extract_system_prompt
from insights.insights_models import InsightTicketStatistics, Ticket

# Configure logger
logger = logging.getLogger('insights.elastic')

# Initialize Elasticsearch client
elastic_client = AsyncElasticsearch(
    get_secret("ELASTIC_ENDPOINT"),
    api_key=get_secret("ELASTIC_API_KEY"),
    request_timeout=120,
    max_retries=3,
    retry_on_timeout=True,
    retry_on_status=[502, 503, 504]  # Retry on server errors
)

async def get_doc(index: str, id: str, fields: List[str] = None) -> dict | None: 
    doc = await elastic_client.get(index=index, id=id, source_includes=fields)
    return doc.get("_source") if doc else None

def get_index_name(medium: TicketMedium, org_id: str) -> str:
    """
    Determine the Elasticsearch index name based on medium type and org_id
    
    Args:
        medium: The ticket medium (chat, voice, email)
        org_id: The organization ID
        
    Returns:
        The appropriate Elasticsearch index name
    """
    if medium.value == "chat":
        return f"{ElasticIndexPrefix.CHAT_TICKETS}{org_id}"
    elif medium.value == "voice":
        # Voice calls use read alias
        return f"{ElasticIndexPrefix.VOICE_TICKETS}{org_id}{READ_ALIAS_SUFFIX}"
    else:  # Default to email
        return f"{ElasticIndexPrefix.EMAIL_TICKETS}{org_id}"

def get_field_mappings(medium: TicketMedium) -> Dict[str, str]:
    """
    Get the field mappings for different medium types
    
    Args:
        medium: The ticket medium (chat, voice, email)
        
    Returns:
        Dictionary of field mappings
    """
    if medium.value == "chat":
        return {
            "conversation_field": "messages",
            "id_field": "conversation_id",
            "finished_time_field": "finished_at",
            "created_time_field": "created_at",
            "status_field": "status",
            "reason_field": "reason"
        }
    elif medium.value == "voice":
        return {
            "conversation_field": "messages",
            "id_field": "call_id",
            "finished_time_field": "created_at",  # Voice may not have finished_at
            "created_time_field": "created_at",
            "status_field": "status",
            "reason_field": "reason"
        }
    else:  # Default to email
        return {
            "conversation_field": "messages",
            "id_field": "conversation_id",
            "finished_time_field": "finished_at",
            "created_time_field": "created_at",
            "status_field": "status",
            "reason_field": "reason"
        }

async def build_field_query(field: str, value: Any) -> Dict[str, Any]:
    """
    Build an appropriate Elasticsearch query for a field.
    
    Args:
        field: The field name (e.g., 'session_analysis.resolution_status')
        value: The value to match (can be a single value or list)
        
    Returns:
        Dictionary representing the appropriate Elasticsearch query
    """
    # Use standard term/terms queries for all fields
    if isinstance(value, list):
        return {"terms": {field: value}}
    else:
        return {"term": {field: value}}

async def get_transcripts(
    medium: TicketMedium,
    org_id: str,
    count: int,
    filters: Dict[str, Any] | None = None,
    days_back: int = 30,
    is_amazon_connect: bool = False,
) -> List[Ticket]:
    """
    Get transcripts from Elasticsearch based on the provided parameters
    
    Args:
        medium: The ticket medium (chat, voice, email)
        org_id: The organization ID
        count: The number of transcripts to retrieve
        filters: Optional dictionary of filters to apply
        days_back: Number of days to look back (default: 30)
        
    Returns:
        List of transcripts with their metadata
    """
    # Get the index name
    index = get_index_name(medium, org_id)
    logger.info(f"Using index: {index} for transcript retrieval")
    
    # Get field mappings
    fields = get_field_mappings(medium)
    
    # Calculate time range
    days_ago = int((datetime.now(tz=timezone.utc) - timedelta(days=days_back)).timestamp() * 1000)
    now = int(datetime.now(tz=timezone.utc).timestamp() * 1000)
    
    # Build the query
    query = {
        "bool": {
            "must": [
                {
                    "range": {
                        fields["created_time_field"]: {
                            "gte": days_ago,
                            "lte": now
                        }
                    }
                }
            ],
            "must_not": [
                {"terms": {fields["status_field"]: ["pending", "processing", "started"]}}
            ]
        }
    }
    
    # Apply additional filters if provided
    if filters:
        logger.info(f"Applying filters: {filters}")
        
        # Handle case where filters might be nested under 'elastic_filter' key
        if 'elastic_filter' in filters and isinstance(filters['elastic_filter'], dict):
            # Extract the elastic_filter and merge with other filters
            elastic_filter_content = filters['elastic_filter']
            other_filters = {k: v for k, v in filters.items() if k != 'elastic_filter'}
            actual_filters = {**other_filters, **elastic_filter_content}
            logger.info(f"Flattened elastic_filter: {actual_filters}")
        else:
            actual_filters = filters
            
        # Filter out non-Elasticsearch fields (like 'type')
        elasticsearch_filters = {k: v for k, v in actual_filters.items() if not k.startswith('type')}
            
        for field, value in elasticsearch_filters.items():
            # Use the helper function to build appropriate query for regular or nested fields
            field_query = await build_field_query(field, value)
            query["bool"]["must"].append(field_query)
    
    if is_amazon_connect:
        query["bool"]["must"].append({
            "term": {"initialization_values.is_amazon_connect": "true"}
        })
    
    # Log the final query for debugging purposes
    logger.info(f"Elasticsearch query for transcripts (org_id={org_id}, medium={medium.value}): {query}")
    
    # Execute the search query using Scroll to avoid large single responses
    try:
        page_size = max(1, min(500, count))
        source_includes = [
            fields["id_field"],
            fields["conversation_field"],
            fields["created_time_field"],
            fields["finished_time_field"],
            fields["status_field"],
            fields["reason_field"],
            "agent_id",
            "agent_config",
        ]

        response = await elastic_client.search(
            index=index,
            body={
                "size": page_size,
                "query": query,
                "sort": [{fields["finished_time_field"]: {"order": "desc"}}],
                "_source": source_includes,
            },
            scroll="2m",
        )

        scroll_id = response.get("_scroll_id")
        total_examined = 0
        final_tickets: list[Ticket] = []

        try:
            while True:
                hits = response.get("hits", {}).get("hits", [])
                if not hits:
                    break

                for hit in hits:
                    src = hit.get("_source", {})
                    conversation = src.get(fields["conversation_field"])  # filter out empty
                    if not conversation:
                        continue

                    ticket = Ticket(
                        id=src.get(fields["id_field"]),
                        conversation=conversation,
                        transfer_reason=src.get(fields["reason_field"]),
                        agent_id=src.get("agent_id"),
                        system_prompt=_extract_system_prompt(src.get("agent_config")),
                    )
                    final_tickets.append(ticket)

                    if len(final_tickets) >= count:
                        break

                total_examined += len(hits)
                if len(final_tickets) >= count:
                    break

                if not scroll_id:
                    break
                response = await elastic_client.scroll(scroll_id=scroll_id, scroll="2m")
                scroll_id = response.get("_scroll_id")
        finally:
            if scroll_id:
                try:
                    await elastic_client.clear_scroll(scroll_id=scroll_id)
                except Exception as e:
                    logger.warning(f"Failed to clear scroll context: {e}")

        logger.info(
            "Retrieved %d transcripts using scroll (requested=%d, pages_examined=%d)",
            len(final_tickets),
            count,
            (total_examined + page_size - 1) // page_size,
        )
        return final_tickets

    except Exception as e:
        logger.error(f"Error retrieving transcripts from Elasticsearch: {str(e)}, traceback: {traceback.format_exc()}")
        return [] 

# ---------------------------- shared helpers ---------------------------- #

async def _build_bool_query(
    *,
    fields: Dict[str, str],
    org_id: str,
    medium: TicketMedium,
    custom_elastic_client: ElasticClient,
    time_filter: Dict[str, Any],  # {"type": "window", "from": t_from, "to": t_to} | {"type": "threshold", "gte": ts}
    is_amazon_connect: bool,
    filters: Dict[str, Any] | None,
    agent_template_id: str | None,
    for_denominator: bool,
) -> Dict[str, Any]:
    """Construct a consistent Elasticsearch bool query for insights.

    - Applies time range (window or threshold)
    - Adds Amazon Connect scoping, when applicable
    - Flattens provided filters and converts them to term/terms queries
    - Defaults numerator (for_denominator=False) to status=transferred when no filters provided
    - Scopes cohort to `agent_template_id` for Voice when provided
    - Always excludes unfinished statuses in must_not
    """

    must: List[Dict[str, Any]] = []
    # Time range
    if time_filter.get("type") == "window":
        must.append({
            "range": {
                fields["created_time_field"]: {
                    "gte": time_filter["from"],
                    "lte": time_filter["to"],
                }
            }
        })
    else:  # threshold
        must.append({
            "range": {fields["created_time_field"]: {"gte": time_filter["gte"]}}
        })

    # Amazon Connect scoping
    if is_amazon_connect:
        must.append({
            "term": {"initialization_values.is_amazon_connect": "true"}
        })

    # Determine effective filters; default numerator to status="transferred"
    if not for_denominator and not filters:
        effective_filters: Dict[str, Any] = {fields["status_field"]: "transferred"}
    else:
        effective_filters = dict(filters or {})

    # Flatten elastic_filter if provided
    if "elastic_filter" in effective_filters and isinstance(effective_filters["elastic_filter"], dict):
        ef = effective_filters["elastic_filter"]
        other = {k: v for k, v in effective_filters.items() if k != "elastic_filter"}
        effective_filters = {**other, **ef}

    # Remove status filter for denominator (we count all finished tickets),
    # and drop any non-elasticsearch meta keys
    effective_filters = {
        k: v
        for k, v in effective_filters.items()
        if not k.startswith("type") and (not for_denominator or k != fields["status_field"])
    }

    # Convert filters to field queries
    for field, value in effective_filters.items():
        field_query = await build_field_query(field, value)
        must.append(field_query)

    # Cohort scoping by agent template (Voice only)
    # Avoid duplicating the constraint if already present in filters
    if agent_template_id and medium == TicketMedium.VOICE:
        if "agent_template_id" not in effective_filters:
            must.append({"term": {"agent_template_id": agent_template_id}})

    must_not = [{"terms": {fields["status_field"]: ["pending", "processing", "started"]}}]

    return {"bool": {"must": must, "must_not": must_not}}
async def get_ticket_stats(
    medium: TicketMedium,
    org_id: str,
    transferred_count: int,
    days_back: int = 30,
    is_amazon_connect: bool = False,
    filters: Dict[str, Any] | None = None,
    agent_template_id: str | None = None,
) -> InsightTicketStatistics:
    """
    Get just the transfer statistics without returning the actual tickets
    
    Args:
        medium: The ticket medium (chat, voice, email)
        org_id: The organization ID
        transferred_count: The number of transferred tickets to find
        days_back: Number of days to look back (default: 30)
        
    Returns:
        InsightTicketStatistics containing total_examined, tickets_with_signal and
        percentage_with_signal
    """
    index = get_index_name(medium, org_id)
    fields = get_field_mappings(medium)

    # Get the custom elastic client for field resolution
    custom_elastic_client = ElasticClient()

    # Common time range
    t_from = int((datetime.now(tz=timezone.utc) - timedelta(days=days_back)).timestamp()*1000)
    t_to = int(datetime.now(tz=timezone.utc).timestamp()*1000)

    # --- query 1: fetch the N tickets matching the provided filters --------
    try:
        base_query = await _build_bool_query(
            fields=fields,
            org_id=org_id,
            medium=medium,
            custom_elastic_client=custom_elastic_client,
            time_filter={"type": "window", "from": t_from, "to": t_to},
            is_amazon_connect=is_amazon_connect,
            filters=filters,
            agent_template_id=agent_template_id,
            for_denominator=False,
        )

        # Log the final query for debugging purposes
        logger.info(
            f"Elasticsearch query for ticket stats (org_id={org_id}, medium={medium.value}): {base_query}"
        )

        # Use Scroll to retrieve up to 'transferred_count' hits without a single large response
        page_size = max(1, min(500, transferred_count))
        resp1 = await elastic_client.search(
            index=index,
            body={
                "size": page_size,
                "query": base_query,
                "sort": [{fields["created_time_field"]: {"order": "desc"}}],
                "_source": [fields["created_time_field"]],
            },
            scroll="2m",
        )

        scroll_id = resp1.get("_scroll_id")
        try:
            hits_accum: list[dict] = []
            while True:
                page_hits = resp1.get("hits", {}).get("hits", [])
                if not page_hits:
                    break
                hits_accum.extend(page_hits)
                if len(hits_accum) >= transferred_count:
                    break
                if not scroll_id:
                    break
                resp1 = await elastic_client.scroll(scroll_id=scroll_id, scroll="2m")
                scroll_id = resp1.get("_scroll_id")
        finally:
            if scroll_id:
                try:
                    await elastic_client.clear_scroll(scroll_id=scroll_id)
                except Exception as e:
                    logger.warning(f"Failed to clear scroll context: {e}")

        hits = hits_accum[:transferred_count]

        # If fewer tickets were found than requested, we still want an accurate
        # rate over the same time window.
        if len(hits) < transferred_count:
            # Count all finished tickets in the same time window for the same cohort
            denom_query = await _build_bool_query(
                fields=fields,
                org_id=org_id,
                medium=medium,
                custom_elastic_client=custom_elastic_client,
                time_filter={"type": "window", "from": t_from, "to": t_to},
                is_amazon_connect=is_amazon_connect,
                filters=filters,
                agent_template_id=agent_template_id,
                for_denominator=True,
            )

            resp2 = await elastic_client.count(index=index, body={"query": denom_query})

            total_examined = resp2["count"]
            tickets_with_signal = len(hits)
            percentage_with_signal = (tickets_with_signal / total_examined * 100) if total_examined else 0

            logger.info(
                "Found %s tickets with signal after examining %s tickets total (time window %s days)",
                tickets_with_signal,
                total_examined,
                days_back,
            )

            return InsightTicketStatistics(total_examined=total_examined, tickets_with_signal=tickets_with_signal, percentage_with_signal=percentage_with_signal)

        threshold_ts = min(h["_source"][fields["created_time_field"]] for h in hits)

        # --- query 2: count every finished ticket newer than threshold_ts ------
        denom_query = await _build_bool_query(
            fields=fields,
            org_id=org_id,
            medium=medium,
            custom_elastic_client=custom_elastic_client,
            time_filter={"type": "threshold", "gte": threshold_ts},
            is_amazon_connect=is_amazon_connect,
            filters=filters,
            agent_template_id=agent_template_id,
            for_denominator=True,
        )

        resp2 = await elastic_client.count(index=index, body={"query": denom_query})
        total_examined = resp2["count"]
        tickets_with_signal = transferred_count
        percentage_with_signal = (tickets_with_signal / total_examined * 100) if total_examined else 0

        logger.info(f"Found {tickets_with_signal} tickets with signal after examining {total_examined} tickets total")
        return InsightTicketStatistics(total_examined=total_examined, tickets_with_signal=tickets_with_signal, percentage_with_signal=percentage_with_signal)
        
    except Exception as e:
        logger.error(f"Error calculating ticket stats: {str(e)}, traceback: {traceback.format_exc()}")
        return InsightTicketStatistics(total_examined=0, tickets_with_signal=0, percentage_with_signal=0)

async def find_duplicate_session_ids(
    *,
    index: str,
    id_value: str,
    id_field: str,
    fields_to_match: Dict[str, str],
    lookback_minutes: int = 30,
    created_time_field: str = "created_at",
    created_time_value: int
) -> List[str]:
    """
    Find other documents in the provided `index` that have the **same** values for
    the specified `fields_to_match` and were created within the last `lookback_minutes`.

    Returns:
        List of Elasticsearch document IDs that satisfy all the conditions. The list will be
        empty when no duplicates are found.
    """
    try:
        if not fields_to_match:
            return []

        # Build the query skeleton
        query: Dict[str, Any] = {
            "bool": {
                "must": [
                    {
                        "range": {
                            created_time_field: {
                                "gte": created_time_value - lookback_minutes * 60 * 1000,
                                "lte": created_time_value,
                            }
                        }
                    }
                ],
                "must_not": [
                    {"term": {id_field: id_value}},  # Exclude the current document
                ],
            }
        }

        atleast_one_non_empty_field = False

        # Add exact-match clauses for each field we want to match
        for field_name, field_value in fields_to_match.items():
            # Skip null/None values – we cannot match on them reliably.
            if field_value is not None:
                # Use the helper function to build appropriate query for regular or nested fields
                # Note: org_id and elastic_client are not available in this context, so we pass None
                field_query = await build_field_query(field_name, field_value)
                query["bool"]["must"].append(field_query)
            
            if field_value:
                # this also checks for empty strings, None, etc.
                atleast_one_non_empty_field = True

        if not atleast_one_non_empty_field:
            return []

        # Perform the search – we only need the ids
        response = await elastic_client.search(
            index=index,
            body={
                "size": 100,  # reasonable upper bound; we only need a few ids
                "query": query,
                "_source": False,
            },
        )

        hits = response.get("hits", {}).get("hits", [])
        duplicate_ids = [hit.get("_id") for hit in hits if hit.get("_id")]
        logger.info(
            f"Found {len(duplicate_ids)} potential duplicate document(s) in index {index} for {id_field} {id_value}"
        )
        return duplicate_ids

    except Exception as e:
        logger.error(
            f"Error searching for duplicate documents: {str(e)}, traceback: {traceback.format_exc()}"
        )
        return [] 
