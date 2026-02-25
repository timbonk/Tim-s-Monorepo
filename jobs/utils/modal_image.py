"""
Centralized Modal image builder with shared package support.

Modal's auto-mount handles jobs code, but shared/ is a sibling directory
that needs explicit handling. This builder:
1. Copies shared to /opt/shared in the image
2. Rewrites requirements.txt to point to /opt/shared instead of ../shared
3. Installs all dependencies including shared

Usage:
    from utils.modal_image import create_base_jobs_image

    # Simple case - most jobs
    image = create_base_jobs_image()

    # With additional packages
    image = create_base_jobs_image().apt_install("ffmpeg")

    # With different requirements file
    image = create_base_jobs_image(requirements_file="ui_tests/requirements.txt")
"""

from pathlib import Path

import modal

GIT_CREDENTIAL_CMD = (
    'git config --global url."https://x-access-token:${GH_PAT}@github.com/"'
    '.insteadOf "https://github.com/"'
)
GITHUB_PAT_SECRET = modal.Secret.from_name("github-pat")


def create_base_jobs_image(
    requirements_file: str = "requirements.txt",
) -> modal.Image:
    """
    Create a base Modal image with shared package installed.

    The image:
    1. Copies shared/ to /opt/shared
    2. Copies requirements.txt and rewrites -e ../shared to /opt/shared
    3. Installs all dependencies from the modified requirements

    Returns an image that can be extended with additional .apt_install(),
    .run_commands(), etc.

    Args:
        requirements_file: Path to requirements.txt relative to jobs/

    Returns:
        Modal Image ready to use or extend
    """
    jobs_dir = Path(__file__).parent.parent
    shared_dir = jobs_dir.parent / "shared"

    return (
        modal.Image.debian_slim()
        .apt_install("git")
        # Copy shared package first
        .add_local_dir(str(shared_dir), remote_path="/opt/shared", copy=True)
        # Copy requirements.txt
        .add_local_file(str(jobs_dir / requirements_file), remote_path="/tmp/requirements.txt", copy=True)
        # Rewrite -e ../shared or -e ../../shared to -e /opt/shared (preserve editable install) and install
        .run_commands(
            GIT_CREDENTIAL_CMD,
            "sed 's|^-e  *\\(\\.\\./\\)*shared|-e /opt/shared|' /tmp/requirements.txt > /tmp/reqs.txt",
            "pip install -r /tmp/reqs.txt",
            "rm -f ~/.gitconfig",
            secrets=[GITHUB_PAT_SECRET],
        )
    )

