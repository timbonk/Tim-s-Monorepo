import os
from typing import Dict, List, Optional

import boto3
from botocore.exceptions import ClientError
from logger import Backend

from .models import SecretStatus


class TeamSecretsManager:
    """Wrapper for AWS Secrets Manager operations for team-scoped secrets."""

    def __init__(self, env: Optional[str] = None, region: str = "us-east-1"):
        self.env = env or os.environ.get("ENV", "dev")
        self.region = region
        self._client = None

    @property
    def client(self):
        if self._client is None:
            self._client = boto3.client("secretsmanager", region_name=self.region)
        return self._client

    def _build_secret_name(self, org_id: str, team_id: str, secret_name: str) -> str:
        """Build the full secret path in AWS Secrets Manager.

        Pattern: giga/{env}/customer/org-{org_id}/team-{team_id}/{secret_name}
        """
        return f"giga/{self.env}/customer/org-{org_id}/team-{team_id}/{secret_name}"

    def _build_tags(self, org_id: str, team_id: str) -> list:
        """Build standard tags for team secrets."""
        return [
            {"Key": "env", "Value": self.env},
            {"Key": "org_id", "Value": org_id},
            {"Key": "team_id", "Value": team_id},
            {"Key": "managed_by", "Value": "giga"},
            {"Key": "secret_type", "Value": "team_secret"},
        ]

    def create_secret(
        self,
        org_id: str,
        team_id: str,
        secret_name: str,
        secret_value: str,
        description: str = "",
    ) -> str:
        """Create a new secret in AWS Secrets Manager.

        Args:
            org_id: Organization ID
            team_id: Team ID
            secret_name: User-defined name for the secret
            secret_value: The actual secret value
            description: Optional description

        Returns:
            The ARN of the created secret

        Raises:
            ClientError: If secret creation fails
        """
        full_name = self._build_secret_name(org_id, team_id, secret_name)
        tags = self._build_tags(org_id, team_id)

        try:
            response = self.client.create_secret(
                Name=full_name,
                SecretString=secret_value,
                Description=description,
                Tags=tags,
            )
            Backend.info(f"Created secret {full_name} in AWS Secrets Manager")
            return response["ARN"]
        except ClientError as e:
            Backend.error(f"Failed to create secret {full_name}: {e}")
            raise

    def rotate_secret(self, arn: str, new_value: str) -> None:
        """Update a secret's value (rotation).

        Args:
            arn: The ARN of the secret to update
            new_value: The new secret value

        Raises:
            ClientError: If secret update fails
        """
        try:
            self.client.put_secret_value(
                SecretId=arn,
                SecretString=new_value,
            )
            Backend.info(f"Rotated secret {arn}")
        except ClientError as e:
            Backend.error(f"Failed to rotate secret {arn}: {e}")
            raise

    def get_secret_value(self, arn: str) -> Optional[str]:
        """Retrieve a secret's value.

        Args:
            arn: The ARN of the secret

        Returns:
            The secret value, or None if not found
        """
        try:
            response = self.client.get_secret_value(SecretId=arn)
            return response.get("SecretString")
        except ClientError as e:
            if e.response["Error"]["Code"] == "ResourceNotFoundException":
                Backend.error(f"Secret not found: {arn}")
                return None
            Backend.error(f"Failed to get secret value {arn}: {e}")
            raise

    def batch_get_secret_values(self, arns: List[str]) -> Dict[str, str]:
        """Retrieve multiple secret values, automatically chunking into batches of 20.

        AWS Secrets Manager's BatchGetSecretValue API supports a maximum of 20
        secrets per call. This method handles chunking internally so callers
        can pass any number of ARNs.

        Args:
            arns: List of ARNs (any size)

        Returns:
            Dict mapping ARN to secret value
        """
        if not arns:
            return {}

        result = {}
        batch_size = 20

        for i in range(0, len(arns), batch_size):
            batch_arns = arns[i : i + batch_size]
            try:
                response = self.client.batch_get_secret_value(SecretIdList=batch_arns)

                for secret in response.get("SecretValues", []):
                    arn = secret.get("ARN")
                    secret_string = secret.get("SecretString")
                    if arn and secret_string:
                        result[arn] = secret_string

                # Log any errors from the batch call
                for error in response.get("Errors", []):
                    Backend.error(
                        f"Failed to get secret {error.get('SecretId')}: "
                        f"{error.get('ErrorCode')} - {error.get('Message')}"
                    )
            except ClientError as e:
                Backend.error(f"Failed to batch get secrets: {e}")
                raise

        return result

    def get_secret_arn(
        self, org_id: str, team_id: str, secret_name: str
    ) -> Optional[str]:
        """Get the ARN of an existing secret by name.

        This is used to recover from partial failures where AWS secret was created
        but DB record was not.

        Args:
            org_id: Organization ID
            team_id: Team ID
            secret_name: User-defined name for the secret

        Returns:
            The ARN of the secret, or None if not found or if the secret is
            scheduled for deletion (DeletedDate present)
        """
        full_name = self._build_secret_name(org_id, team_id, secret_name)
        try:
            response = self.client.describe_secret(SecretId=full_name)
            # If the secret is scheduled for deletion, it has a DeletedDate field.
            # We must not adopt these ARNs - they will become permanently invalid
            # once the recovery window expires (7-30 days).
            if response.get("DeletedDate"):
                Backend.warning(
                    f"Secret {full_name} is scheduled for deletion, cannot adopt"
                )
                return None
            return response.get("ARN")
        except ClientError as e:
            if e.response["Error"]["Code"] == "ResourceNotFoundException":
                return None
            Backend.error(f"Failed to describe secret {full_name}: {e}")
            raise

    def update_secret_tags(self, arn: str, tags: list) -> None:
        """Add or update tags on a secret.

        Args:
            arn: The ARN of the secret
            tags: List of tag dicts with Key and Value
        """
        try:
            self.client.tag_resource(SecretId=arn, Tags=tags)
            Backend.info(f"Updated tags on secret {arn}")
        except ClientError as e:
            Backend.error(f"Failed to update tags on secret {arn}: {e}")
            raise

    def disable_secret(self, arn: str) -> None:
        """Mark a secret as disabled via tags.

        Note: We don't actually delete secrets, just tag them as disabled.
        The application layer enforces the disabled state.

        Args:
            arn: The ARN of the secret
        """
        self.update_secret_tags(
            arn, [{"Key": "status", "Value": SecretStatus.DISABLED}]
        )

    def enable_secret(self, arn: str) -> None:
        """Mark a secret as active via tags.

        Args:
            arn: The ARN of the secret
        """
        self.update_secret_tags(arn, [{"Key": "status", "Value": SecretStatus.ACTIVE}])


# Singleton instance
_manager: Optional[TeamSecretsManager] = None


def get_team_secrets_manager() -> TeamSecretsManager:
    """Get or create the singleton TeamSecretsManager instance."""
    global _manager
    if _manager is None:
        _manager = TeamSecretsManager()
    return _manager
