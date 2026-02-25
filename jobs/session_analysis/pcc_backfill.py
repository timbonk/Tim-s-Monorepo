"""
Post conversation code (PCC) backfill utilities.

This module provides functionality to re-execute post conversation code for historical
conversations where it previously failed or needs to be run with updated code.
"""

import asyncio
import time
import traceback
from typing import List, Optional

from clients.giga_support import giga_support_client
from common.code_executor import CodeExecutor
from common.enums import TicketMedium
from constants import EXTERNAL_DOC_FIELDS, READ_ALIAS_SUFFIX, ElasticIndexPrefix
from elastic.client import ElasticClient
from logger import GlobalLogger
from session_analysis.billing.constants import (
    CUSTOM_BILLING_PRICING,
    CUSTOM_BILLING_SKU_ENUMS,
)
from session_analysis.session_models import (
    BackfillPCCRequest,
    BackfillPCCResponse,
    ConversationExecutionResult,
    ToolLogs,
)

# Batch size for scroll queries and bulk updates
BATCH_SIZE = 200


async def backfill_post_conversation_code(
    request: BackfillPCCRequest,
) -> BackfillPCCResponse:
    """
    Backfill post conversation code for historical conversations.

    This Modal function queries Elasticsearch for conversations matching the provided filters,
    executes the post conversation code for each conversation, and returns a summary of results.
    """
    start_time = time.time()

    try:
        GlobalLogger.set_context(
            org_id=request.org_id,
            job_type="backfill_pcc",
            medium=request.medium.value,
        )
        GlobalLogger.info(f"Starting PCC backfill for org {request.org_id}")

        # Construct the index name from org_id and medium
        # Use read alias for querying, concrete index from hits for updates
        if request.medium == TicketMedium.VOICE:
            index = (
                f"{ElasticIndexPrefix.VOICE_TICKETS}{request.org_id}{READ_ALIAS_SUFFIX}"
            )
        elif request.medium == TicketMedium.CHAT:
            index = (
                f"{ElasticIndexPrefix.CHAT_TICKETS}{request.org_id}{READ_ALIAS_SUFFIX}"
            )
        else:
            raise ValueError(f"Unsupported medium: {request.medium}")

        GlobalLogger.info(f"Using index: {index}")

        # Fetch post conversation code if not provided
        post_conversation_code = request.post_conversation_code
        if not post_conversation_code:
            if not request.agent_id:
                raise ValueError(
                    "Either post_conversation_code or agent_id must be provided"
                )

            GlobalLogger.info(
                f"Fetching post conversation code for agent {request.agent_id}"
            )
            agent_config = await giga_support_client.get_agent_config(
                agent_id=request.agent_id, org_id=request.org_id
            )
            post_conversation_code = agent_config.get("post_conversation_code")

            if not post_conversation_code:
                raise ValueError(
                    f"No post conversation code found for agent {request.agent_id}"
                )

        # Validate PCC is not empty or whitespace
        if not post_conversation_code or not post_conversation_code.strip():
            raise ValueError(
                "Post conversation code is empty or contains only whitespace"
            )

        GlobalLogger.info("Post conversation code retrieved and validated successfully")

        # Query Elasticsearch for conversations
        es_client = ElasticClient()
        try:
            conversations = await _query_conversations(es_client, index, request)

            GlobalLogger.info(f"Found {len(conversations)} conversations to process")

            if request.dry_run:
                GlobalLogger.info(
                    "DRY RUN: Would process the following conversations: "
                    f"{[c['_id'] for c in conversations[:10]]}..."
                )
                execution_time_ms = (time.time() - start_time) * 1000
                return BackfillPCCResponse(
                    total_conversations=len(conversations),
                    processed=0,
                    succeeded=0,
                    failed=0,
                    results=[],
                    failed_conversation_ids=[],
                    execution_time_ms=execution_time_ms,
                    dry_run=True,
                    index_used=index,
                )

            # Process conversations with rate limiting
            results = await _process_conversations_with_rate_limit(
                conversations=conversations,
                post_conversation_code=post_conversation_code,
                index=index,
                rate_limit=request.rate_limit,
                update_elastic=request.update_elastic,
                es_client=es_client,
                org_id=request.org_id,
            )

            # Calculate summary statistics
            succeeded = sum(1 for r in results if r.success)
            failed = len(results) - succeeded
            failed_conversation_ids = [
                r.conversation_id for r in results if not r.success
            ]

            execution_time_ms = (time.time() - start_time) * 1000

            GlobalLogger.info(
                f"Backfill complete: {succeeded}/{len(results)} succeeded, {failed} failed"
            )

            return BackfillPCCResponse(
                total_conversations=len(conversations),
                processed=len(results),
                succeeded=succeeded,
                failed=failed,
                results=results,
                failed_conversation_ids=failed_conversation_ids,
                execution_time_ms=execution_time_ms,
                dry_run=False,
                index_used=index,
            )
        finally:
            await es_client.client.close()

    except Exception as e:
        error_msg = f"Error in backfill PCC job: {str(e)}"
        GlobalLogger.error(f"{error_msg}\nTraceback: {traceback.format_exc()}")
        execution_time_ms = (time.time() - start_time) * 1000
        return BackfillPCCResponse(
            total_conversations=0,
            processed=0,
            succeeded=0,
            failed=0,
            results=[],
            failed_conversation_ids=[],
            execution_time_ms=execution_time_ms,
            dry_run=request.dry_run,
            index_used=index if "index" in locals() else "unknown",
        )


