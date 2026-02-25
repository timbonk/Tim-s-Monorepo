import os

import litellm
from dotenv import load_dotenv
from livekit.agents import (
    WorkerOptions,
    cli,
)
from shared.utils.vault import Service, setup_service_secrets

from voice.entrypoint import entrypoint
from voice.prewarm import prewarm

litellm.set_verbose = False
load_dotenv(override=True)

setup_service_secrets(Service.AGENTS)

# The agent name is always set to ensure proper room isolation and agent routing.
# For local environments, the agent name includes the user and environment for development isolation.
# For other environments, the agent name includes just the environment for production routing.
# This ensures that agents only join rooms created with matching agent names.
def get_agent_name():
    """Returns the agent name for the LiveKit worker.

    If LIVEKIT_AGENT_OVERRIDE is set, returns that value directly.
    If the environment is local, returns a name in the format '{user}-{env}-livekit-worker'.
    Otherwise, returns '{env}-livekit-worker'.
    """
    if os.environ.get("LIVEKIT_AGENT_OVERRIDE"):
        return os.environ.get("LIVEKIT_AGENT_OVERRIDE")
    if os.environ.get("ENV") == "local":
        return f"{os.environ.get('USER', 'unknown')}-{os.environ.get('ENV')}-livekit-worker"
    if os.environ.get('ENV') == 'preview':
        return f"{os.environ.get('ENV')}-{os.environ.get('PORTER_PR_BRANCH')}-livekit-worker"
    return f"{os.environ.get('ENV')}-livekit-worker"


if __name__ == "__main__":
    print(f"Starting LiveKit worker process - PID: {os.getpid()}")
    cli.run_app(
        WorkerOptions(
            entrypoint_fnc=entrypoint, prewarm_fnc=prewarm, agent_name=get_agent_name(), initialize_process_timeout=20.0
        )
    )
