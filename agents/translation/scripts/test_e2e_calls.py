"""
End-to-end translation test with phone call(s) and/or browser.

Usage:
    1. Start Translation Service:
       cd agents && uvicorn translation.main:app --port 8001

    2. Fill in the constants below, then run:
       cd agents && python -m translation.scripts.test_e2e_calls

Modes:
    - Two phone numbers: Both PHONE_A and PHONE_B filled → calls both phones
    - Hybrid mode: Only PHONE_A filled → calls phone, prints browser init values for side B
    - Browser only: Neither phone filled → just prints init values for both sides

This will:
    1. Create a translation session
    2. Trigger outbound call(s) to phone number(s) provided
    3. Print initialization values for browser testing (if applicable)
    4. Audio flows through translation bridge
"""

import asyncio
import json

import aiohttp
from shared.utils.vault import Service, setup_service_secrets

setup_service_secrets(Service.AGENTS)

# =============================================================================
# FILL THESE IN
# =============================================================================

API_KEY = ""  # Your GigaML API key (Bearer token) - org_id is derived from this

PHONE_A = "+34648910450"  # Phone number for speaker A (e.g., "+15551234567")
PHONE_B = "+14155399320"  # Phone number for speaker B (e.g., "+15559876543")

FROM_NUMBER = "+18288188406"  # Your GigaML phone number to call FROM (e.g., "+18005551234")

AGENT_TEMPLATE_ID = "agent_template_c2cfa5fe-9063-45d5-81d0-168420fe9bcd"  # Agent template ID to use for calls

LANGUAGE_A = "es"  # Language for speaker A (e.g., "de" for German)
LANGUAGE_B = "en"  # Language for speaker B (e.g., "en" for English)

SILENCE_DELAY_MS_A = 1000
SILENCE_DELAY_MS_B = 1000

# =============================================================================
# SERVICE URLS (update if running locally vs production)
# =============================================================================

TRANSLATION_SERVICE_URL = "https://web-12639-d40df825-ndvh139n.onporter.run/translation"
AGENTS_API_URL = "https://agents.gigaml.net"  # Update if using deployed agents API


async def create_translation_session(
    http_session: aiohttp.ClientSession,
    language_a: str,
    language_b: str,
    silence_delay_ms_a: int,
    silence_delay_ms_b: int,
) -> dict:
    """Create a translation session and return the WebSocket URLs."""
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }
    async with http_session.post(
        f"{TRANSLATION_SERVICE_URL}/sessions",
        json={
            "language_a": language_a,
            "language_b": language_b,
            "silence_delay_ms_a": silence_delay_ms_a,
            "silence_delay_ms_b": silence_delay_ms_b,
        },
        headers=headers,
    ) as resp:
        if resp.status != 200:
            error = await resp.text()
            raise RuntimeError(f"Failed to create session: {error}")
        return await resp.json()


async def make_call(
    http_session: aiohttp.ClientSession,
    to_number: str,
    from_number: str,
    agent_template_id: str,
    egress_url: str,
    ingress_url: str,
) -> dict:
    """Trigger an outbound call via GigaML API with translation bridge URLs."""
    payload = {
        "to_number": to_number,
        "from_number": from_number,
        "agent_template_id": agent_template_id,
        "initialization_values": {
            "egress_websocket_url": egress_url,
            "ingress_websocket_url": ingress_url,
            "mute": True,
        },
    }

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }

    async with http_session.post(
        f"{AGENTS_API_URL}/voice/make-call",
        json=payload,
        headers=headers,
    ) as resp:
        if resp.status != 200:
            error = await resp.text()
            raise RuntimeError(f"Failed to make call to {to_number}: {resp.status} - {error}")
        return await resp.json()


def print_browser_init_values(label: str, language: str, egress_url: str, ingress_url: str):
    """Print initialization values formatted for copy-paste into browser UI."""
    init_values = {
        "egress_websocket_url": egress_url,
        "ingress_websocket_url": ingress_url,
        "mute": True,
    }
    print(f"\n{'─' * 60}")
    print(f"📋 BROWSER INIT VALUES FOR {label} (speaks {language})")
    print(f"{'─' * 60}")
    print("Copy this JSON into 'Initialization values' in the web UI:\n")
    print(json.dumps(init_values, indent=2))
    print(f"{'─' * 60}\n")


