import asyncio
import time
import traceback
from typing import Any, Dict

from shared.schemas import OpenAIMessage

from common.conversation_utils import conv_to_str
from constants import READ_ALIAS_SUFFIX, ElasticIndexPrefix
from elastic.client import ElasticClient
from elastic.scroll_utils import fetch_documents_with_scroll
from logger import GlobalLogger
from session_analysis.session_models import (
    ChatStatus,
    Medium,
    SessionAnalysisBackfillResponse,
    SessionAnalysisBackfillResult,
    SessionAnalysisRequest,
)
from session_analysis.session_service import SessionAnalysisService

# Shared ElasticClient instance for reuse across parallel operations
_shared_elastic_client = None


async def get_shared_elastic_client() -> ElasticClient:
    """Get or create a shared ElasticClient instance."""
    global _shared_elastic_client
    if _shared_elastic_client is None:
        _shared_elastic_client = ElasticClient()
    return _shared_elastic_client


# =============================================================================
# Unified Processor (handles both voice and chat)
# =============================================================================

async def process_session_analysis_for_doc(
    doc: Dict[str, Any],
    medium: Medium
) -> SessionAnalysisBackfillResult:
    """Process session analysis for a single document (voice or chat).
    
    Args:
        doc: Document from Elasticsearch with _index and _id
        medium: Medium.CALL or Medium.CHAT
        
    Returns:
        SessionAnalysisBackfillResult with processing result
    """
    # Initialize defaults before try block to avoid NameError in except handler if we throw before assignment
    conversation_id = "unknown"
    org_id = "unknown"
    index = "unknown"
    
    try:
        index = doc['_index']
        
        # Extract conversation_id and org_id based on medium
        if medium == Medium.CALL:
            conversation_id = doc.get('call_id', doc.get('_id', 'unknown'))
            # Extract org_id from voice index: calls_{org_id}_read or calls_{org_id}-000001
            org_id = index.replace(ElasticIndexPrefix.VOICE_TICKETS.value, "").replace(READ_ALIAS_SUFFIX, "")[:36]
        else:  # CHAT
            conversation_id = doc.get('conversation_id', doc.get('_id', 'unknown'))
            # Extract org_id from chat index: chat_tickets_{org_id}
            org_id = index.replace(ElasticIndexPrefix.CHAT_TICKETS.value, "")[:36]
        
        # Skip if no messages
        if not doc.get('messages'):
            return SessionAnalysisBackfillResult(
                conversation_id=conversation_id,
                org_id=org_id,
                index=index,
                status="skipped",
                reason="No messages found"
            )
        
        # Prepare agent_config
        agent_config = doc.get('agent_config', {})
        
        # Extract variable_store from last message
        variable_store = None
        for msg in reversed(doc.get('messages', [])):
            if msg.get('variable_store'):
                variable_store = msg['variable_store']
                break
        
        # Save updated_at before session analysis (it will be modified by the service)
        original_updated_at = doc.get('updated_at')
        
        # Build SessionAnalysisRequest with nested config (include org_id in config)
        agent_config_with_org = {**agent_config, "org_id": org_id}
        
        request = SessionAnalysisRequest(
            id=conversation_id,
            conversation_string=conv_to_str([OpenAIMessage(**msg) for msg in doc['messages']]),
            medium=medium,
            es_index=index,
            config=agent_config_with_org,  # Nested config block (includes recording_config with redact_pii)
            call_status=doc.get('status') if medium == Medium.CALL else None,
            chat_status=ChatStatus.USER_ENDED if medium == Medium.CHAT else None,
            tool_logs=doc.get('tool_logs_v2', []),
            end_user_id=doc.get('from_number'),
            variable_store=variable_store,
        )
        
        # Run session analysis
        await SessionAnalysisService.run(request)
        
        # For CHAT only: update status, finished_at, duration_seconds
        # SessionAnalysisService does NOT update these fields
        # Use the original updated_at as finished_at (when user actually stopped responding)
        if medium == Medium.CHAT:
            es_client = await get_shared_elastic_client()
            finished_at = original_updated_at
            created_at = doc.get('created_at')
            duration_seconds = (finished_at - created_at) / 1000
            
            await es_client.update_doc(
                index=index,
                id=conversation_id,
                doc={
                    "status": "user_ended",
                    "finished_at": finished_at,
                    "duration_seconds": duration_seconds
                }
            )
            GlobalLogger.info(f"Updated chat session status to user_ended: {conversation_id}")
        
        GlobalLogger.info(f"Successfully processed session analysis for {medium.value} {conversation_id}")
        return SessionAnalysisBackfillResult(
            conversation_id=conversation_id,
            org_id=org_id,
            index=index,
            status="success"
        )
    
    except Exception as e:
        error_msg = f"Failed to process {medium.value} {conversation_id}: {str(e)}"
        GlobalLogger.error(f"{error_msg}\nTraceback: {traceback.format_exc()}")
        return SessionAnalysisBackfillResult(
            conversation_id=conversation_id,
            org_id=org_id,
            index=index,
            status="failed",
            error=str(e)
        )


