"""Twilio SMS/MMS utility functions."""
from typing import Any

import httpx
from shared.utils.s3_client import S3Client

from constants import (
    MEDIA_INGEST_MAX_BYTES,
    MEDIA_MAX_IMAGES,
    REALTIME_MEDIA_BUCKET,
)
from logger import GlobalLogger


async def download_twilio_media(media_url: str, account_sid: str, auth_token: str) -> bytes:
    """
    Download media from Twilio using basic auth and follow Twilio's redirect to the CDN.

    Twilio's MediaUrl endpoints respond with a 307 redirect to a time-limited URL on
    mms.twiliocdn.com. We enable redirect following to fetch the actual bytes.
    """
    # Enable redirect following to mms.twiliocdn.com. httpx will automatically drop
    # Authorization headers on cross-origin redirects.
    async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
        resp = await client.get(media_url, auth=(account_sid, auth_token))
        # 3xx are handled by follow_redirects=True; raise for 4xx/5xx
        resp.raise_for_status()
        return resp.content


async def process_mms_media(
    form: dict[str, str],
    account_sid: str,
    auth_token: str,
    org_id: str,
    call_id: str,
    message_sid: str,
) -> list[dict[str, Any]]:
    """
    Process MMS media attachments from Twilio form data.

    Returns list of image descriptors with presigned URLs.
    Only processes image/* content types up to MEDIA_MAX_IMAGES.
    """
    num_media = int(form.get("NumMedia", "0"))
    if num_media == 0:
        return []

    images = []
    s3_client = S3Client(bucket_name=REALTIME_MEDIA_BUCKET)

    # Process up to MEDIA_MAX_IMAGES
    for i in range(min(num_media, MEDIA_MAX_IMAGES)):
        try:
            media_url = form.get(f"MediaUrl{i}")
            content_type = form.get(f"MediaContentType{i}", "")

            if not media_url or not content_type.startswith("image/"):
                GlobalLogger.info(f"Skipping non-image media at index {i}: {content_type}")
                continue

            # Download from Twilio
            GlobalLogger.info(f"Downloading MMS media {i} from Twilio: {media_url}")
            media_bytes = await download_twilio_media(media_url, account_sid, auth_token)

            # Check size limit
            if len(media_bytes) > MEDIA_INGEST_MAX_BYTES:
                GlobalLogger.warning(
                    f"MMS media {i} exceeds size limit: {len(media_bytes)} bytes"
                )
                continue

            # Determine file extension
            ext = "jpg"  # default
            if "png" in content_type:
                ext = "png"
            elif "webp" in content_type:
                ext = "webp"

            # Upload to S3 with key format: org_<org_id>/call_<call_id>/<message_sid>_<i>.<ext>
            s3_key = f"org_{org_id}/call_{call_id}/{message_sid}_{i}.{ext}"
            storage_url = await s3_client.upload_bytes(
                data=media_bytes,
                key=s3_key,
                content_type=content_type,
            )

            # Generate presigned URL
            presigned_url = await s3_client.get_presigned_url(storage_url)
            if not presigned_url:
                GlobalLogger.error(f"Failed to generate presigned URL for {s3_key}")
                continue

            images.append({
                "url": presigned_url,
                "content_type": content_type,
                "size_bytes": len(media_bytes),
                "storage_url": storage_url,
            })

            GlobalLogger.info(
                f"Successfully processed MMS image {i}",
                extra={
                    "s3_key": s3_key,
                    "content_type": content_type,
                    "size_bytes": len(media_bytes),
                }
            )

        except Exception as e:
            GlobalLogger.error(
                f"Error processing MMS media {i}: {e}",
                extra={"error": str(e), "media_url": media_url}
            )
            # Continue processing other images
            continue

    return images
