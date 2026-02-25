"""
Test egress WebSocket connection stability.

Usage:
    cd agents && python -m translation.scripts.test_egress_ws
"""

import asyncio
import time

import aiohttp
from shared.utils.vault import Service, setup_service_secrets

setup_service_secrets(Service.AGENTS)

API_KEY = "b29c0d761ae7f9d7eabe2653b5e06409f24c9723c23eefd0220802e8aaaf6d79a2be4ee1ac1331ab0a9f4821566f9caa"
# TRANSLATION_SERVICE_URL = "https://cd321bb7f5a3.ngrok.app/translation"
TRANSLATION_SERVICE_URL = "http://localhost:8080/translation"


async def main():
    async with aiohttp.ClientSession() as session:
        # Create session
        print("Creating translation session...")
        async with session.post(
            f"{TRANSLATION_SERVICE_URL}/sessions",
            json={"language_a": "hi", "language_b": "en"},
            headers={"Authorization": f"Bearer {API_KEY}"},
        ) as resp:
            data = await resp.json()
            egress_url = data["language_a"]["egress_url"]
            print(f"Session: {data['session_id']}")

        # Connect to egress (override to localhost)
        egress_url = egress_url.replace("wss://", "ws://").replace("cd321bb7f5a3.ngrok.app", "localhost:8080")
        print(f"Connecting to egress: {egress_url}")
        ws = await session.ws_connect(
            egress_url,
            timeout=aiohttp.ClientTimeout(total=None, sock_connect=10),
            heartbeat=None,
        )

        config = await ws.receive_json()
        print(f"Connected. Config: {config}")

        # Send fake audio
        start = time.time()
        chunks = 0
        fake_audio = bytes(3200)

        print("Sending audio... (Ctrl+C to stop)")
        try:
            while True:
                await ws.send_bytes(fake_audio)
                chunks += 1
                if chunks % 100 == 0:
                    print(f"  [{time.time() - start:.0f}s] {chunks} chunks")
                await asyncio.sleep(0.1)
        except Exception as e:
            print(f"\n*** FAILED at {time.time() - start:.1f}s: {type(e).__name__}: {e}")


if __name__ == "__main__":
    asyncio.run(main())

