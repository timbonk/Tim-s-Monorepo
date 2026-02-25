import os
import traceback
from urllib.parse import urlsplit, urlunsplit

from twilio.http.async_http_client import AsyncTwilioHttpClient
from twilio.rest import Client

from logger import GlobalLogger


class _RewritingAsyncTwilioHttpClient(AsyncTwilioHttpClient):
    """Rewrites Twilio API URLs to a configured base URL (e.g., Prism mock)."""

    def __init__(self, base_url: str):
        super().__init__()
        self._base_url = base_url

    def _rewrite_url(self, url: str) -> str:
        base_parts = urlsplit(self._base_url)
        url_parts = urlsplit(url)

        return urlunsplit(
            (
                base_parts.scheme or url_parts.scheme,
                base_parts.netloc or url_parts.netloc,
                url_parts.path,
                url_parts.query,
                url_parts.fragment,
            )
        )

    async def request(self, method, url, *args, **kwargs):
        return await super().request(method, self._rewrite_url(url), *args, **kwargs)


class TwilioClientWrapper:
    """Async-only Twilio client wrapper using native async support.

    Should be used as an async context manager to ensure proper cleanup:
        async with TwilioClientWrapper(...) as client:
            await client.send_message("Hello")
    """

    def __init__(
        self,
        *,
        account_sid: str,
        auth_token: str,
        messaging_service_sid: str,
        from_number: str,
        to_number: str,
    ):
        self.account_sid = account_sid
        self.auth_token = auth_token
        self.messaging_service_sid = messaging_service_sid
        self.from_number = from_number
        self.to_number = to_number

        if not all([self.account_sid, self.auth_token]):
            raise ValueError("Missing required Twilio credentials")

        self.twilio_api_base_url = os.getenv("TWILIO_API_BASE_URL")
        if self.twilio_api_base_url:
            self._http_client = _RewritingAsyncTwilioHttpClient(self.twilio_api_base_url)
        else:
            self._http_client = AsyncTwilioHttpClient()
        self.client = Client(self.account_sid, self.auth_token, http_client=self._http_client)

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()

    async def close(self):
        """Close the underlying HTTP client session."""
        if self._http_client:
            await self._http_client.close()

    async def send_message(self, body: str) -> bool:
        """Send SMS message using Twilio's native async client."""
        try:
            message = await self.client.messages.create_async(
                body=body,
                from_=self.from_number,
                to=self.to_number,
                messaging_service_sid=self.messaging_service_sid
            )
            GlobalLogger.info(f'Message Status: {message.status}')
            if message.status in ['queued', 'sent', 'delivered', 'accepted']:
                GlobalLogger.info(f"Successfully sent SMS with SID: {message.sid}, Message: {message!s}")
                return True
            else:
                GlobalLogger.error(f"Message not sent. Status: {message.status}, Message: {message!s}")
                return False

        except Exception as e:
            GlobalLogger.error(f'Twilio Error: {e!s}')
            GlobalLogger.error(f'Twilio Error Type: {type(e)}')
            GlobalLogger.error(f"Failed to send SMS: {e!s}, traceback: {traceback.format_exc()}")
            return False
