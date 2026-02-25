"""Team secrets manager for centralized secret fetching.

This module provides the TeamSecretsManager class which:
- Fetches team secrets once at session initialization
- Provides access to secrets for consumers (ModalSandboxExecutor, run_llm_action, etc.)

Usage:
    secrets_manager = TeamSecretsManager(team_id="team-123")
    await secrets_manager.init()

    # Pass secrets to consumers
    await run_llm_action(action, inputs, store, secrets=secrets_manager.secrets)
"""


from clients.giga_support_client import GigaSupportClient
from logger import GlobalLogger


class TeamSecretsManager:
    """Manages team secrets for a session lifecycle.

    Fetches secrets once during init() and provides access for all consumers
    throughout the session. This avoids redundant API calls when multiple
    components need access to the same team's secrets.
    """

    def __init__(self, team_id: str | None = None) -> None:
        """Initialize the secrets manager.

        Args:
            team_id: The team ID to fetch secrets for. If None, no secrets will be fetched.
        """
        self._team_id = team_id
        self._secrets: dict[str, str] = {}

    @property
    def secrets(self) -> dict[str, str]:
        """Get the secrets dict. Empty if not initialized or no team_id."""
        return self._secrets

    async def init(self) -> None:
        """Fetch secrets from GigaSupportClient.

        Failures are logged but don't raise exceptions to allow
        graceful degradation for actions that don't use secrets.
        """
        if not self._team_id:
            return

        try:
            self._secrets = await GigaSupportClient.resolve_all_team_secrets(self._team_id)
            GlobalLogger.info(f"Fetched {len(self._secrets)} team secrets")
        except Exception as e:
            GlobalLogger.error(
                f"Failed to fetch secrets for team {self._team_id}: {e}. "
                "Actions using secrets may fail."
            )