async def _query_conversations(
    es_client: ElasticClient, index: str, request: BackfillPCCRequest
) -> List[dict]:
    """
    Query Elasticsearch for conversations matching the filters using scroll API.
    Returns full documents (not just IDs) to avoid re-fetching.
    Uses scroll API with batch size of BATCH_SIZE and respects max_conversations limit.
    """
    must_filters = [
        {"range": {"created_at": {"gte": request.start_date, "lte": request.end_date}}}
    ]
    must_not_filters = []

    # Add agent filters
    if request.agent_id:
        must_filters.append({"term": {"agent_id": request.agent_id}})

    if request.agent_template_id:
        must_filters.append({"term": {"agent_template_id": request.agent_template_id}})

    # Filter by failed post conversation code in api_metrics if requested
    # Only include conversations that have at least one failure and no success
    if request.only_failed:
        must_filters.append(
            {
                "nested": {
                    "path": "api_metrics",
                    "query": {
                        "bool": {
                            "must": [
                                {
                                    "term": {
                                        "api_metrics.name": "post_conversation_code"
                                    }
                                },
                                {"term": {"api_metrics.status": "failure"}},
                            ]
                        }
                    },
                }
            }
        )
        # Exclude conversations that have any successful post_conversation_code execution
        must_not_filters.append(
            {
                "nested": {
                    "path": "api_metrics",
                    "query": {
                        "bool": {
                            "must": [
                                {
                                    "term": {
                                        "api_metrics.name": "post_conversation_code"
                                    }
                                },
                                {"term": {"api_metrics.status": "success"}},
                            ]
                        }
                    },
                }
            }
        )

    query = {
        "query": {"bool": {"must": must_filters, "must_not": must_not_filters}},
        "size": BATCH_SIZE,  # Batch size for scroll
        "_source": EXTERNAL_DOC_FIELDS,  # Only fetch external fields
    }

    GlobalLogger.info(f"Executing ES scroll query: {query}")

    # Initial search with scroll
    response = await es_client.client.search(index=index, body=query, scroll="5m")
    scroll_id = response["_scroll_id"]
    all_hits = response["hits"]["hits"]

    GlobalLogger.info(f"Fetched batch 1: {len(all_hits)} conversations")

    batch_num = 1
    try:
        # Continue scrolling until no more results or max_conversations reached
        while (
            len(response["hits"]["hits"]) > 0
            and len(all_hits) < request.max_conversations
        ):
            response = await es_client.client.scroll(scroll_id=scroll_id, scroll="5m")
            hits = response["hits"]["hits"]

            if not hits:
                break

            batch_num += 1
            all_hits.extend(hits)
            GlobalLogger.info(
                f"Fetched batch {batch_num}: {len(hits)} conversations (total: {len(all_hits)})"
            )

        # Trim to max_conversations if exceeded
        if len(all_hits) > request.max_conversations:
            GlobalLogger.warning(
                f"Found {len(all_hits)} conversations but limiting to max_conversations={request.max_conversations}"
            )
            all_hits = all_hits[: request.max_conversations]

    finally:
        # Always clear scroll context
        try:
            await es_client.client.clear_scroll(scroll_id=scroll_id)
            GlobalLogger.info("Scroll context cleared")
        except Exception as e:
            GlobalLogger.error(f"Failed to clear scroll context: {e}")

    return all_hits


