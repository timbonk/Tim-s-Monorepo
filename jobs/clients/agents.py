"""Client for internal agents service API calls (jobs -> agents)."""
from typing import Any, Dict

from shared.utils.http_client import HTTPClientManager
from shared.utils.vault import get_secret

from logger import GlobalLogger


class AgentsClient:
    """Client for service-to-service calls to the agents backend.
    
    Uses Authorization header for authentication (matches GS pattern).
    """

    def __init__(self):
        self.base_url = get_secret("AGENTS_BACKEND_URL")
        self._internal_token = get_secret("BACKEND_TO_AGENTS_TOKEN")

    async def close_stale_session(
        self,
        conversation_id: str,
        org_id: str,
    ) -> Dict[str, Any]:
        """Close a stale chat session via the internal close-session endpoint.
        
        Uses Authorization: Bearer <token> header for service-to-service auth
        and conversation_id + org_id for direct lookup.
        
        Args:
            conversation_id: The ES conversation_id (not external_conversation_id)
            org_id: Organization ID
            
        Returns:
            Response dict with success status and message
        """
        if not self._internal_token:
            raise Exception("Missing BACKEND_TO_AGENTS_TOKEN for internal API call")

        session = await HTTPClientManager.get_session()
        url = f"{self.base_url}/v1/internal/close-session"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self._internal_token}",
        }
        body = {
            "conversation_id": conversation_id,
            "org_id": org_id,
        }

        async with session.put(url, headers=headers, json=body) as response:
            if response.status == 404:
                GlobalLogger.warning(f"Session not found: {conversation_id}")
                return {"success": False, "message": "Session not found"}
            
            if response.status != 200:
                response_text = await response.text()
                GlobalLogger.error(
                    f"Failed to close session {conversation_id}. "
                    f"Status: {response.status}, Response: {response_text}"
                )
                return {"success": False, "message": f"HTTP {response.status}: {response_text}"}

            return await response.json()


agents_client = AgentsClient()
