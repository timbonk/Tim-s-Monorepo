import logging
import os

from dotenv import load_dotenv
from livekit.agents import (
    AgentServer,
    WorkerOptions,
    cli,
)

from tests.voice.utils.coverage_utils import init_coverage
from tests.voice.utils.sample_entrypoint import entrypoint, prewarm

logger = logging.getLogger(__name__)

# Don't override the ENV and USER variables
ENV = os.environ.get("ENV")
USER = os.environ.get("USER")
load_dotenv(override=True)
os.environ["ENV"] = ENV
os.environ["USER"] = USER

from shared.utils.vault import Service, setup_service_secrets  # noqa: E402

setup_service_secrets(Service.AGENTS)

if __name__ == "__main__":
    init_coverage()

    logger.info(f"Agent name in livekit_worker: {os.environ.get('AGENT_NAME')}")

    server = AgentServer.from_server_options(
        WorkerOptions(
            entrypoint_fnc=entrypoint,
            prewarm_fnc=prewarm,
            agent_name=os.environ.get("AGENT_NAME"),
            job_memory_warn_mb=600,
            port=0,
        )
    )

    @server.once("worker_registered")
    def on_registered(worker_id, server_info):
        print("WORKER_REGISTERED", flush=True)

    cli.run_app(server)
