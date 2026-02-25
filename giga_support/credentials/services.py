from typing import List, Optional

from accounts.models import Team
from botocore.exceptions import ClientError
from django.db import IntegrityError, transaction
from logger import Backend

from .aws_manager import get_team_secrets_manager
from .models import AuditEventType, SecretAuditLog, SecretStatus, TeamSecret


def _generate_value_hint(value: str) -> str:
    """Generate a hint with dynamic length based on secret size.

    Rules:
    - Secrets < 6 chars: No hint (empty string)
    - Secrets 6-11 chars: Show last 2 chars
    - Secrets >= 12 chars: Show last 4 chars

    This ensures the hint never reveals more than ~33% of the secret.
    """
    if not value or len(value) < 6:
        return ""
    if len(value) < 12:
        return f"...{value[-2:]}"
    return f"...{value[-4:]}"


class SecretService:
    """Business logic for team-scoped secrets."""

    @staticmethod
    def create_secret(
        team: Team,
        name: str,
        value: str,
        description: str,
        created_by_id: str,
        created_by_name: str,
        metadata: Optional[dict] = None,
    ) -> TeamSecret:
        """Create a new secret in AWS and database.

        This method handles the case where AWS creation succeeds but DB creation
        fails (e.g., due to a race condition). On retry, it will detect the
        existing AWS secret and adopt it into the database.

        Args:
            team: The team this secret belongs to
            name: User-defined name for the secret
            value: The secret value (only sent to AWS, never stored in DB)
            description: Optional description
            created_by_id: ID of the user creating the secret
            created_by_name: Name of the user creating the secret
            metadata: Optional audit metadata (e.g., IP, user agent)

        Returns:
            The created TeamSecret instance

        Raises:
            ValueError: If a secret with this name already exists in the database
            ClientError: If AWS operation fails (except recoverable cases)
        """
        # Check for duplicate name in DB first
        if TeamSecret.objects.filter(team=team, name=name).exists():
            raise ValueError(f"A secret named '{name}' already exists in this team")

        aws_manager = get_team_secrets_manager()
        arn = None

        # Step 1: Create in AWS (outside transaction to avoid holding DB connection)
        try:
            arn = aws_manager.create_secret(
                org_id=team.org_id,
                team_id=str(team.id),
                secret_name=name,
                secret_value=value,
                description=description,
            )
        except ClientError as e:
            error_code = e.response.get("Error", {}).get("Code", "")
            if error_code == "ResourceExistsException":
                # AWS secret exists (likely from a previous failed attempt)
                # Try to get the ARN and adopt it
                # TODO: Race condition - if two concurrent requests create the same secret,
                # the one that loses the AWS race will adopt the ARN but use its own value
                # to generate value_hint, causing a mismatch. Low severity since value_hint
                # is cosmetic and actual secret resolution uses AWS value correctly.
                arn = aws_manager.get_secret_arn(team.org_id, str(team.id), name)
                if not arn:
                    # get_secret_arn returns None if the secret is scheduled for deletion
                    # or if it doesn't exist. Since we got ResourceExistsException, it must
                    # be pending deletion.
                    raise ValueError(
                        f"Secret '{name}' is scheduled for deletion in AWS. "
                        "Please wait for the deletion to complete (up to 30 days) "
                        "or use a different name."
                    )
                Backend.info(
                    f"Adopting existing AWS secret for {name} in team {team.id}"
                )
            else:
                raise

        # Step 2: Create DB records in a transaction
        try:
            with transaction.atomic():
                secret = TeamSecret.objects.create(
                    team=team,
                    org_id=team.org_id,
                    name=name,
                    description=description,
                    aws_secret_arn=arn,
                    status=SecretStatus.ACTIVE,
                    value_hint=_generate_value_hint(value),
                    created_by_id=created_by_id,
                    created_by_name=created_by_name,
                )

                SecretAuditLog.objects.create(
                    secret=secret,
                    event_type=AuditEventType.CREATED,
                    performed_by_id=created_by_id,
                    performed_by_name=created_by_name,
                    metadata=metadata or {},
                )
        except IntegrityError:
            # Race condition: another request created the DB record
            raise ValueError(f"A secret named '{name}' already exists in this team")

        Backend.info(f"Created secret {secret.id} ({name}) for team {team.id}")
        return secret

    @staticmethod
    def rotate_secret(
        secret: TeamSecret,
        new_value: str,
        rotated_by_id: str,
        rotated_by_name: str,
        metadata: Optional[dict] = None,
    ) -> TeamSecret:
        """Rotate (update) a secret's value.

        Args:
            secret: The secret to rotate
            new_value: The new secret value
            rotated_by_id: ID of the user rotating the secret
            rotated_by_name: Name of the user rotating the secret
            metadata: Optional audit metadata

        Returns:
            The updated TeamSecret instance

        Raises:
            ValueError: If secret is disabled
            ClientError: If AWS operation fails
        """
        if secret.status == SecretStatus.DISABLED:
            raise ValueError("Cannot rotate a disabled secret")

        # Step 1: Update in AWS (outside transaction to avoid holding DB connection)
        aws_manager = get_team_secrets_manager()
        aws_manager.rotate_secret(secret.aws_secret_arn, new_value)

        # Step 2: Update DB records in a transaction
        with transaction.atomic():
            secret.value_hint = _generate_value_hint(new_value)
            secret.save(update_fields=["value_hint", "updated_at"])

            SecretAuditLog.objects.create(
                secret=secret,
                event_type=AuditEventType.ROTATED,
                performed_by_id=rotated_by_id,
                performed_by_name=rotated_by_name,
                metadata=metadata or {},
            )

        Backend.info(f"Rotated secret {secret.id} ({secret.name})")
        return secret

    @staticmethod
    def disable_secret(
        secret: TeamSecret,
        disabled_by_id: str,
        disabled_by_name: str,
        metadata: Optional[dict] = None,
    ) -> TeamSecret:
        """Disable a secret (soft-delete).

        Args:
            secret: The secret to disable
            disabled_by_id: ID of the user disabling the secret
            disabled_by_name: Name of the user disabling the secret
            metadata: Optional audit metadata

        Returns:
            The updated TeamSecret instance
        """
        if secret.status == SecretStatus.DISABLED:
            raise ValueError("Secret is already disabled")

        # Step 1: Update AWS tags (outside transaction to avoid holding DB connection)
        aws_manager = get_team_secrets_manager()
        aws_manager.disable_secret(secret.aws_secret_arn)

        # Step 2: Update DB records in a transaction
        with transaction.atomic():
            secret.status = SecretStatus.DISABLED
            secret.save(update_fields=["status", "updated_at"])

            SecretAuditLog.objects.create(
                secret=secret,
                event_type=AuditEventType.DISABLED,
                performed_by_id=disabled_by_id,
                performed_by_name=disabled_by_name,
                metadata=metadata or {},
            )

        Backend.info(f"Disabled secret {secret.id} ({secret.name})")
        return secret

    @staticmethod
    def enable_secret(
        secret: TeamSecret,
        enabled_by_id: str,
        enabled_by_name: str,
        metadata: Optional[dict] = None,
    ) -> TeamSecret:
        """Re-enable a disabled secret.

        Args:
            secret: The secret to enable
            enabled_by_id: ID of the user enabling the secret
            enabled_by_name: Name of the user enabling the secret
            metadata: Optional audit metadata

        Returns:
            The updated TeamSecret instance
        """
        if secret.status == SecretStatus.ACTIVE:
            raise ValueError("Secret is already active")

        # Step 1: Update AWS tags (outside transaction to avoid holding DB connection)
        aws_manager = get_team_secrets_manager()
        aws_manager.enable_secret(secret.aws_secret_arn)

        # Step 2: Update DB records in a transaction
        with transaction.atomic():
            secret.status = SecretStatus.ACTIVE
            secret.save(update_fields=["status", "updated_at"])

            SecretAuditLog.objects.create(
                secret=secret,
                event_type=AuditEventType.ENABLED,
                performed_by_id=enabled_by_id,
                performed_by_name=enabled_by_name,
                metadata=metadata or {},
            )

        Backend.info(f"Enabled secret {secret.id} ({secret.name})")
        return secret

    @staticmethod
    def list_secrets(team: Team, include_disabled: bool = False) -> List[TeamSecret]:
        """List secrets for a team.

        Args:
            team: The team to list secrets for
            include_disabled: Whether to include disabled secrets

        Returns:
            List of TeamSecret instances
        """
        qs = TeamSecret.objects.filter(team=team).select_related("team")
        if not include_disabled:
            qs = qs.filter(status=SecretStatus.ACTIVE)
        return list(qs.order_by("-created_at"))

    @staticmethod
    def get_secret_by_id(team: Team, secret_id: str) -> Optional[TeamSecret]:
        """Get a secret by ID within a team.

        Args:
            team: The team to search in
            secret_id: The secret ID

        Returns:
            The TeamSecret instance, or None if not found
        """
        try:
            return TeamSecret.objects.get(team=team, id=secret_id)
        except TeamSecret.DoesNotExist:
            return None

    @staticmethod
    def get_secret_by_name(team: Team, name: str) -> Optional[TeamSecret]:
        """Get a secret by name within a team.

        Args:
            team: The team to search in
            name: The secret name

        Returns:
            The TeamSecret instance, or None if not found
        """
        try:
            return TeamSecret.objects.get(team=team, name=name)
        except TeamSecret.DoesNotExist:
            return None

    @staticmethod
    def get_audit_logs(secret: TeamSecret, limit: int = 50) -> List[SecretAuditLog]:
        """Get audit logs for a secret.

        Args:
            secret: The secret to get logs for
            limit: Maximum number of logs to return

        Returns:
            List of SecretAuditLog instances
        """
        return list(secret.audit_logs.order_by("-created_at")[:limit])