# =============================================================================
# Main Runner (simple params, no request model dependency)
# =============================================================================

async def run_backfill(
    index: str,
    query: dict,
    medium: Medium,
    max_docs: int = 1000
) -> SessionAnalysisBackfillResponse:
    """Execute session analysis backfill for documents matching the query.
    
    Args:
        index: Elasticsearch index pattern
        query: Elasticsearch query dict
        medium: Medium.CALL or Medium.CHAT
        max_docs: Maximum documents to process
        
    Returns:
        SessionAnalysisBackfillResponse with summary
    """
    start_time = time.time()
    
    try:
        GlobalLogger.info(f"Starting {medium.value} session analysis backfill with index: {index}")
        
        # Get shared Elasticsearch client
        es_client = await get_shared_elastic_client()
        
        try:
            # Step 1: Fetch documents
            docs_to_process = await fetch_documents_with_scroll(
                es_client=es_client,
                index=index,
                query=query,
                max_docs=max_docs
            )
            
            if not docs_to_process:
                GlobalLogger.info(f"No {medium.value} documents found for backfill")
                execution_time_ms = (time.time() - start_time) * 1000
                return SessionAnalysisBackfillResponse(
                    status="success",
                    summary={
                        "total_conversations_found": 0,
                        "total_processed": 0,
                        "total_failed": 0,
                    },
                    failed_conversations=[],
                    execution_time_ms=execution_time_ms,
                    index_used=index
                )
            
            # Step 2: Process each document in batches
            batch_size = 10
            total_batches = (len(docs_to_process) + batch_size - 1) // batch_size
            GlobalLogger.info(f"Processing {len(docs_to_process)} {medium.value} documents in {total_batches} batches")
            
            all_results = []
            for batch_num in range(total_batches):
                start_idx = batch_num * batch_size
                end_idx = min(start_idx + batch_size, len(docs_to_process))
                batch = docs_to_process[start_idx:end_idx]
                
                GlobalLogger.info(f"Processing batch {batch_num + 1}/{total_batches} ({len(batch)} documents)")
                
                # Create tasks for this batch
                tasks = [process_session_analysis_for_doc(doc, medium) for doc in batch]
                
                # Execute batch in parallel
                batch_results = await asyncio.gather(*tasks, return_exceptions=True)
                all_results.extend(batch_results)
                
                GlobalLogger.info(f"Completed batch {batch_num + 1}/{total_batches}")
            
            # Step 3: Process results
            total_processed = 0
            total_failed = 0
            failed_conversations = []
            
            for i, result in enumerate(all_results):
                if isinstance(result, Exception):
                    error_msg = f"Exception processing document {i}: {str(result)}"
                    GlobalLogger.error(f"{error_msg}\nTraceback: {traceback.format_exc()}")
                    total_failed += 1
                    failed_conversations.append(
                        SessionAnalysisBackfillResult(
                            conversation_id=f"unknown_{i}",
                            org_id="unknown",
                            index="unknown",
                            status="failed",
                            error=str(result)
                        )
                    )
                elif isinstance(result, SessionAnalysisBackfillResult):
                    if result.status == "success":
                        total_processed += 1
                    elif result.status == "failed":
                        total_failed += 1
                        failed_conversations.append(result)
                    # Skip documents with no messages (status == "skipped")
            
            # Log summary
            execution_time_ms = (time.time() - start_time) * 1000
            GlobalLogger.info(f"{medium.value} session analysis backfill completed:")
            GlobalLogger.info(f"  - Total documents found: {len(docs_to_process)}")
            GlobalLogger.info(f"  - Successfully processed: {total_processed}")
            GlobalLogger.info(f"  - Total failed: {total_failed}")
            GlobalLogger.info(f"  - Execution time: {execution_time_ms:.2f}ms")
            
            return SessionAnalysisBackfillResponse(
                status="success",
                summary={
                    "total_conversations_found": len(docs_to_process),
                    "total_processed": total_processed,
                    "total_failed": total_failed,
                },
                failed_conversations=failed_conversations,
                execution_time_ms=execution_time_ms,
                index_used=index
            )
        
        finally:
            await es_client.client.close()
    
    except Exception as e:
        error_msg = f"Error in {medium.value} session analysis backfill: {str(e)}"
        GlobalLogger.error(f"{error_msg}\nTraceback: {traceback.format_exc()}")
        execution_time_ms = (time.time() - start_time) * 1000
        return SessionAnalysisBackfillResponse(
            status="error",
            summary={},
            failed_conversations=[],
            execution_time_ms=execution_time_ms,
            index_used=index,
            message=error_msg
        )