"""Modal configuration for sandbox executor."""

import os
from pathlib import Path

import modal
from modal import Image
from shared.utils.vault import get_secret

APP_NAME = "agents-sandbox"

ENV_MODAL_MAP = {
    "local": "local",
    "dev": "dev",
    "prod": "main",
}

# Set Modal API tokens (same token works for all environments)
os.environ["MODAL_TOKEN_ID"] = get_secret("MODAL_TOKEN_ID")
os.environ["MODAL_TOKEN_SECRET"] = get_secret("MODAL_TOKEN_SECRET")

# Set Modal environment based on ENV variable
# Modal uses MODAL_ENVIRONMENT to determine which environment to use
os.environ["MODAL_ENVIRONMENT"] = ENV_MODAL_MAP.get(
    os.environ.get("ENV", "local").lower(), "local"
)

# We only have one proxy on main environment
SANDBOX_PROXY_NAME: str | None = None
if os.environ["MODAL_ENVIRONMENT"] == "main":
    SANDBOX_PROXY_NAME = "Sandbox"

if(os.getenv("MODAL_SANDBOX_ENABLED", "true").lower() in ["false"]):
    app = modal.App(APP_NAME)
else:
    app = modal.App.lookup(APP_NAME, create_if_missing=True)

# Get the directory containing this file to locate sandbox_helpers.py
_current_dir = Path(__file__).parent

# Try multiple possible locations for the shared utils (based on modal instance)
_possible_paths = [
    _current_dir.parent.parent / "shared" / "utils" / "secrets.py",
    _current_dir.parent / "shared" / "utils" / "secrets.py",
]

_secrets_utils_path = None
for path in _possible_paths:
    if path.exists():
        _secrets_utils_path = path
        break

# Fail fast if the secrets utility file is missing
if _secrets_utils_path is None:
    raise FileNotFoundError(
        f"Required file not found. Checked: {_possible_paths}. "
        f"Expected shared/utils/secrets.py relative to repo root."
    )

image = (
    Image.debian_slim(python_version="3.12")
    .pip_install("httpx", "requests")
    # Add shared secrets utility (zero dependencies, used by sandbox_helpers)
    # Named secret_utils.py to avoid collision with Python's stdlib secrets module
    .add_local_file(
        str(_secrets_utils_path),
        remote_path="/root/secret_utils.py",
        copy=True,
    )
    # Add helper functions file to the image so it can be imported in sandbox
    .add_local_file(
        str(_current_dir / "sandbox_helpers.py"),
        remote_path="/root/sandbox_helpers.py",
        copy=True,  # Copy into image layer for faster execution
    )
)
