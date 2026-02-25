import logging
from typing import Any

from livekit.agents import JobContext, JobProcess
from livekit.plugins import silero

from clients.giga_support_client import GigaSupportClient
from tests.voice.utils.coverage_utils import init_coverage
from tests.voice.utils.sample_agent_configs import AGENT_CONFIG_MAP

logger = logging.getLogger(__name__)


# Create a mock version of the method that uses our sample configs
async def mock_get_agent_details(
    cls,
    mobile_number: str | None = None,
    agent_id: str | None = None,
    **kwargs,
) -> dict[str, Any]:
    """
    Mock implementation that returns predefined agent configurations
    """
    logger.info(f"Using mocked get_agent_details with agent_id: {agent_id}")
    if not agent_id:
        raise ValueError("agent_id must be provided")

    agent_config = AGENT_CONFIG_MAP.get(agent_id)
    if not agent_config:
        raise ValueError(
            f"Agent config not found for agent_id: {agent_id}. Available agent_ids: {AGENT_CONFIG_MAP.keys()}"
        )
    return agent_config


async def mock_get_memory(cls, **kwargs) -> dict[str, Any]:
    """Mock implementation that returns empty memory"""
    return {}


def _apply_mock():
    GigaSupportClient.get_agent_details = classmethod(mock_get_agent_details)
    GigaSupportClient.get_memory = classmethod(mock_get_memory)


_apply_mock()

from voice.entrypoint import entrypoint as entrypoint_impl  # noqa: E402

init_coverage()


# LiveKit spawns child processes via multiprocessing.spawn, so module-level patches from the parent are lost — prewarm re-applies them in each child.
def prewarm(proc: JobProcess):
    _apply_mock()
    proc.userdata["vad"] = silero.VAD.load(min_silence_duration=0.4)


async def entrypoint(ctx: JobContext):
    return await entrypoint_impl(ctx)
