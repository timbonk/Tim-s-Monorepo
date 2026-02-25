import base64
import re
import time
from typing import Any

from shared.utils.s3_client import S3Client

from constants import MEDIA_INGEST_MAX_BYTES, REALTIME_MEDIA_BUCKET
from logger import GlobalLogger


def _guess_ext(content_type: str) -> str:
    ct = (content_type or "").lower()
    if "jpeg" in ct or "jpg" in ct:
        return "jpg"
    if "webp" in ct:
        return "webp"
    if "png" in ct:
        return "png"
    return "bin"


async def upload_and_presign_image_bytes(
    data: bytes,
    content_type: str,
    s3_key: str,
    *,
    expires_in: int = 3600,
) -> dict[str, Any] | None:
    """
    Upload raw image bytes to S3 and return a descriptor with presigned URL.

    Enforces MEDIA_INGEST_MAX_BYTES and uses REALTIME_MEDIA_BUCKET.
    """
    if not isinstance(data, (bytes, bytearray)):
        return None
    if len(data) > MEDIA_INGEST_MAX_BYTES:
        GlobalLogger.warning(
            f"Image exceeds size limit: {len(data)} bytes (max {MEDIA_INGEST_MAX_BYTES})"
        )
        return None

    try:
        s3_client = S3Client(bucket_name=REALTIME_MEDIA_BUCKET)
        storage_url = await s3_client.upload_bytes(bytes(data), s3_key, content_type)
        presigned = await s3_client.get_presigned_url(storage_url, expires_in=expires_in)
        if not presigned:
            return None
        return {
            "url": presigned,
            "storage_url": storage_url,
            "content_type": content_type,
            "size_bytes": len(data),
        }
    except Exception as e:
        GlobalLogger.error(f"Failed to upload image bytes to S3: {e}")
        return None


async def process_data_url_image(
    data_url: str,
    org_id: str | None = None,
    conversation_id: str | None = None,
    object_stem: str = "image",
    *,
    expires_in: int = 3600,
) -> dict[str, Any] | None:
    """
    Convert a data:image/*;base64 URL into a presigned S3 URL.

    - Validates and decodes the base64 payload
    - Enforces MEDIA_INGEST_MAX_BYTES size limit
    - Uploads bytes to REALTIME_MEDIA_BUCKET with private ACL
    - Returns a descriptor dict: {url, storage_url, content_type, size_bytes}

    Returns None when the input is not a valid data URL or on failure.
    """

    if not isinstance(data_url, str) or not data_url.startswith("data:image/"):
        return None

    try:
        match = re.match(r"^data:(image/[^;]+);base64,(.*)$", data_url)
        if not match:
            return None

        content_type = match.group(1)
        b64 = match.group(2)
        raw = base64.b64decode(b64, validate=True)

        if len(raw) > MEDIA_INGEST_MAX_BYTES:
            GlobalLogger.warning(
                f"Client image exceeds size limit: {len(raw)} bytes (max {MEDIA_INGEST_MAX_BYTES})"
            )
            return None

        ext = _guess_ext(content_type)

        key_parts = [
            f"org_{org_id}" if org_id else "org_unknown",
            f"chat_{conversation_id}" if conversation_id else "chat_unknown",
            f"{object_stem}_{int(time.time()*1000)}.{ext}",
        ]
        s3_key = "/".join(key_parts)

        desc = await upload_and_presign_image_bytes(raw, content_type, s3_key, expires_in=expires_in)
        return desc
    except Exception as e:
        GlobalLogger.error(f"Failed to process data URL image: {e}")
        return None
