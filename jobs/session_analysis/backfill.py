import asyncio
import traceback
from typing import Any, Dict, List

from shared.schemas import OpenAIMessage

from clients.giga_support import giga_support_client
from common.conversation_utils import conv_to_str
from common.enums import TicketMedium
from elastic.client import ElasticClient
from logger import GlobalLogger
from models import CustomField, CustomFieldResult
from session_analysis.prompts import SESSION_ANALYSIS_USER_PROMPT
from session_analysis.session_constants import BACKFILL_CHUNK_SIZE, BACKFILL_CONCURRENCY
from session_analysis.session_models import (
    BackfillCustomFieldRequest,
    BackfillCustomFieldResponse,
    FailedTicket,
    Medium,
)
from session_analysis.session_service import SessionAnalysisService


def merge_custom_fields_array(
    existing_fields: List[Dict[str, Any]],
    new_field: CustomFieldResult
) -> List[Dict[str, Any]]:
    """
    Merge a new custom field result into the existing custom_fields array.

    If a field with the same name exists, replace it. Otherwise, append.

    Args:
        existing_fields: Existing custom_fields array from ES document
        new_field: New CustomFieldResult to merge in

    Returns:
        Merged custom_fields array
    """
    # Convert new_field to dict for ES storage, excluding metadata fields
    new_field_dict = new_field.to_es_doc()

    # Find if field already exists
    field_index = None
    for i, field in enumerate(existing_fields):
        if field.get("name") == new_field.name:
            field_index = i
            break

    # Replace or append
    if field_index is not None:
        existing_fields[field_index] = new_field_dict
    else:
        existing_fields.append(new_field_dict)

    return existing_fields


def _should_add_from_value(val) -> bool:
    """Interpret extracted_value into a boolean for inclusion in ticket set."""
    if val is True:
        return True
    if isinstance(val, str):
        return val.strip().lower() == "true"
    if isinstance(val, dict):
        boolean_val = val.get("boolean_val")
        if boolean_val is True:
            return True
        if isinstance(boolean_val, str):
            return boolean_val.strip().lower() == "true"
    return False


async def update_ticket_set_from_batch_results(
    ticket_set_id: str,
    batch_results: List[Dict[str, Any]],
    org_id: str,
) -> None:
    """Update ticket set with tickets from results that evaluate to True.
    
    Args:
        ticket_set_id: The ticket set ID to update
        batch_results: List of result dictionaries from processing tickets (can be from one batch or all batches)
        org_id: Organization ID (required for jobs service calls)
        
    This function filters results for tickets that evaluated to True and
    adds them to the ticket set via the giga_support client.
    """
    ticket_ids_to_add: List[str] = []
    for result in batch_results:
        if result.get("status") != "processed" or "extracted_value" not in result:
            continue
        ticket_id = result.get("ticket_id")
        if not ticket_id:
            continue
        extracted_value = result.get("extracted_value")
        if _should_add_from_value(extracted_value):
            ticket_ids_to_add.append(ticket_id)
    
    if ticket_ids_to_add:
        try:
            GlobalLogger.info(
                f"Updating ticket set {ticket_set_id} with {len(ticket_ids_to_add)} tickets"
            )
            await giga_support_client.update_ticket_set(
                ticket_set_id=ticket_set_id,
                ticket_ids_to_add=ticket_ids_to_add,
                org_id=org_id,
            )
            GlobalLogger.info(
                f"Successfully updated ticket set {ticket_set_id} with {len(ticket_ids_to_add)} tickets"
            )
        except Exception as e:
            GlobalLogger.error(
                f"Failed to update ticket set {ticket_set_id}: {str(e)}\n{traceback.format_exc()}"
            )
            # Don't fail the entire backfill if ticket set update fails