async def _process_conversations_with_rate_limit(
    conversations: List[dict],
    post_conversation_code: str,
    index: str,
    rate_limit: int,
    update_elastic: bool,
    es_client: ElasticClient,
    org_id: Optional[str] = None,
) -> List[ConversationExecutionResult]:
    """
    Process conversations with concurrent rate limiting.
    """
    semaphore = asyncio.Semaphore(rate_limit)

    async def process_with_semaphore(conversation: dict):
        async with semaphore:
            return await _execute_pcc_for_conversation(
                conversation_doc=conversation,
                post_conversation_code=post_conversation_code,
                index=index,
                update_elastic=update_elastic,
                es_client=es_client,
                org_id=org_id,
            )

    # Process all conversations concurrently with rate limiting
    results = await asyncio.gather(
        *[process_with_semaphore(conv) for conv in conversations],
        return_exceptions=True,
    )

    # Handle exceptions in results and collect update data
    processed_results = []
    updates_to_apply = []

    for i, result in enumerate(results):
        if isinstance(result, Exception):
            GlobalLogger.error(
                f"Exception processing conversation {conversations[i]['_id']}: {result}"
            )
            processed_results.append(
                ConversationExecutionResult(
                    conversation_id=conversations[i]["_id"],
                    success=False,
                    duration_ms=0,
                    error=str(result),
                    logs=[],
                )
            )
        else:
            execution_result, update_data = result
            processed_results.append(execution_result)
            if update_data:
                updates_to_apply.append(update_data)

    # Apply bulk updates if there are any
    if updates_to_apply:
        await _bulk_update_elastic(es_client, updates_to_apply)

    return processed_results


async def _execute_pcc_for_conversation(
    conversation_doc: dict,
    post_conversation_code: str,
    index: str,
    update_elastic: bool,
    es_client: ElasticClient,
    org_id: Optional[str] = None,
) -> tuple[ConversationExecutionResult, Optional[dict]]:
    """
    Execute post conversation code for a single conversation.

    Args:
        conversation_doc: Full ES document including _id, _index, and _source
        post_conversation_code: The PCC to execute
        index: ES index alias (unused, kept for compatibility)
        update_elastic: Whether to collect ES update data
        es_client: Shared ElasticClient instance
        org_id: Organization ID for custom billing lookup

    Returns:
        Tuple of (execution_result, update_data_or_none)
        update_data contains: concrete_index, conversation_id, tool_log, api_metric
    """
    start_time = time.time()

    conversation_id = conversation_doc["_id"]
    concrete_index = conversation_doc["_index"]  # Get actual index behind alias
    call_data = conversation_doc["_source"]

    try:
        GlobalLogger.info(f"Processing conversation {conversation_id}")

        # Add billing_cost_usd to call_data based on billing_sku
        billing_sku = call_data.get("billing_sku")
        if billing_sku and org_id in CUSTOM_BILLING_PRICING:
            try:
                pricing = CUSTOM_BILLING_PRICING[org_id]
                sku_enum = CUSTOM_BILLING_SKU_ENUMS.get(org_id)
                
                if sku_enum:
                    sku_enum_value = sku_enum(billing_sku)
                    billing_cost_usd = float(pricing.get(sku_enum_value, 0))
                    call_data["billing_cost_usd"] = billing_cost_usd
            except Exception as e:
                GlobalLogger.warning(f"Error adding billing_cost_usd to call_data: {e}")
                pass  # Skip if invalid SKU or pricing not found

        # Extract session_analysis for convenience variables
        session_analysis = call_data.get("session_analysis", {})

        # Create variables for code execution (mock events as empty)
        # Match session_analysis.py structure with separate top-level variables
        variables = {
            "events": [],  # Mock as empty list
            "call_data": call_data,
            "analysis": session_analysis,  # Full session_analysis object
            "resolution_result": {
                "resolution_status": session_analysis.get("resolution_status"),
                "resolution_reasoning": session_analysis.get(
                    "resolution_reasoning", []
                ),
            }
            if session_analysis
            else None,
            "tags": session_analysis.get("tags", []),  # Already list of strings in ES
            "custom_fields": session_analysis.get(
                "custom_fields", []
            ),  # Already processed dicts in ES
        }

        # Execute post conversation code using CodeExecutor
        executor = CodeExecutor(post_conversation_code, variables)
        result, success = await executor.execute()

        duration_ms = (time.time() - start_time) * 1000

        logs = result.get("logs", [])

        GlobalLogger.info(
            f"Conversation {conversation_id} processed: success={success}, duration={duration_ms:.2f}ms"
        )

        # Prepare update data if requested
        update_data = None
        if update_elastic:
            # Create ToolLogs entry
            tool_log = ToolLogs(
                name="post_conversation_code",
                duration_ms=duration_ms,
                logs=logs,
                timestamp=int(time.time() * 1000),
                success=success,
                output=str(result) if result is not None else "",
            )

            # Create api_metrics entry
            api_metric = {
                "name": "post_conversation_code",
                "duration_ms": duration_ms,
                "args": "{}",
                "status": "success" if success else "failure",
            }

            update_data = {
                "concrete_index": concrete_index,
                "conversation_id": conversation_id,
                "tool_log": tool_log,
                "api_metric": api_metric,
            }

        execution_result = ConversationExecutionResult(
            conversation_id=conversation_id,
            success=success,
            duration_ms=duration_ms,
            error=None if success else result.get("error"),
            logs=logs,
        )

        return execution_result, update_data

    except Exception as e:
        duration_ms = (time.time() - start_time) * 1000
        error_msg = f"Error executing PCC for {conversation_id}: {str(e)}"
        GlobalLogger.error(f"{error_msg}\nTraceback: {traceback.format_exc()}")

        execution_result = ConversationExecutionResult(
            conversation_id=conversation_id,
            success=False,
            duration_ms=duration_ms,
            error=str(e),
            logs=[],
        )

        return execution_result, None


