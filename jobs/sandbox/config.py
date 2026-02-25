"""Modal configuration for sandbox executor."""

import os
from pathlib import Path
from typing import Optional

from modal import App, Image

APP_NAME = "agents-sandbox"

# We only have one proxy on main environment
SANDBOX_PROXY_NAME: Optional[str] = None
if os.environ.get("MODAL_ENVIRONMENT") == "main":
    SANDBOX_PROXY_NAME = "Sandbox"

if(os.getenv("MODAL_SANDBOX_ENABLED", "true").lower() in ["false"]):
    app = App(APP_NAME)
else:
    app = App.lookup(APP_NAME)

# Get the directory containing this file to locate sandbox_helpers.py
_current_dir = Path(__file__).parent

# Build image dynamically - Modal will cache this based on content hash
# This matches the image definition in agents/code_executor/modal_config.py
image = (
    Image.debian_slim(python_version="3.12")
    .pip_install("httpx", "requests")
    # Add helper functions file to the image so it can be imported in sandbox
    .add_local_file(
        str(_current_dir / "sandbox_helpers.py"),
        remote_path="/root/sandbox_helpers.py",
        copy=True,  # Copy into image layer for faster execution
    )
)
