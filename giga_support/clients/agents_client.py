"""
Client for fetching resources from the agents service.
"""

import httpx
from logger import Backend
from shared.utils.vault import get_secret

AGENTS_INTERNAL_URL = get_secret("AGENTS_INTERNAL_URL")
AUTH_TOKEN = get_secret("BACKEND_TO_AGENTS_TOKEN")


def fetch_mapping_sync(mapping_type: str) -> dict:
    """
    Fetch Elasticsearch mapping from the agents service.

    Args:
        mapping_type: Type of mapping to fetch ('call', 'chat', or 'email')

    Returns:
        Dictionary containing the Elasticsearch mapping

    Raises:
        Exception if the mapping cannot be fetched
    """
    url = f"{AGENTS_INTERNAL_URL}/mapping/get_mapping"

    headers = {"Authorization": f"Bearer {AUTH_TOKEN}"}

    try:
        with httpx.Client(timeout=10.0) as client:
            response = client.get(
                url, params={"mapping_type": mapping_type}, headers=headers
            )
            response.raise_for_status()
            return response.json()
    except httpx.HTTPError as e:
        Backend.error(
            f"Failed to fetch {mapping_type} mapping from agents service: {str(e)} | mapping_type={mapping_type}"
        )
        raise Exception(f"Failed to fetch mapping from agents service: {str(e)}")
