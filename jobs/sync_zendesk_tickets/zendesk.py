import asyncio
import time
import traceback
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

from shared.utils.http_client import HTTPClientManager

from logger import GlobalLogger

from .zendesk_types import MessageObject, TicketObject


class Zendesk:
    def __init__(
        self,
        subdomain: str,
        access_token: str,
    ):
        self.headers = {
            'Authorization': f'Bearer {access_token}',
            'Content-Type': 'application/json'
        }
        self.subdomain = subdomain
        self.base_url = f"https://{subdomain}.zendesk.com/api/v2"
        self.list_tickets_url = f"{self.base_url}/tickets.json"

        # Rate limiting settings
        self.tickets_window = 60  # 1 minute window
        self.tickets_max_requests = 30  # 50 requests per minute (max)
        self.tickets_request_times = []  # Track request timestamps

        self.comments_window = 60  # 1 minute window
        self.comments_max_requests = 1000  # Maximum unknown
        self.comments_request_times = []  # Track request timestamps

    def _convert_to_ticket_object(self, ticket_data: Dict) -> TicketObject:
        # Your existing convert method from zen2giga.py
        created_at = datetime.fromisoformat(ticket_data['created_at'].replace('Z', '+00:00'))
        updated_at = datetime.fromisoformat(ticket_data['updated_at'].replace('Z', '+00:00'))
        due_at = None
        if ticket_data.get('due_at'):
            due_at = datetime.fromisoformat(ticket_data['due_at'].replace('Z', '+00:00'))

        return TicketObject(
            allow_attachments=ticket_data['allow_attachments'],
            allow_channelback=ticket_data['allow_channelback'],
            assignee_id=ticket_data.get('assignee_id'),
            brand_id=ticket_data.get('brand_id'),
            collaborator_ids=ticket_data.get('collaborator_ids', []),
            created_at=created_at,
            custom_fields=ticket_data.get('custom_fields', []),
            custom_status_id=ticket_data.get('custom_status_id'),
            description=ticket_data.get('description'),
            due_at=due_at,
            email_cc_ids=ticket_data.get('email_cc_ids', []),
            encoded_id=ticket_data['encoded_id'],
            external_id=ticket_data.get('external_id'),
            fields=ticket_data.get('fields', []),
            follower_ids=ticket_data.get('follower_ids', []),
            followup_ids=ticket_data.get('followup_ids', []),
            forum_topic_id=ticket_data.get('forum_topic_id'),
            from_messaging_channel=ticket_data['from_messaging_channel'],
            generated_timestamp=ticket_data['generated_timestamp'],
            group_id=ticket_data.get('group_id'),
            has_incidents=ticket_data['has_incidents'],
            id=ticket_data['id'],
            is_public=ticket_data['is_public'],
            organization_id=ticket_data.get('organization_id'),
            priority=ticket_data.get('priority'),
            problem_id=ticket_data.get('problem_id'),
            raw_subject=ticket_data['raw_subject'],
            recipient=ticket_data.get('recipient'),
            requester_id=ticket_data['requester_id'],
            satisfaction_rating=ticket_data.get('satisfaction_rating'),
            sharing_agreement_ids=ticket_data.get('sharing_agreement_ids', []),
            status=ticket_data['status'],
            subject=ticket_data['subject'],
            submitter_id=ticket_data['submitter_id'],
            tags=ticket_data.get('tags', []),
            ticket_form_id=ticket_data.get('ticket_form_id'),
            type=ticket_data.get('type'),
            updated_at=updated_at,
            url=ticket_data['url'],
            via=ticket_data.get('via')
        )

    async def _wait_for_rate_limit(self, request_times: List[float], window: int, max_requests: int) -> None:
        """Wait if we're approaching rate limits"""
        now = time.time()
        
        # Remove timestamps older than our window
        while request_times and request_times[0] < now - window:
            request_times.pop(0)
            
        # If we've hit our limit, wait until oldest request expires
        if len(request_times) >= max_requests:
            wait_time = request_times[0] + window - now
            if wait_time > 0:
                GlobalLogger.info(f"Rate limit approaching - waiting {wait_time:.2f} seconds")
                await asyncio.sleep(wait_time)
                
        # Add current request time
        request_times.append(now)

    async def _make_request(self, url: str, params: Optional[Dict] = None, rate_limit_type: str = 'tickets') -> Tuple[int, Optional[Dict]]:
        """Make request with rate limiting and retries"""
        max_retries = 3
        retry_delay = 5  # seconds

        for attempt in range(max_retries):
            try:
                # Apply rate limiting based on type
                if rate_limit_type == 'tickets':
                    await self._wait_for_rate_limit(self.tickets_request_times, self.tickets_window, self.tickets_max_requests)
                else:  # comments
                    await self._wait_for_rate_limit(self.comments_request_times, self.comments_window, self.comments_max_requests)

                session = await HTTPClientManager.get_session()
                async with session.get(url, headers=self.headers, params=params) as response:
                    if response.status == 429:  # Too Many Requests
                        retry_after = int(response.headers.get('Retry-After', retry_delay))
                        GlobalLogger.warning(f"Rate limit hit - waiting {retry_after} seconds")
                        await asyncio.sleep(retry_after)
                        continue
                        
                    if response.status == 200:
                        return response.status, await response.json()
                    
                    GlobalLogger.error(f"Request failed with status {response.status}: {await response.text()}")
                    return response.status, None
                    
            except Exception as e:
                if attempt == max_retries - 1:  # Last attempt
                    GlobalLogger.error(f"Request failed after {max_retries} attempts: {e}\nTraceback: {traceback.format_exc()}")
                    return 500, None
                    
                await asyncio.sleep(retry_delay)
                
        return 500, None  # Shouldn't reach here but just in case

    async def get_tickets(
        self,
        page: int = 1,
        per_page: int = 100,
        created_after: Optional[datetime] = None
    ) -> List[Dict]:
        """Retrieve tickets with rate limiting"""
        created_after_dt = created_after or (datetime.now(timezone.utc) - timedelta(days=3))
        created_after_str = created_after_dt.isoformat()

        params = {
            'page': page,
            'per_page': per_page,
            'sort_by': 'created_at',
            'sort_order': 'desc',
            'created_after': created_after_str
        }
        
        status, data = await self._make_request(self.list_tickets_url, params, 'tickets')
        if status == 200 and data:
            return data['tickets']
        return []

    def _convert_to_message_object(self, message_data: Dict) -> MessageObject:
        created_at = datetime.fromisoformat(message_data['created_at'].replace('Z', '+00:00'))
        
        return MessageObject(
            id=message_data['id'],
            type=message_data['type'],
            author_id=message_data['author_id'],
            body=message_data['body'],
            html_body=message_data['html_body'],
            plain_body=message_data['plain_body'],
            public=message_data['public'],
            attachments=message_data.get('attachments', []),
            created_at=created_at,
            via=message_data.get('via', {}),
            metadata=message_data.get('metadata', {})
        )

    async def get_ticket_messages(self, ticket_ids: List[int]) -> Dict:
        """Get messages for tickets with rate limiting"""
        all_messages = {}
        
        for ticket_id in ticket_ids:
            url = f"{self.base_url}/tickets/{ticket_id}/comments.json"
            status, data = await self._make_request(url, rate_limit_type='comments')
            
            if status == 200 and data:
                messages = [
                    self._convert_to_message_object(msg).to_email_format() 
                    for msg in data['comments']
                ]
                all_messages[ticket_id] = messages
            else:
                all_messages[ticket_id] = []
                
        return all_messages 
