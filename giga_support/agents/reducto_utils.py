"""Utility helpers for interacting with Reducto's document-processing API.

Currently exposes a single helper – ``get_markdown`` – which uploads a local
file (PDF, DOCX, image, etc.) to the Reducto platform and returns the extracted
markdown as a single string.

The Reducto API key is fetched from AWS Secrets Manager via ``vault.get_secret``.

This helper is synchronous so it can be used directly inside Django views or
services without requiring async support.
"""

import os
import requests
from shared.utils.vault import get_secret
from logger import Backend

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

REDUCTO_BASE_URL = os.getenv("REDUCTO_BASE_URL", "https://platform.reducto.ai")
REDUCTO_API_KEY = get_secret("REDUCTO_API_KEY")

# Timeout (in seconds) applied to every request (connect + read).
# Large documents (50+ pages) can take several minutes to parse
HTTP_TIMEOUT = 600.0  # 10 minutes


# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------

def get_markdown(file):
    """Upload *file* to Reducto and return the extracted markdown.

    The *file* parameter can be any object that exposes at least a ``name``
    attribute and supports ``read()`` (e.g. instances of
    ``django.core.files.uploadedfile.UploadedFile`` or similar wrappers).

    Raises
    ------
    httpx.HTTPStatusError
        If Reducto returns a non-2xx status.
    httpx.RequestError
        If the network request itself fails.
    RuntimeError
        If the expected data is missing from Reducto's response.
    """

    # ---------------------------
    # 1. Push file to /upload
    # ---------------------------
    extension = os.path.splitext(file.name)[1].lstrip(".") or None

    upload_params = {}
    if extension:
        upload_params["extension"] = extension

    headers = {
        "Authorization": f"Bearer {REDUCTO_API_KEY}",
    }

    # Prepare multipart payload – requests expects (filename, bytes)
    files = {"file": (file.name, file.read())}

    # --------------
    # Upload
    # --------------
    upload_resp = requests.post(
        f"{REDUCTO_BASE_URL}/upload",
        params=upload_params,
        headers=headers,
        files=files,
        timeout=HTTP_TIMEOUT,
    )
    upload_resp.raise_for_status()

    file_id = upload_resp.json().get("file_id")
    if not file_id:
        raise RuntimeError("Reducto /upload response missing 'file_id'.")

    Backend.info(f"Reducto file_id: {file_id}")

    # --------------
    # Extract
    # --------------
    extract_payload = {
        "input": file_id,
        "formatting": {"table_output_format": "md"},
    }

    extract_resp = requests.post(
        f"{REDUCTO_BASE_URL}/parse",
        headers={**headers, "Content-Type": "application/json"},
        json=extract_payload,
        timeout=HTTP_TIMEOUT,
    )
    extract_resp.raise_for_status()

    extract_data = extract_resp.json()

    Backend.info(f"Reducto extract response: {extract_data}")

    # Handle both FullResult (inline) and UrlResult (presigned URL) responses
    result = extract_data.get("result", {})

    if result.get("type") == "url":
        # Large response - fetch actual data from presigned URL
        Backend.info("Reducto returned UrlResult, fetching from presigned URL...")
        result_url = result.get("url")
        if not result_url:
            raise RuntimeError("Reducto returned URL result but 'url' field is missing.")

        url_resp = requests.get(result_url, timeout=HTTP_TIMEOUT)
        url_resp.raise_for_status()
        result = url_resp.json()
        Backend.info(f"Reducto UrlResult fetched, got {len(result.get('chunks', []))} chunks")
    else:
        Backend.info(f"Reducto returned FullResult with {len(result.get('chunks', []))} chunks")

    Backend.info(f"Reducto parsed result: {result}")

    markdown_chunks = []
    for item in result.get("chunks", []):
        content = item.get("content", "")
        if "(cont.)" in content:
            content = content.split("(cont.)")[1:]
            content = "".join(content)
        markdown_chunks.append(content)

    return "\n".join(markdown_chunks)