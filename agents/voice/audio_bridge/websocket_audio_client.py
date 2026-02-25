from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

import aiohttp
from shared.utils.http_client import HTTPClientManager

from logger import GlobalLogger


class WebSocketAudioClient:
    """
    aiohttp WebSocket client for bidirectional audio streaming.

    Used by EgressManager (send audio) and IngressManager (receive audio).
    """

    def __init__(self, url: str, session: aiohttp.ClientSession | None = None):
        self._url = url
        self._session = session
        self._ws: aiohttp.ClientWebSocketResponse | None = None
        self._closed = False

    async def connect(self) -> dict:
        """
        Connect to WebSocket and return the config message from server.

        Returns:
            Config dict from server (e.g., {"type": "config", "sample_rate": 16000, ...})
        """
        if self._session is None:
            self._session = await HTTPClientManager.get_session()

        self._ws = await self._session.ws_connect(
            self._url,
            timeout=aiohttp.ClientTimeout(total=None, sock_connect=10),
            heartbeat=None,  # Disabled - server sends keepalive instead
        )

        # Server sends config message on connect
        config_msg = await self._ws.receive_json()
        GlobalLogger.info(
            "WebSocket connected",
            extra={"url": self._url, "config": config_msg}
        )
        return config_msg

    async def send_audio(self, data: bytes) -> None:
        """Send binary audio data to the WebSocket."""
        if self._ws is None or self._ws.closed:
            raise RuntimeError("WebSocket not connected")
        await self._ws.send_bytes(data)

    async def receive_audio(self) -> AsyncIterator[bytes]:
        """Yield binary audio chunks from the WebSocket."""
        if self._ws is None:
            raise RuntimeError("WebSocket not connected")

        try:
            async for msg in self._ws:
                if msg.type == aiohttp.WSMsgType.BINARY:
                    yield msg.data
                elif msg.type == aiohttp.WSMsgType.ERROR:
                    GlobalLogger.error(f"WebSocket error: {self._ws.exception()}")
                    break
                elif msg.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSED):
                    GlobalLogger.info("WebSocket closed by server")
                    break
        except asyncio.CancelledError:
            raise
        except Exception as e:
            GlobalLogger.error(f"WebSocket receive error: {e}")

    async def close(self) -> None:
        """Close the WebSocket connection and cleanup."""
        if self._closed:
            return
        self._closed = True

        if self._ws and not self._ws.closed:
            await self._ws.close()

        GlobalLogger.info("WebSocket client closed", extra={"url": self._url})