async def main():
    # Determine test mode
    has_phone_a = bool(PHONE_A)
    has_phone_b = bool(PHONE_B)

    # Validate minimum config
    if not API_KEY:
        print("ERROR: API_KEY is required")
        return

    # Determine mode
    if has_phone_a and has_phone_b:
        mode = "two_phones"
        print("Mode: Two phone calls")
    elif has_phone_a:
        mode = "hybrid"
        print("Mode: Hybrid (Phone A + Browser B)")
    else:
        mode = "browser_only"
        print("Mode: Browser only (print init values for both sides)")

    # Validate phone call requirements
    if mode in ("two_phones", "hybrid"):
        missing = []
        if not FROM_NUMBER:
            missing.append("FROM_NUMBER")
        if not AGENT_TEMPLATE_ID:
            missing.append("AGENT_TEMPLATE_ID")
        if missing:
            print("ERROR: Phone calls require these constants:")
            for m in missing:
                print(f"  - {m}")
            return

    print("=" * 70)
    print("End-to-End Translation Test")
    print("=" * 70)
    print(f"Language A: {LANGUAGE_A}" + (f" → Phone: {PHONE_A}" if has_phone_a else " → Browser"))
    print(f"Language B: {LANGUAGE_B}" + (f" → Phone: {PHONE_B}" if has_phone_b else " → Browser"))
    if mode != "browser_only":
        print(f"From:       {FROM_NUMBER}")
    print()

    async with aiohttp.ClientSession() as http_session:
        # 1. Create translation session
        print("[1/3] Creating translation session...")
        session_data = await create_translation_session(
            http_session, LANGUAGE_A, LANGUAGE_B, SILENCE_DELAY_MS_A, SILENCE_DELAY_MS_B
        )
        session_id = session_data["session_id"]
        print(f"      ✓ Session ID: {session_id}")
        print()

        # 2. Handle Side A
        if has_phone_a:
            print(f"[2/3] Calling Phone A ({PHONE_A})...")
            call_a = await make_call(
                http_session,
                to_number=PHONE_A,
                from_number=FROM_NUMBER,
                agent_template_id=AGENT_TEMPLATE_ID,
                egress_url=session_data["language_a"]["egress_url"],
                ingress_url=session_data["language_a"]["ingress_url"],
            )
            print(f"      ✓ Call A initiated: {call_a.get('call_id')}")
        else:
            print("[2/3] Side A → Browser")
            print_browser_init_values(
                "SIDE A", LANGUAGE_A,
                session_data["language_a"]["egress_url"],
                session_data["language_a"]["ingress_url"],
            )

        # Small delay between calls
        if has_phone_a and has_phone_b:
            await asyncio.sleep(1)

        # 3. Handle Side B
        if has_phone_b:
            print(f"[3/3] Calling Phone B ({PHONE_B})...")
            call_b = await make_call(
                http_session,
                to_number=PHONE_B,
                from_number=FROM_NUMBER,
                agent_template_id=AGENT_TEMPLATE_ID,
                egress_url=session_data["language_b"]["egress_url"],
                ingress_url=session_data["language_b"]["ingress_url"],
            )
            print(f"      ✓ Call B initiated: {call_b.get('call_id')}")
        else:
            print("[3/3] Side B → Browser")
            print_browser_init_values(
                "SIDE B", LANGUAGE_B,
                session_data["language_b"]["egress_url"],
                session_data["language_b"]["ingress_url"],
            )

        print()
        print("=" * 70)
        print("SUCCESS!")
        print()

        if mode == "two_phones":
            print("Answer both phones and speak:")
            print(f"  - Phone A ({PHONE_A}): Speak {LANGUAGE_A} → Phone B hears {LANGUAGE_B}")
            print(f"  - Phone B ({PHONE_B}): Speak {LANGUAGE_B} → Phone A hears {LANGUAGE_A}")
        elif mode == "hybrid":
            print("Testing flow:")
            print(f"  1. Answer Phone A ({PHONE_A})")
            print("  2. Open browser agent tester, paste Side B init values")
            print(f"  3. Speak {LANGUAGE_A} on phone → hear {LANGUAGE_B} in browser")
            print(f"  4. Speak {LANGUAGE_B} in browser → hear {LANGUAGE_A} on phone")
        else:
            print("Testing flow:")
            print("  1. Open TWO browser windows with agent tester")
            print("  2. Paste Side A init values in first browser")
            print("  3. Paste Side B init values in second browser")
            print("  4. Speak in one browser → hear translation in other")

        print()
        print(f"Session ID: {session_id}")
        print("=" * 70)
        print()
        print("Press Ctrl+C to end and cleanup session...")

        # Keep script running to show status
        auth_headers = {"Authorization": f"Bearer {API_KEY}"}
        try:
            while True:
                await asyncio.sleep(10)
                async with http_session.get(
                    f"{TRANSLATION_SERVICE_URL}/sessions/{session_id}",
                    headers=auth_headers,
                ) as resp:
                    if resp.status == 200:
                        status = await resp.json()
                        conns = status.get("connections", {})
                        active = sum(1 for v in conns.values() if v)
                        expected = 4 if mode == "two_phones" else 2 if mode == "hybrid" else 0
                        print(f"[status] Session active, connections: {active}/{expected if expected else 4}")
                    elif resp.status == 404:
                        print("[status] Session ended (timeout or closed)")
                        break
        except KeyboardInterrupt:
            print("\n\nEnding test...")

            # Cleanup session
            async with http_session.delete(
                f"{TRANSLATION_SERVICE_URL}/sessions/{session_id}",
                headers=auth_headers,
            ) as resp:
                if resp.status == 200:
                    print(f"✓ Session {session_id} cleaned up")


if __name__ == "__main__":
    asyncio.run(main())
