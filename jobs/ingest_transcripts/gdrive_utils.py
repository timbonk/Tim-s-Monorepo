import io
import json

from google.oauth2.service_account import Credentials
from googleapiclient.discovery import Resource, build
from googleapiclient.http import MediaIoBaseDownload
from shared.utils.vault import get_secret

from .constants import DEFAULT_MAX_FILES


def _build_drive_client(org_id: str) -> Resource:
    sa_raw = get_secret(f"GCP_SA_DETAILS_{org_id}")
    if not sa_raw:
        raise RuntimeError(f"Missing secret GCP_SA_DETAILS_{org_id}: {sa_raw}")

    try:
        sa_info = json.loads(sa_raw)
    except Exception as e:
        raise RuntimeError(f"Invalid service account JSON in secret: {str(e)}") from e

    scopes = ["https://www.googleapis.com/auth/drive.readonly"]
    creds = Credentials.from_service_account_info(sa_info, scopes=scopes)
    drive = build("drive", "v3", credentials=creds, cache_discovery=False)
    return drive


def list_folder_file_ids(
    org_id: str, folder_id: str, max_files: int = DEFAULT_MAX_FILES
) -> list[str]:
    """Return a list of Drive file IDs directly under a folder.

    - Excludes subfolders; does not recurse.
    - Supports Shared Drives via flags.
    - Returns at most ``max_files`` IDs (default 1000).
    """
    drive = _build_drive_client(org_id)

    q = f"'{folder_id}' in parents and mimeType != 'application/vnd.google-apps.folder'"
    page_token = None
    ids: list[str] = []
    while True:
        remaining = max_files - len(ids)
        if remaining <= 0:
            break
        page_size = min(max(1, remaining), 1000)
        resp = (
            drive.files()
            .list(
                q=q,
                fields="nextPageToken, files(id)",
                pageSize=page_size,
                pageToken=page_token,
                includeItemsFromAllDrives=True,
                supportsAllDrives=True,
                corpora="allDrives",
            )
            .execute()
        )
        files = resp.get("files", [])
        ids.extend([f["id"] for f in files if f.get("id")])
        page_token = resp.get("nextPageToken")
        if not page_token:
            break

    return ids


def get_file_metadata(
    org_id: str, file_id: str, *, fields: str = "id,name,mimeType,md5Checksum,size"
) -> dict:
    """Fetch basic metadata for a Drive file."""
    drive = _build_drive_client(org_id)
    resp = (
        drive.files()
        .get(fileId=file_id, fields=fields, supportsAllDrives=True)
        .execute()
    )
    return resp or {}


def download_file_bytes(
    org_id: str, file_id: str, chunk_size: int = 2 * 1024 * 1024
) -> bytes:
    """Download a Drive file's content into memory as bytes.

    Uses MediaIoBaseDownload to stream in chunks. Suitable for files that fit in memory.
    """
    drive = _build_drive_client(org_id)
    request = drive.files().get_media(fileId=file_id, supportsAllDrives=True)
    buf = io.BytesIO()
    downloader = MediaIoBaseDownload(buf, request, chunksize=chunk_size)
    done = False
    while not done:
        _status, done = downloader.next_chunk()
    return buf.getvalue()
