import json
import traceback
from typing import Any, Dict, List

from common.enums import TicketMedium
from elastic.client import ElasticClient
from logger import GlobalLogger

from .models import HumanTranscriptRecord, IngestionResult

BATCH_SIZE = 500


async def ingest_human_transcripts(
    org_id: str, records_json: List[Any]
) -> IngestionResult:
    """Update ES human_transcript fields for provided records.

    Mirrors Django semantics: update by `_id` when provided, else resolve by
    `external_conversation_id` and update. No upserts.
    """
    result = IngestionResult()
    failed_line_nums: set[int] = set()
    client = ElasticClient()

    try:
        # Accept either pre-parsed dicts or raw NDJSON lines.
        # If strings are provided, parse here so parse errors get proper line numbers.
        records: List[Dict] = []
        if records_json and isinstance(records_json[0], str):
            raw_lines = [str(x) for x in records_json]
            result.total = len(raw_lines)
            GlobalLogger.info(
                f"[ingest_human_transcripts] org={org_id} total_lines={result.total}"
            )

            parsed_with_line: List[tuple[int, Dict]] = []
            for idx, line in enumerate(raw_lines, start=1):
                try:
                    data = json.loads(line)
                    parsed_with_line.append((idx, data))
                except Exception as e:
                    msg = f"Line {idx}: JSON parse error - {str(e)}"
                    GlobalLogger.warning(msg)
                    failed_line_nums.add(idx)
                    result.add_error(msg)
        else:
            result.total = len(records_json)
            GlobalLogger.info(
                f"[ingest_human_transcripts] org={org_id} total_items={result.total}"
            )
            parsed_with_line = list(enumerate(records_json, start=1))

        # Validate all successfully parsed records
        for idx, data in parsed_with_line:
            try:
                rec = HumanTranscriptRecord(**data)
                records.append(
                    {
                        "ticket_medium": rec.ticket_medium,
                        "id": rec.id,
                        "external_conversation_id": rec.external_conversation_id,
                        "human_transcript": rec.human_transcript,
                        "line_num": idx,
                    }
                )
            except Exception as e:
                msg = f"Line {idx}: {str(e)}"
                GlobalLogger.warning(msg)
                failed_line_nums.add(idx)
                result.add_error(msg)

        # Group by index
        updates_by_index: Dict[str, Dict[str, Any]] = {}
        for r in records:
            medium = TicketMedium(r["ticket_medium"])  # ensure enum
            # Writes: write alias; reads later will use read alias
            index = client.get_index_by_ticket_medium(org_id, medium)
            bucket = updates_by_index.setdefault(
                index, {"records": [], "medium": medium}
            )
            bucket["records"].append(r)

        # Process per index in chunks
        for index, payload in updates_by_index.items():
            index_records = payload["records"]
            medium = payload["medium"]
            read_index = client.get_read_index_by_ticket_medium(org_id, medium)

            for i in range(0, len(index_records), BATCH_SIZE):
                chunk = index_records[i : i + BATCH_SIZE]
                try:
                    # Build bulk ops
                    operations: List[Dict] = []

                    # Direct `_id` updates: resolve concrete index via read alias first
                    id_records = [r for r in chunk if r["id"]]
                    if id_records:
                        try:
                            ids = list({r["id"] for r in id_records})
                            search_resp = await client.client.search(
                                index=read_index,
                                body={
                                    "query": {"ids": {"values": ids}},
                                    "_source": False,
                                    "size": len(ids),
                                },
                            )
                            hits = search_resp.get("hits", {}).get("hits", [])
                            id_to_index = {h.get("_id"): h.get("_index") for h in hits}
                            for r in id_records:
                                target_index = id_to_index.get(r["id"]) or index
                                operations.append({"update": {"_index": target_index, "_id": r["id"]}})
                                operations.append(
                                    {
                                        "doc": {"human_transcript": r["human_transcript"]},
                                        "doc_as_upsert": False,
                                    }
                                )
                        except Exception as e:
                            GlobalLogger.error(f"Failed resolving ids in read alias: {e}")

                    # external_conversation_id path
                    ext_id_records = [
                        r
                        for r in chunk
                        if r["external_conversation_id"] and not r["id"]
                    ]
                    if ext_id_records:
                        unique_ext_ids = list(
                            {r["external_conversation_id"] for r in ext_id_records}
                        )
                        search_body = {
                            "query": {"terms": {"external_conversation_id": unique_ext_ids}},
                            "_source": ["external_conversation_id"],
                            "size": len(unique_ext_ids),
                        }
                        try:
                            search_resp = await client.client.search(
                                index=read_index, body=search_body
                            )
                        except Exception as e:
                            err = f"Search failed in {index}: {str(e)}"
                            GlobalLogger.error(err)
                            for r in ext_id_records:
                                if r["line_num"] not in failed_line_nums:
                                    failed_line_nums.add(r["line_num"])
                                    result.add_error(f"Line {r['line_num']}: {err}")
                            search_resp = {"hits": {"hits": []}}

                        hits = search_resp.get("hits", {}).get("hits", [])
                        ext_to_id: Dict[str, str] = {}
                        for h in hits:
                            src = h.get("_source", {})
                            ext_val = src.get("external_conversation_id")
                            if ext_val and ext_val not in ext_to_id:
                                ext_to_id[ext_val] = h.get("_id")

                        for r in ext_id_records:
                            ext_val = r["external_conversation_id"]
                            doc_id = ext_to_id.get(ext_val)
                            if doc_id:
                                # Use concrete index where the hit was found if available
                                hit_index = None
                                for h in hits:
                                    if h.get("_id") == doc_id:
                                        hit_index = h.get("_index")
                                        break
                                operations.append({"update": {"_index": hit_index or index, "_id": doc_id}})
                                operations.append(
                                    {
                                        "doc": {
                                            "human_transcript": r["human_transcript"]
                                        },
                                        "doc_as_upsert": False,
                                    }
                                )
                            else:
                                msg = f"Line {r['line_num']}: No document found for external_conversation_id '{ext_val}'"
                                GlobalLogger.warning(msg)
                                if r["line_num"] not in failed_line_nums:
                                    failed_line_nums.add(r["line_num"])
                                    result.add_error(msg)

                    if not operations:
                        continue

                    response = await client.client.bulk(
                        operations=operations, refresh=False
                    )
                    for item in response.get("items", []):
                        upd = item.get("update")
                        if not upd:
                            continue
                        status = upd.get("status")
                        if status in (200, 201):
                            result.updated += 1
                        else:
                            detail = upd.get("error", {})
                            msg = f"Update failed for {upd.get('_id')}: {detail.get('type')} - {detail.get('reason')}"
                            GlobalLogger.warning(msg)
                            result.add_error(msg)

                except Exception as e:
                    msg = f"Error updating index {index}: {str(e)}"
                    GlobalLogger.error(f"{msg}, traceback: {traceback.format_exc()}")
                    for r in chunk:
                        if r["line_num"] not in failed_line_nums:
                            failed_line_nums.add(r["line_num"])
                            result.add_error(msg)

        GlobalLogger.info(
            f"[ingest_human_transcripts] done: updated={result.updated} failed={result.failed}"
        )
        return result

    except Exception as e:
        GlobalLogger.error(
            f"Fatal error in ingest_human_transcripts: {str(e)}",
            extra={"trace": traceback.format_exc()},
        )
        result.add_error(f"Fatal error: {str(e)}")
        result.failed = result.total
        return result
