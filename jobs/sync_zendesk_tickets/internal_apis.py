import traceback
from typing import Dict, List

from shared.utils.http_client import HTTPClientManager
from shared.utils.vault import get_secret

from logger import GlobalLogger


class InternalAPI:
    def __init__(self):
        self.giga_support_url = get_secret("POLICY_BACKEND_URL")
        self.agents_backend_url = get_secret('AGENTS_BACKEND_URL')
        self._agents_internal_token = get_secret("BACKEND_TO_AGENTS_TOKEN")

        # self.giga_support_url = "http://localhost:8000"
        # self.agents_backend_url = "http://localhost:8080"
        self.headers = {'Content-Type': 'application/json'}

    async def get_auth_info(self) -> List[Dict]:
        GlobalLogger.info("Getting Zendesk auth info")

        try:
            headers = {
                **self.headers,
                'Authorization': f"Bearer {get_secret('JOBS_API_TOKEN')}"
            }

            session = await HTTPClientManager.get_session()
            async with session.get(
                f'{self.giga_support_url}/external/get_zendesk_auth_info',
                headers=headers,
                params={'is_sync_enabled': 'true'}
            ) as response:
                if response.status != 200:
                    GlobalLogger.info(f"Failed to get Zendesk auth info. Status: {response.status}, Response: {await response.text()}")
                    return []
                return await response.json()
        except Exception as e:
            GlobalLogger.error(f"Error getting auth info: {e}\nTraceback: {traceback.format_exc()}")
            return []

    async def get_mapping(self, mapping_type: str) -> Dict:
        GlobalLogger.info(f"Getting mapping type: {mapping_type}")

        try:
            if not self._agents_internal_token:
                raise Exception("Missing BACKEND_TO_AGENTS_TOKEN for agents mapping request")

            headers = {
                **self.headers,
                'Authorization': f'Bearer {self._agents_internal_token}'
            }

            session = await HTTPClientManager.get_session()
            async with session.get(
                f"{self.agents_backend_url}/mapping/get_mapping",
                headers=headers,
                params={'mapping_type': mapping_type}
            ) as response:
                if response.status != 200:
                    GlobalLogger.info(f"Failed to get mapping. Status: {response.status}, Response: {await response.text()}")
                    raise Exception("Failed to get mapping")

                GlobalLogger.info('Successfully received mapping')
                return await response.json()
        except Exception as e:
            GlobalLogger.error(f"Error getting mapping: {e}\nTraceback: {traceback.format_exc()}")
            raise