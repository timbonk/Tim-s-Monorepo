"""Utilities for ingesting call recordings (Google Drive → Speechmatics)."""

import asyncio
import os
import re
import tempfile
from typing import Any, Dict, Iterable, List

from shared.utils.vault import get_secret
from speechmatics.batch import AsyncClient, FormatType, TranscriptionConfig

from logger import GlobalLogger

from .constants import BATCH_SIZE, DEFAULT_MAX_FILES
from .gdrive_utils import download_file_bytes, get_file_metadata, list_folder_file_ids
from .models import IngestionResult
from .service import ingest_human_transcripts as _ingest_service

UUID_RE = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)


def extract_external_conversation_id(filename: str) -> str:
    """Extract the trailing UUID from a filename, or return the base name.

    Example: contact_<uuid>_<uuid>_20251019T2146_UTC.wav → <uuid>
    """
    name_no_ext, _ = os.path.splitext(os.path.basename(filename))
    matches = UUID_RE.findall(name_no_ext)
    if matches:
        return matches[-1]
    return name_no_ext


async def _transcribe_file_with_speechmatics(
    api_key: str,
    audio_path: str,
    *,
    language: str = "en",
    diarization: str = "speaker",
) -> str:
    """Transcribe a single local file using Speechmatics batch API."""
    config = TranscriptionConfig(
        language=language,
        diarization=diarization,
    )
    async with AsyncClient(api_key=api_key) as sm_client:
        job = await sm_client.submit_job(audio_path, transcription_config=config)
        text: str = await sm_client.wait_for_completion(
            job.id, format_type=FormatType.TXT
        )
        return text


async def transcribe_drive_file_ids(
    org_id: str,
    file_ids: Iterable[str],
    *,
    language: str = "en",
    diarization: str = "speaker",
    concurrency: int = BATCH_SIZE,
) -> Dict[str, str]:
    """Fetch audio from Drive and return {external_conversation_id: transcript}.

    - For each Drive file ID, reads `name` metadata to derive the external ID
      via extract_external_conversation_id(name).
    - Downloads bytes from Drive, writes to a temporary path with the correct
      extension, submits to Speechmatics, and collects the transcript text.
    - If multiple files map to the same external ID, the last processed wins.
    """

    api_key = get_secret("SPEECHMATICS_API_KEY")
    semaphore = asyncio.Semaphore(max(1, concurrency))
    out: Dict[str, str] = {}

    def _format_transcript(text: str) -> str:
        """Ensure two newlines before each 'SPEAKER: Sx' after the first.

        - Leaves the first label as-is
        - Normalizes preceding whitespace to exactly two newlines for all later labels
        """
        try:
            # Find the first SPEAKER label
            m = re.search(r"SPEAKER:\s*S\d+", text)
            if not m:
                return text
            first_end = m.end()
            head = text[:first_end]
            tail = text[first_end:]
            # For the remainder, normalize to exactly two newlines before each label
            tail = re.sub(r"\s*(SPEAKER:\s*S\d+)", r"\n\n\1", tail)
            return head + tail
        except Exception:
            return text

    async def _worker(fid: str) -> None:
        nonlocal out
        async with semaphore:
            try:
                meta = await asyncio.to_thread(get_file_metadata, org_id, fid)
                name = meta.get("name") or fid
                _, ext = os.path.splitext(name)
                ext_id = extract_external_conversation_id(name)

                data = await asyncio.to_thread(download_file_bytes, org_id, fid)
                # Use a temp path because Speechmatics SDK expects a file path
                tmp = tempfile.NamedTemporaryFile(delete=False, suffix=ext or ".wav")
                try:
                    await asyncio.to_thread(tmp.write, data)
                    tmp.close()
                    GlobalLogger.info(
                        f"[transcribe] Transcribing call ext_id={ext_id} file={name}"
                    )
                    text = await _transcribe_file_with_speechmatics(
                        api_key=api_key,
                        audio_path=tmp.name,
                        language=language,
                        diarization=diarization,
                    )
                    out[ext_id] = _format_transcript(text)
                finally:
                    try:
                        os.unlink(tmp.name)
                    except Exception:
                        pass
            except Exception as e:
                GlobalLogger.warning(f"Drive transcription failed for {fid}: {e}")

    await asyncio.gather(*(_worker(fid) for fid in file_ids))
    GlobalLogger.info(f"Drive transcription completed for {len(out)} items")
    return out


async def transcribe_drive_file_ids_and_ingest(
    org_id: str,
    file_ids: Iterable[str],
    *,
    language: str = "en",
    diarization: str = "speaker",
    concurrency: int = BATCH_SIZE,
) -> IngestionResult:
    """Transcribe Drive files and push transcripts into ES via existing service.

    Reuses ingest_human_transcripts to update the `voice` index by
    external_conversation_id.

    Returns the ES result.
    """
    transcripts = await transcribe_drive_file_ids(
        org_id,
        file_ids,
        language=language,
        diarization=diarization,
        concurrency=concurrency,
    )

    records: List[Dict[str, Any]] = [
        {
            "ticket_medium": "voice",
            "external_conversation_id": ext_id,
            "human_transcript": text,
        }
        for ext_id, text in transcripts.items()
        if text
    ]

    es_result: IngestionResult = await _ingest_service(org_id, records)
    return es_result


async def ingest_drive_folder(
    org_id: str,
    folder_id: str,
    *,
    max_files: int = DEFAULT_MAX_FILES,
    language: str = "en",
    diarization: str = "speaker",
    concurrency: int = BATCH_SIZE,
) -> IngestionResult:
    """Convenience: list a Drive folder, transcribe files, and update ES."""
    file_ids = await asyncio.to_thread(
        list_folder_file_ids, org_id, folder_id, max_files
    )
    return await transcribe_drive_file_ids_and_ingest(
        org_id,
        file_ids,
        language=language,
        diarization=diarization,
        concurrency=concurrency,
    )