async def _bulk_update_elastic(es_client: ElasticClient, updates: List[dict]) -> None:
    """
    Bulk update Elasticsearch documents with PCC execution results.
    Processes updates in batches of BATCH_SIZE to avoid overwhelming ES.

    Args:
        es_client: Shared ElasticClient instance
        updates: List of update_data dicts containing:
            - concrete_index: The concrete ES index to update
            - conversation_id: The document ID
            - tool_log: ToolLogs object to append
            - api_metric: api_metric dict to append
    """
    if not updates:
        return

    total_updates = len(updates)
    GlobalLogger.info(
        f"Preparing bulk update for {total_updates} conversations in batches of {BATCH_SIZE}"
    )

    try:
        # Process updates in batches
        for batch_start in range(0, total_updates, BATCH_SIZE):
            batch_end = min(batch_start + BATCH_SIZE, total_updates)
            batch = updates[batch_start:batch_end]

            GlobalLogger.info(
                f"Processing batch {batch_start // BATCH_SIZE + 1}: conversations {batch_start + 1}-{batch_end}"
            )

            # Group updates by concrete index for efficient batch processing
            updates_by_index = {}
            for update in batch:
                index = update["concrete_index"]
                if index not in updates_by_index:
                    updates_by_index[index] = []
                updates_by_index[index].append(update)

            # Fetch existing documents to get current tool_logs_v2 and api_metrics
            all_docs = {}
            for index, index_updates in updates_by_index.items():
                conv_ids = [u["conversation_id"] for u in index_updates]

                # Fetch documents using mget
                response = await es_client.client.mget(
                    index=index,
                    body={"ids": conv_ids},
                    _source=["tool_logs_v2", "api_metrics"],
                )

                for doc in response.get("docs", []):
                    if doc.get("found"):
                        all_docs[doc["_id"]] = {
                            "index": doc["_index"],
                            "tool_logs_v2": doc["_source"].get("tool_logs_v2", []),
                            "api_metrics": doc["_source"].get("api_metrics", []),
                        }

            # Build bulk update operations
            bulk_body = []
            for update in batch:
                conversation_id = update["conversation_id"]
                concrete_index = update["concrete_index"]

                # Get existing data or use empty lists
                existing = all_docs.get(
                    conversation_id, {"tool_logs_v2": [], "api_metrics": []}
                )

                # Append new entries (keep full history)
                updated_tool_logs = existing["tool_logs_v2"] + [
                    update["tool_log"].dict()
                ]
                updated_api_metrics = existing["api_metrics"] + [update["api_metric"]]

                # Add bulk update operation
                bulk_body.append(
                    {"update": {"_index": concrete_index, "_id": conversation_id}}
                )
                bulk_body.append(
                    {
                        "doc": {
                            "tool_logs_v2": updated_tool_logs,
                            "api_metrics": updated_api_metrics,
                        }
                    }
                )

            # Execute bulk update for this batch
            if bulk_body:
                response = await es_client.client.bulk(body=bulk_body)

                # Check for errors
                if response.get("errors"):
                    error_count = sum(
                        1
                        for item in response["items"]
                        if "error" in item.get("update", {})
                    )
                    GlobalLogger.error(
                        f"Batch {batch_start // BATCH_SIZE + 1} had {error_count} errors"
                    )
                    for item in response["items"]:
                        if "error" in item.get("update", {}):
                            GlobalLogger.error(
                                f"Update error: {item['update']['error']}"
                            )
                else:
                    GlobalLogger.info(
                        f"Successfully updated batch {batch_start // BATCH_SIZE + 1}: {len(batch)} conversations"
                    )

        GlobalLogger.info(
            f"Completed bulk update for all {total_updates} conversations"
        )

    except Exception as e:
        GlobalLogger.error(
            f"Failed to bulk update Elasticsearch: {e}\nTraceback: {traceback.format_exc()}"
        )