async def process_single_ticket(
    doc: Dict[str, Any],
    custom_field: CustomField,
    overwrite: bool,
    index: str,
    medium: Medium,
    org_id: str,
    es_client: ElasticClient,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """
    Process a single ticket for custom field backfill.

    This extracts ONLY the target custom field without recomputing sentiment, summary, etc.

    Args:
        doc: ES document
        custom_field: CustomField definition to extract
        overwrite: Whether to overwrite existing values
        index: ES index name
        medium: Ticket medium (voice/chat/email)
        org_id: Organization ID
        es_client: ElasticClient instance
        dry_run: If True, skip ES update and return extracted value

    Returns:
        Dict with status, ticket_id, and optionally extracted_value (for dry_run)
    """
    ticket_id = doc.get("call_id") if medium == Medium.CALL else doc.get("conversation_id", doc.get("_id"))

    try:
        # Check if we should skip based on overwrite flag
        if not overwrite:
            existing_custom_fields = doc.get("session_analysis", {}).get("custom_fields", [])
            for existing_field in existing_custom_fields:
                if existing_field.get("name") == custom_field.name:
                    # Field already has a value and overwrite is False
                    has_value = any([
                        existing_field.get("string_val") is not None,
                        existing_field.get("number_val") is not None,
                        existing_field.get("boolean_val") is not None,
                        existing_field.get("json_val") is not None,
                    ])
                    if has_value:
                        return {"status": "skipped", "ticket_id": ticket_id, "reason": "existing_value"}

        # Check if document has messages
        messages = doc.get("messages", [])
        if not messages:
            return {"status": "skipped", "ticket_id": ticket_id, "reason": "no_messages"}

        # Build conversation string
        conversation_string = conv_to_str([OpenAIMessage(**msg) for msg in messages])

        # Create user message using the standard session analysis user prompt template
        user_msg = OpenAIMessage(role="user", content=SESSION_ANALYSIS_USER_PROMPT.format(conversation_string=conversation_string))

        # Extract the custom field using the session service's extraction logic
        field_result = await SessionAnalysisService._extract_premium_field(custom_field, user_msg)

        # For dry run, return extracted value without persisting
        if dry_run:
            GlobalLogger.info(f"Dry run: extracted custom field '{custom_field.name}' for ticket {ticket_id}")
            return {
                "status": "processed",
                "ticket_id": ticket_id,
                "extracted_value": field_result.to_es_doc()
            }

        # Normal mode: persist to Elasticsearch
        # Get existing custom_fields array
        existing_custom_fields = doc.get("session_analysis", {}).get("custom_fields", [])

        # Merge the new field result into the existing array
        updated_custom_fields = merge_custom_fields_array(existing_custom_fields, field_result)

        # Update only the custom_fields array in Elasticsearch
        update_body = {
            "doc": {
                "session_analysis": {
                    "custom_fields": updated_custom_fields
                }
            }
        }

        await es_client.client.update(
            index=doc["_index"],
            id=ticket_id,
            body=update_body
        )

        GlobalLogger.info(f"Successfully backfilled custom field '{custom_field.name}' for ticket {ticket_id}")
        return {"status": "processed", "ticket_id": ticket_id}

    except Exception as e:
        error_msg = f"Failed to process ticket {ticket_id}: {str(e)}"
        GlobalLogger.error(f"{error_msg}\nTraceback: {traceback.format_exc()}")
        return {"status": "failed", "ticket_id": ticket_id, "error": str(e)}


async def backfill_custom_field_for_tickets(
    request: BackfillCustomFieldRequest,
) -> BackfillCustomFieldResponse:
    """
    Modal function to backfill a custom field across multiple tickets.

    This function:
    1. Resolves the correct ES index based on medium and org_id
    2. Batches ticket IDs and fetches documents using mget
    3. Processes each document with bounded concurrency
    4. Extracts only the target custom field using SessionAnalysisService
    5. Merges the result into the existing custom_fields array
    6. Returns summary of processed/skipped/failed tickets

    Args:
        request: BackfillCustomFieldRequest with org_id, medium, ticket_ids, custom_field, overwrite

    Returns:
        BackfillCustomFieldResponse with lists of processed, skipped, failed IDs
    """
    GlobalLogger.info(
        f"Starting custom field backfill: org={request.org_id}, medium={request.ticket_medium}, "
        f"field={request.custom_field.name}, tickets={len(request.ticket_ids)}, overwrite={request.overwrite}"
    )

    try:
        # Email is not supported for custom field backfill
        if request.ticket_medium == "email":
            raise ValueError("Email medium is not supported for custom field backfill")
        
        # Convert ticket medium string to enums
        ticket_medium_enum = {"voice": TicketMedium.VOICE, "chat": TicketMedium.CHAT}[request.ticket_medium]
        medium = {"voice": Medium.CALL, "chat": Medium.CHAT}[request.ticket_medium]

        # Initialize ES client
        es_client = ElasticClient()

        # Resolve index alias
        index = es_client.get_read_index_by_ticket_medium(request.org_id, ticket_medium_enum)

        GlobalLogger.info(f"Using index: {index}")

        # Initialize result trackers
        processed: List[str] = []
        skipped: List[str] = []
        failed: List[FailedTicket] = []
        preview_results: List[Dict[str, Any]] = []  # For dry run

        # Process tickets in batches with bounded concurrency
        ticket_ids = request.ticket_ids
        total_tickets = len(ticket_ids)

        # Create semaphore for concurrency control
        semaphore = asyncio.Semaphore(BACKFILL_CONCURRENCY)

        async def process_with_semaphore(doc: Dict[str, Any]) -> Dict[str, Any]:
            """Process a single ticket with semaphore for concurrency control"""
            async with semaphore:
                return await process_single_ticket(
                    doc=doc,
                    custom_field=request.custom_field,
                    overwrite=request.overwrite,
                    index=index,
                    medium=medium,
                    org_id=request.org_id,
                    es_client=es_client,
                    dry_run=request.dry_run,
                )

        # Process in chunks
        for chunk_start in range(0, total_tickets, BACKFILL_CHUNK_SIZE):
            chunk_end = min(chunk_start + BACKFILL_CHUNK_SIZE, total_tickets)
            chunk_ids = ticket_ids[chunk_start:chunk_end]

            GlobalLogger.info(f"Processing chunk {chunk_start // BACKFILL_CHUNK_SIZE + 1}: tickets {chunk_start+1}-{chunk_end} of {total_tickets}")

            # Fetch documents using mget
            try:
                if request.id_to_index:
                    # Use explicit per-id index mapping provided by Django
                    docs_req = [{"_index": request.id_to_index[tid], "_id": tid}
                                for tid in chunk_ids if tid in request.id_to_index]
                    missing_map = [tid for tid in chunk_ids if tid not in (request.id_to_index or {})]
                    mget_response = await es_client.client.mget(body={"docs": docs_req})
                    docs = mget_response.get("docs", []) + [{"_id": m, "found": False} for m in missing_map]
                else:
                    # Simple single-index mget against the read alias
                    mget_response = await es_client.client.mget(index=index, body={"ids": chunk_ids})
                    docs = mget_response.get("docs", [])
            except Exception as e:
                GlobalLogger.error(f"Failed to fetch chunk via mget: {str(e)}\nTraceback: {traceback.format_exc()}")
                for ticket_id in chunk_ids:
                    failed.append(FailedTicket(id=ticket_id, error=f"Failed to fetch document: {str(e)}"))
                continue

            # Process all docs in this chunk with bounded concurrency
            tasks = []
            for doc_result in docs:
                if not doc_result.get("found"):
                    ticket_id = doc_result.get("_id", "unknown")
                    skipped.append(ticket_id)
                    GlobalLogger.warning(f"Document not found: {ticket_id}")
                    continue

                doc = doc_result["_source"]
                doc["_id"] = doc_result["_id"]
                doc["_index"] = doc_result["_index"]
                tasks.append(process_with_semaphore(doc))

            # Execute tasks with bounded concurrency
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # Aggregate results and collect batch results for callback
            batch_results: List[Dict[str, Any]] = []
            for result in results:
                if isinstance(result, Exception):
                    failed.append(FailedTicket(id="unknown", error=str(result)))
                elif result.get("status") == "processed":
                    processed.append(result["ticket_id"])
                    batch_results.append(result)
                    # For dry_run, collect extracted values
                    if request.dry_run and "extracted_value" in result:
                        preview_results.append({
                            "ticket_id": result["ticket_id"],
                            "extracted_value": result["extracted_value"],
                            "success": True
                        })
                elif result.get("status") == "skipped":
                    skipped.append(result["ticket_id"])
                elif result.get("status") == "failed":
                    failed.append(FailedTicket(id=result["ticket_id"], error=result.get("error", "Unknown error")))
                    # For dry_run, include failures in preview
                    if request.dry_run:
                        preview_results.append({
                            "ticket_id": result["ticket_id"],
                            "error": result.get("error", "Unknown error"),
                            "success": False
                        })
            
        # Build response
        if request.dry_run:
            # Update ticket set with all results that evaluate to True (if ticket_set_id provided)
            if request.ticket_set_id:
                # Collect all processed results for ticket set update
                all_processed_results = []
                for result in preview_results:
                    if result.get("success") and "extracted_value" in result:
                        all_processed_results.append({
                            "status": "processed",
                            "ticket_id": result.get("ticket_id"),
                            "extracted_value": result.get("extracted_value"),
                        })
                
                await update_ticket_set_from_batch_results(
                    ticket_set_id=request.ticket_set_id,
                    batch_results=all_processed_results,
                    org_id=request.org_id,
                )
            
            # Return preview format for dry_run
            GlobalLogger.info(
                f"Dry run completed: sampled={len(preview_results)}, "
                f"successful={len(processed)}, failed={len(failed)}"
            )
            return BackfillCustomFieldResponse(
                preview=preview_results,
                stats={
                    "sampled": len(preview_results),
                    "successful": len(processed),
                    "failed": len(failed),
                    "total_available": total_tickets
                }
            )
        else:
            # Return standard response for normal mode
            response = BackfillCustomFieldResponse(
                processed=processed,
                skipped=skipped,
                failed=failed,
            )

            GlobalLogger.info(
                f"Custom field backfill completed: processed={len(processed)}, "
                f"skipped={len(skipped)}, failed={len(failed)}"
            )

            return response

    except Exception as e:
        error_msg = f"Error in custom field backfill: {str(e)}"
        GlobalLogger.error(f"{error_msg}\nTraceback: {traceback.format_exc()}")
        # Return response with all tickets as failed
        return BackfillCustomFieldResponse(
            processed=[],
            skipped=[],
            failed=[FailedTicket(id=tid, error=error_msg) for tid in request.ticket_ids],
        )
