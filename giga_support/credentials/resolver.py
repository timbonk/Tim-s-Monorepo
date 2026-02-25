"""Runtime secret resolution for code execution and LLM actions.

This module provides a centralized interface for resolving secret values
at runtime. It is used by:
- Internal API endpoints (for agents service)
- Test action execution (giga_support)
- Test code block execution (giga_support)

For CRUD operations on secrets, see credentials/services.py.
"""

from typing import Dict

from accounts.models import Team
from logger import Backend

from .aws_manager import get_team_secrets_manager
from .services import SecretService


class SecretResolver:
    """Runtime secret resolution for code execution and LLM actions."""

    @staticmethod
    def resolve_all_secrets(team_id: str) -> Dict[str, str]:
        """Resolve all active secrets for a team.

        Args:
            team_id: The team ID

        Returns:
            Dict mapping secret names to their values.
            Empty dict if team has no secrets or team not found.
        """
        try:
            team = Team.objects.get(id=team_id)
        except Team.DoesNotExist:
            Backend.warning(f"Team '{team_id}' not found for secret resolution")
            return {}

        secrets = SecretService.list_secrets(team, include_disabled=False)

        if not secrets:
            return {}

        aws_manager = get_team_secrets_manager()

        # Create mapping from ARN to secret name for later lookup
        arn_to_name = {secret.aws_secret_arn: secret.name for secret in secrets}
        arns = list(arn_to_name.keys())

        # Fetch all secret values (batching handled internally)
        arn_to_value = aws_manager.batch_get_secret_values(arns)

        # Map ARNs back to secret names
        result = {
            arn_to_name[arn]: value
            for arn, value in arn_to_value.items()
            if arn in arn_to_name
        }

        Backend.info(f"Resolved {len(result)} secrets for team {team_id}")
        return result
