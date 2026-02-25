"""Unit tests for TeamSecretsManager."""

from unittest.mock import AsyncMock, patch

import pytest

from utils.secrets_manager import TeamSecretsManager


@pytest.fixture
def sample_secrets():
    """Sample team secrets for testing."""
    return {
        "API_KEY": "sk-12345-secret-value",
        "DB_PASSWORD": "super_secret_password",
    }


class TestTeamSecretsManager:
    """Tests for TeamSecretsManager lifecycle and functionality."""

    @pytest.mark.asyncio
    async def test_init_fetches_secrets(self, sample_secrets):
        """TeamSecretsManager.init() fetches secrets from GigaSupportClient."""
        manager = TeamSecretsManager(team_id="team-123")

        with patch(
            "utils.secrets_manager.GigaSupportClient.resolve_all_team_secrets",
            new_callable=AsyncMock,
        ) as mock_resolve:
            mock_resolve.return_value = sample_secrets

            await manager.init()

            mock_resolve.assert_called_once_with("team-123")
            assert manager.secrets == sample_secrets

    @pytest.mark.asyncio
    async def test_init_without_team_id(self):
        """TeamSecretsManager without team_id initializes with empty secrets."""
        manager = TeamSecretsManager(team_id=None)

        await manager.init()

        assert manager.secrets == {}

    @pytest.mark.asyncio
    async def test_init_handles_failure(self):
        """TeamSecretsManager handles fetch failures gracefully."""
        manager = TeamSecretsManager(team_id="team-123")

        with patch(
            "utils.secrets_manager.GigaSupportClient.resolve_all_team_secrets",
            new_callable=AsyncMock,
        ) as mock_resolve:
            mock_resolve.side_effect = Exception("Network error")

            await manager.init()

            # Should not raise, secrets remain empty
            assert manager.secrets == {}

    @pytest.mark.asyncio
    async def test_secrets_property_returns_dict(self, sample_secrets):
        """TeamSecretsManager.secrets property returns the secrets dict."""
        manager = TeamSecretsManager(team_id="team-123")
        manager._secrets = sample_secrets

        assert isinstance(manager.secrets, dict)
        assert manager.secrets == sample_secrets
        assert manager.secrets["API_KEY"] == "sk-12345-secret-value"
