"""Global test configuration for jobs tests.

This conftest.py mocks Modal dependencies to prevent authentication errors
during test collection and execution, especially in CI environments.
"""

import sys
from unittest.mock import MagicMock

import pytest


def pytest_configure(config):
    """
    Pytest hook that runs before test collection.

    Mocks Modal module to prevent authentication errors during imports.
    This is necessary because sandbox/config.py calls App.lookup() and
    Image.from_id() at module import time.
    """
    # Create mock Modal module
    mock_modal = MagicMock()

    # Mock App.lookup to return a mock app
    mock_app = MagicMock()
    mock_modal.App.lookup.return_value = mock_app

    # Mock Image.from_id to return a mock image
    mock_image = MagicMock()
    mock_modal.Image.from_id.return_value = mock_image

    # Mock Sandbox class for sandbox tests
    mock_modal.Sandbox = MagicMock()
    mock_modal.exception = MagicMock()
    mock_modal.exception.NotFoundError = Exception

    # Inject mock into sys.modules before any test imports happen
    sys.modules['modal'] = mock_modal


@pytest.fixture
def mock_modal_sandbox():
    """
    Fixture providing a mock Modal sandbox with .aio() methods.

    Use this in tests that need to test sandbox execution behavior.
    """
    sandbox = MagicMock()
    process = MagicMock()

    # Create proper async mocks for .aio() methods
    from unittest.mock import AsyncMock

    process.wait = MagicMock()
    process.wait.aio = AsyncMock(return_value=0)
    process.stdout = MagicMock()
    process.stdout.read = MagicMock()
    process.stdout.read.aio = AsyncMock(
        return_value='{"result": "success", "custom_field": "value"}'
    )
    process.stderr = MagicMock()
    process.stderr.read = MagicMock()
    process.stderr.read.aio = AsyncMock(return_value="")

    sandbox.exec = MagicMock()
    sandbox.exec.aio = AsyncMock(return_value=process)
    sandbox.terminate = MagicMock()
    sandbox.terminate.aio = AsyncMock()

    return sandbox
