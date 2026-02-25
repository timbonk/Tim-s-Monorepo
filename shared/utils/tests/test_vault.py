"""
Tests for utils/vault.py
"""

import os
from unittest.mock import MagicMock, patch

import pytest


import shared.utils.vault as vault_module
from shared.utils.vault import (
    Service,
    add_secrets_to_env,
    get_secret,
    setup_service_secrets,
)


@pytest.fixture(autouse=True)
def reset_env():
    """Clean up any env vars we set during tests."""
    original_env = os.environ.copy()
    yield
    # Restore original environment
    os.environ.clear()
    os.environ.update(original_env)


@pytest.fixture
def mock_manager():
    """Mock the CachedSecretsManager."""
    mock = MagicMock()
    mock.get_secret = MagicMock(side_effect=lambda key: f"secret_{key}")
    with patch.object(vault_module, '_manager', mock):
        with patch.object(vault_module, '_get_manager', return_value=mock):
            yield mock


# ---------------------------------------------------------------------------
# get_secret Tests
# ---------------------------------------------------------------------------

class TestGetSecret:
    def test_returns_secret_from_manager(self, mock_manager):
        result = get_secret("TEST_KEY")
        assert result == "secret_TEST_KEY"
        mock_manager.get_secret.assert_called_once_with("TEST_KEY")

    def test_preview_env_prefers_env_var(self, mock_manager):
        """In preview env, should return env var if set."""
        os.environ["ENV"] = "preview"
        os.environ["MY_SECRET"] = "from_env"

        result = get_secret("MY_SECRET")

        assert result == "from_env"
        mock_manager.get_secret.assert_not_called()

    def test_local_env_prefers_env_var(self, mock_manager):
        """In local env, should return env var if set."""
        os.environ["ENV"] = "local"
        os.environ["MY_SECRET"] = "from_env"

        result = get_secret("MY_SECRET")

        assert result == "from_env"
        mock_manager.get_secret.assert_not_called()

    def test_preview_env_falls_back_to_manager(self, mock_manager):
        """In preview env, should use manager if env var not set."""
        os.environ["ENV"] = "preview"
        os.environ.pop("MY_SECRET", None)

        result = get_secret("MY_SECRET")

        assert result == "secret_MY_SECRET"
        mock_manager.get_secret.assert_called_once()


# ---------------------------------------------------------------------------
# add_secrets_to_env Tests
# ---------------------------------------------------------------------------

class TestAddSecretsToEnv:
    def test_adds_keys_to_env(self, mock_manager):
        add_secrets_to_env(keys=["KEY_A", "KEY_B"])

        assert os.environ["KEY_A"] == "secret_KEY_A"
        assert os.environ["KEY_B"] == "secret_KEY_B"

    def test_handles_key_mappings(self, mock_manager):
        """Should map env var name to different secret name."""
        add_secrets_to_env(key_mappings={"ELEVEN_API_KEY": "ELEVENLABS_API_KEY"})

        assert os.environ["ELEVEN_API_KEY"] == "secret_ELEVENLABS_API_KEY"
        mock_manager.get_secret.assert_called_with("ELEVENLABS_API_KEY")

    def test_combines_keys_and_mappings(self, mock_manager):
        add_secrets_to_env(
            keys=["SIMPLE_KEY"],
            key_mappings={"MAPPED_KEY": "ACTUAL_SECRET"},
        )

        assert os.environ["SIMPLE_KEY"] == "secret_SIMPLE_KEY"
        assert os.environ["MAPPED_KEY"] == "secret_ACTUAL_SECRET"

    def test_skips_none_values(self, mock_manager):
        """Should not set env var if secret returns None."""
        mock_manager.get_secret.side_effect = None  # Clear the side_effect
        mock_manager.get_secret.return_value = None

        add_secrets_to_env(keys=["MISSING_KEY"])

        assert "MISSING_KEY" not in os.environ

    def test_empty_inputs(self, mock_manager):
        """Should handle empty/None inputs gracefully."""
        add_secrets_to_env(keys=None, key_mappings=None)
        add_secrets_to_env(keys=[], key_mappings={})
        # Should not raise


# ---------------------------------------------------------------------------
# setup_service_secrets Tests
# ---------------------------------------------------------------------------

class TestSetupServiceSecrets:
    def test_agents_service(self, mock_manager):
        setup_service_secrets(Service.AGENTS)

        # Verify some expected agent keys are set
        assert "OPENAI_API_KEY" in os.environ
        assert "LIVEKIT_API_KEY" in os.environ
        assert "GEMINI_API_KEY" in os.environ
        # Verify the ELEVEN_API_KEY mapping
        assert "ELEVEN_API_KEY" in os.environ
        # Verify LITELLM_LOG is set
        assert os.environ["LITELLM_LOG"] == "ERROR"

    def test_giga_support_service(self, mock_manager):
        setup_service_secrets(Service.GIGA_SUPPORT)

        assert "OPENAI_API_KEY" in os.environ
        assert "ANTHROPIC_API_KEY" in os.environ
        assert "GEMINI_API_KEY" in os.environ
        assert os.environ["LITELLM_LOG"] == "ERROR"

    def test_unknown_service_raises(self, mock_manager):
        with pytest.raises(ValueError, match="Unknown service"):
            setup_service_secrets("unknown_service")  # type: ignore[arg-type]

    def test_sets_litellm_log(self, mock_manager):
        """All services should set LITELLM_LOG=ERROR."""
        for service in [Service.AGENTS, Service.GIGA_SUPPORT]:
            os.environ.pop("LITELLM_LOG", None)
            setup_service_secrets(service)
            assert os.environ["LITELLM_LOG"] == "ERROR"
