import asyncio
import logging
from collections.abc import Generator
from typing import Any

import pytest

from .utils.voice_agent_utils import VoiceAgentTestHelper

logger = logging.getLogger(__name__)

@pytest.fixture(scope="class")
def current_event_loop() -> Generator[asyncio.AbstractEventLoop, Any, None]:
    yield asyncio.get_event_loop()

@pytest.fixture(scope="class")
def voice_agent_test_helper(current_event_loop: asyncio.AbstractEventLoop) -> Generator[VoiceAgentTestHelper, Any, None]:
    obj = VoiceAgentTestHelper()
    try:
        logger.info("Setting up voice agent test helper")
        current_event_loop.run_until_complete(obj.setup())
        yield obj
        logger.info("Voice agent test helper setup complete")
    except Exception as e:
        logger.error(f"Error in voice agent test helper: {e}")
        raise e
    finally:
        logger.info("Tearing down voice agent test helper")
        current_event_loop.run_until_complete(obj.teardown())
        logger.info("Voice agent test helper teardown complete")

class TestVoiceAgent:
    def test_claude_3_7_sonnet_simple_voice_agent(self, current_event_loop: asyncio.AbstractEventLoop, voice_agent_test_helper: VoiceAgentTestHelper):
        resp = current_event_loop.run_until_complete(voice_agent_test_helper.run(
            "claude_3_7_sonnet_transfer_to_agent",
            ["Give me a list of all the products that you have","What is the price of the IKEA chair?"],
            ["Agent should give a list of products which includes IKEA bed, desk, chair and bedsheet. It should include the price of each product", "Agent should say the price of the IKEA chair is $100"],
        ))
        assert resp is not None
        assert len(resp) == 2
        for r in resp:
            assert r.agent_response_matches_expected

        avg_latency = sum(r.latency for r in resp) / len(resp)
        logger.info(f"Average latency: {avg_latency:.2f}")

