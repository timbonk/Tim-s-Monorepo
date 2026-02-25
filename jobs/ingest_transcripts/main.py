import asyncio
from typing import Dict

import modal

from logger import GlobalLogger
from utils.conditional_modal import conditional_modal
from utils.modal_image import create_base_jobs_image

from .gdrive_utils import get_file_metadata, list_folder_file_ids
from .ingestion_utils import transcribe_drive_file_ids_and_ingest
from .models import GDriveIngestionRequest, IngestionJobRequest, IngestionResult
from .service import ingest_human_transcripts as _ingest_service

app = modal.App("ingest-transcripts")

image = create_base_jobs_image()


@conditional_modal(
    app=app,
    image=image,
    secrets=[modal.Secret.from_name("aws-env-secrets")],
    timeout=600,
)
async def ingest_human_transcripts(request: IngestionJobRequest) -> Dict:
    lines = [line for line in request.ndjson.split("\n") if line.strip()]
    GlobalLogger.info(
        f"[ingest_human_transcripts_job] org={request.org_id} received_lines={len(lines)}"
    )
    # Pass raw lines so the service can report parse/validation errors with true line numbers
    result = await _ingest_service(request.org_id, lines)
    return result.model_dump()


@conditional_modal(
    app=app,
    image=image,
    secrets=[modal.Secret.from_name("aws-env-secrets")],
    timeout=6000,
)
async def ingest_recordings(request: GDriveIngestionRequest) -> Dict:
    """Transcribe Drive recordings and ingest transcripts into ES.

    - Logs cap, discovered count, and first five names.
    - Transcribes via Speechmatics and updates ES using the existing ingestion.
    Returns a compact summary dict.
    """
    folder_id = request.folder_id
    if not folder_id:
        return IngestionResult(success=False, errors=["Missing folder_id"]).model_dump()

    try:
        file_ids = await asyncio.to_thread(
            list_folder_file_ids,
            request.org_id,
            folder_id,
            request.max_files,
        )

        first_five_names = []
        for fid in file_ids[:5]:
            try:
                meta = await asyncio.to_thread(
                    get_file_metadata, request.org_id, fid, fields="id,name"
                )
                first_five_names.append(meta.get("name") or fid)
            except Exception:
                first_five_names.append(fid)

        GlobalLogger.info(
            f"[ingest_recordings] cap={request.max_files} discovered={len(file_ids)} first5={first_five_names}"
        )

        result: IngestionResult = await transcribe_drive_file_ids_and_ingest(
            org_id=request.org_id,
            file_ids=file_ids,
        )
        return result.model_dump()
    except Exception as e:
        GlobalLogger.warning(f"[ingest_recordings] error: {str(e)}")
        return IngestionResult(success=False, errors=[str(e)]).model_dump()
