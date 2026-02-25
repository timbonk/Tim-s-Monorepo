"""Tests for SecretService - the core business logic for team-scoped secrets.

Tests cover:
- Create secret (happy path, duplicate name, AWS errors)
- Rotate secret (happy path, disabled secret, AWS errors)
- Disable/Enable secret (state transitions)
- List secrets (filtering, team scoping)
- Audit log creation
"""

import pytest
from botocore.exceptions import ClientError

from credentials.models import AuditEventType, SecretAuditLog, SecretStatus, TeamSecret
from credentials.services import SecretService
from tests.credentials.conftest import make_aws_error


# =============================================================================
# Create Secret Tests
# =============================================================================


@pytest.mark.django_db
class TestCreateSecret:
    """Tests for SecretService.create_secret()"""

    def test_create_secret_success(self, org_id, make_team, mock_aws_secrets_manager):
        """Happy path: create a new secret successfully."""
        team = make_team(org_id=org_id)

        secret = SecretService.create_secret(
            team=team,
            name="API_KEY",
            value="sk-test123456789",
            description="Test API key",
            created_by_id="user-123",
            created_by_name="Test User",
        )

        # Assert secret created correctly
        assert secret.name == "API_KEY"
        assert secret.description == "Test API key"
        assert secret.status == SecretStatus.ACTIVE
        assert secret.value_hint == "...6789"  # Last 4 chars
        assert secret.team == team
        assert secret.org_id == org_id
        assert secret.created_by_id == "user-123"
        assert secret.created_by_name == "Test User"
        assert secret.aws_secret_arn is not None

        # Assert audit log created
        logs = SecretAuditLog.objects.filter(secret=secret)
        assert logs.count() == 1
        assert logs.first().event_type == AuditEventType.CREATED

    def test_create_secret_duplicate_name_error(self, org_id, make_team, make_secret):
        """Duplicate secret name in same team should raise ValueError."""
        team = make_team(org_id=org_id)
        make_secret(team, name="API_KEY")

        with pytest.raises(ValueError, match="already exists"):
            SecretService.create_secret(
                team=team,
                name="API_KEY",  # Same name
                value="different-value",
                description="Duplicate",
                created_by_id="user-123",
                created_by_name="Test User",
            )

    def test_create_secret_same_name_different_teams(
        self, org_id, make_team, make_secret
    ):
        """Same secret name in different teams should work."""
        team1 = make_team(org_id=org_id, name="Team 1")
        team2 = make_team(org_id=org_id, name="Team 2")

        secret1 = make_secret(team1, name="API_KEY")
        secret2 = make_secret(team2, name="API_KEY")

        assert secret1.id != secret2.id
        assert secret1.team != secret2.team

    def test_create_secret_aws_resource_exists_adopts_arn(
        self, org_id, make_team, mock_aws_secrets_manager, aws_resource_exists_error
    ):
        """When AWS secret exists (partial failure recovery), adopt the ARN."""
        team = make_team(org_id=org_id)

        # First call raises ResourceExistsException, then describe returns ARN
        mock_aws_secrets_manager.create_secret.side_effect = aws_resource_exists_error
        mock_aws_secrets_manager.describe_secret.return_value = {
            "ARN": "arn:aws:secretsmanager:us-east-1:123456789:secret:existing",
            "Tags": [],
        }

        secret = SecretService.create_secret(
            team=team,
            name="EXISTING_KEY",
            value="test-value-12345678",
            description="Adopted secret",
            created_by_id="user-123",
            created_by_name="Test User",
        )

        assert (
            secret.aws_secret_arn
            == "arn:aws:secretsmanager:us-east-1:123456789:secret:existing"
        )

    def test_create_secret_aws_generic_error_raises(
        self, org_id, make_team, mock_aws_secrets_manager
    ):
        """Non-recoverable AWS errors should propagate."""
        team = make_team(org_id=org_id)

        mock_aws_secrets_manager.create_secret.side_effect = make_aws_error(
            "AccessDeniedException", "Access denied"
        )

        with pytest.raises(ClientError):
            SecretService.create_secret(
                team=team,
                name="FORBIDDEN_KEY",
                value="test-value-12345678",
                description="Should fail",
                created_by_id="user-123",
                created_by_name="Test User",
            )

    def test_create_secret_value_hint_long_secret(
        self, org_id, make_team, mock_aws_secrets_manager
    ):
        """Long secrets (>= 12 chars) show last 4 characters."""
        team = make_team(org_id=org_id)

        secret = SecretService.create_secret(
            team=team,
            name="HINT_LONG",
            value="abcdefgh1234WXYZ",  # 16 chars, last 4 = "WXYZ"
            description="",
            created_by_id="user-123",
            created_by_name="Test User",
        )

        assert secret.value_hint == "...WXYZ"

    def test_create_secret_value_hint_medium_secret(
        self, org_id, make_team, mock_aws_secrets_manager
    ):
        """Medium secrets (6-11 chars) show last 2 characters."""
        team = make_team(org_id=org_id)

        secret = SecretService.create_secret(
            team=team,
            name="HINT_MEDIUM",
            value="abcdefghXY",  # 10 chars, last 2 = "XY"
            description="",
            created_by_id="user-123",
            created_by_name="Test User",
        )

        assert secret.value_hint == "...XY"

    def test_create_secret_value_hint_short_secret(
        self, org_id, make_team, mock_aws_secrets_manager
    ):
        """Short secrets (< 6 chars) have no hint."""
        team = make_team(org_id=org_id)

        secret = SecretService.create_secret(
            team=team,
            name="HINT_SHORT",
            value="abc12",  # 5 chars, no hint
            description="",
            created_by_id="user-123",
            created_by_name="Test User",
        )

        assert secret.value_hint == ""

    def test_create_secret_with_metadata(
        self, org_id, make_team, mock_aws_secrets_manager
    ):
        """Audit metadata (IP, user agent) should be stored."""
        team = make_team(org_id=org_id)

        metadata = {
            "ip_address": "192.168.1.1",
            "user_agent": "Mozilla/5.0",
        }

        secret = SecretService.create_secret(
            team=team,
            name="META_TEST",
            value="test-value-12345678",
            description="",
            created_by_id="user-123",
            created_by_name="Test User",
            metadata=metadata,
        )

        log = SecretAuditLog.objects.get(secret=secret)
        assert log.metadata["ip_address"] == "192.168.1.1"
        assert log.metadata["user_agent"] == "Mozilla/5.0"


# =============================================================================
# Rotate Secret Tests
# =============================================================================


@pytest.mark.django_db
class TestRotateSecret:
    """Tests for SecretService.rotate_secret()"""

    def test_rotate_secret_success(
        self, org_id, make_team, make_secret, mock_aws_secrets_manager
    ):
        """Happy path: rotate a secret's value."""
        team = make_team(org_id=org_id)
        secret = make_secret(team, name="ROTATE_ME", value="old-value-1234")

        old_hint = secret.value_hint

        rotated = SecretService.rotate_secret(
            secret=secret,
            new_value="new-value-ABCD",
            rotated_by_id="user-456",
            rotated_by_name="Rotator User",
        )

        assert rotated.value_hint == "...ABCD"
        assert rotated.value_hint != old_hint

        # AWS put_secret_value should have been called
        mock_aws_secrets_manager.put_secret_value.assert_called_once()

        # Audit log created
        logs = SecretAuditLog.objects.filter(
            secret=secret, event_type=AuditEventType.ROTATED
        )
        assert logs.count() == 1
        assert logs.first().performed_by_id == "user-456"

    def test_rotate_disabled_secret_raises(
        self, org_id, make_team, make_secret, mock_aws_secrets_manager
    ):
        """Cannot rotate a disabled secret."""
        team = make_team(org_id=org_id)
        secret = make_secret(team, name="DISABLED_SECRET")

        # Disable the secret first
        SecretService.disable_secret(
            secret=secret,
            disabled_by_id="user-123",
            disabled_by_name="Test User",
        )

        with pytest.raises(ValueError, match="Cannot rotate a disabled secret"):
            SecretService.rotate_secret(
                secret=secret,
                new_value="new-value-1234",
                rotated_by_id="user-456",
                rotated_by_name="Rotator",
            )

    def test_rotate_secret_aws_error_raises(
        self, org_id, make_team, make_secret, mock_aws_secrets_manager
    ):
        """AWS errors during rotation should propagate."""
        team = make_team(org_id=org_id)
        secret = make_secret(team, name="AWS_FAIL")

        mock_aws_secrets_manager.put_secret_value.side_effect = make_aws_error(
            "InternalServiceError", "AWS is down"
        )

        with pytest.raises(ClientError):
            SecretService.rotate_secret(
                secret=secret,
                new_value="new-value-1234",
                rotated_by_id="user-456",
                rotated_by_name="Rotator",
            )


# =============================================================================
# Disable/Enable Secret Tests
# =============================================================================


@pytest.mark.django_db
class TestDisableEnableSecret:
    """Tests for SecretService.disable_secret() and enable_secret()"""

    def test_disable_secret_success(
        self, org_id, make_team, make_secret, mock_aws_secrets_manager
    ):
        """Happy path: disable an active secret."""
        team = make_team(org_id=org_id)
        secret = make_secret(team, name="TO_DISABLE")

        assert secret.status == SecretStatus.ACTIVE

        disabled = SecretService.disable_secret(
            secret=secret,
            disabled_by_id="user-123",
            disabled_by_name="Disabler",
        )

        assert disabled.status == SecretStatus.DISABLED

        # AWS tag_resource should have been called
        mock_aws_secrets_manager.tag_resource.assert_called()

        # Audit log created
        logs = SecretAuditLog.objects.filter(
            secret=secret, event_type=AuditEventType.DISABLED
        )
        assert logs.count() == 1

    def test_disable_already_disabled_raises(
        self, org_id, make_team, make_secret, mock_aws_secrets_manager
    ):
        """Cannot disable an already disabled secret."""
        team = make_team(org_id=org_id)
        secret = make_secret(team, name="ALREADY_DISABLED")

        SecretService.disable_secret(
            secret=secret,
            disabled_by_id="user-123",
            disabled_by_name="Disabler",
        )

        with pytest.raises(ValueError, match="already disabled"):
            SecretService.disable_secret(
                secret=secret,
                disabled_by_id="user-123",
                disabled_by_name="Disabler",
            )

    def test_enable_secret_success(
        self, org_id, make_team, make_secret, mock_aws_secrets_manager
    ):
        """Happy path: re-enable a disabled secret."""
        team = make_team(org_id=org_id)
        secret = make_secret(team, name="TO_ENABLE")

        # Disable first
        SecretService.disable_secret(
            secret=secret,
            disabled_by_id="user-123",
            disabled_by_name="Disabler",
        )

        # Now enable
        enabled = SecretService.enable_secret(
            secret=secret,
            enabled_by_id="user-456",
            enabled_by_name="Enabler",
        )

        assert enabled.status == SecretStatus.ACTIVE

        # Audit log created
        logs = SecretAuditLog.objects.filter(
            secret=secret, event_type=AuditEventType.ENABLED
        )
        assert logs.count() == 1

    def test_enable_already_active_raises(self, org_id, make_team, make_secret):
        """Cannot enable an already active secret."""
        team = make_team(org_id=org_id)
        secret = make_secret(team, name="ALREADY_ACTIVE")

        with pytest.raises(ValueError, match="already active"):
            SecretService.enable_secret(
                secret=secret,
                enabled_by_id="user-123",
                enabled_by_name="Enabler",
            )


# =============================================================================
# List Secrets Tests
# =============================================================================


@pytest.mark.django_db
class TestListSecrets:
    """Tests for SecretService.list_secrets()"""

    def test_list_secrets_returns_active_only_by_default(
        self, org_id, make_team, make_secret, mock_aws_secrets_manager
    ):
        """Default listing excludes disabled secrets."""
        team = make_team(org_id=org_id)

        active1 = make_secret(team, name="ACTIVE_1")
        active2 = make_secret(team, name="ACTIVE_2")
        disabled = make_secret(team, name="DISABLED_1")

        SecretService.disable_secret(
            secret=disabled,
            disabled_by_id="user-123",
            disabled_by_name="Disabler",
        )

        secrets = SecretService.list_secrets(team, include_disabled=False)

        assert len(secrets) == 2
        assert all(s.status == SecretStatus.ACTIVE for s in secrets)

    def test_list_secrets_include_disabled(
        self, org_id, make_team, make_secret, mock_aws_secrets_manager
    ):
        """Can include disabled secrets when requested."""
        team = make_team(org_id=org_id)

        make_secret(team, name="ACTIVE_1")
        disabled = make_secret(team, name="DISABLED_1")

        SecretService.disable_secret(
            secret=disabled,
            disabled_by_id="user-123",
            disabled_by_name="Disabler",
        )

        secrets = SecretService.list_secrets(team, include_disabled=True)

        assert len(secrets) == 2

    def test_list_secrets_team_isolation(self, org_id, make_team, make_secret):
        """Secrets are isolated by team."""
        team1 = make_team(org_id=org_id, name="Team 1")
        team2 = make_team(org_id=org_id, name="Team 2")

        make_secret(team1, name="TEAM1_SECRET")
        make_secret(team2, name="TEAM2_SECRET")

        team1_secrets = SecretService.list_secrets(team1)
        team2_secrets = SecretService.list_secrets(team2)

        assert len(team1_secrets) == 1
        assert team1_secrets[0].name == "TEAM1_SECRET"

        assert len(team2_secrets) == 1
        assert team2_secrets[0].name == "TEAM2_SECRET"

    def test_list_secrets_ordered_by_created_at_desc(
        self, org_id, make_team, make_secret
    ):
        """Secrets should be ordered by created_at descending (newest first)."""
        team = make_team(org_id=org_id)

        secret1 = make_secret(team, name="FIRST")
        secret2 = make_secret(team, name="SECOND")
        secret3 = make_secret(team, name="THIRD")

        secrets = SecretService.list_secrets(team)

        # Newest first
        assert secrets[0].name == "THIRD"
        assert secrets[1].name == "SECOND"
        assert secrets[2].name == "FIRST"


# =============================================================================
# Get Secret Tests
# =============================================================================


@pytest.mark.django_db
class TestGetSecret:
    """Tests for SecretService.get_secret_by_id() and get_secret_by_name()"""

    def test_get_secret_by_id_success(self, org_id, make_team, make_secret):
        """Get secret by ID within team."""
        team = make_team(org_id=org_id)
        secret = make_secret(team, name="FIND_ME")

        found = SecretService.get_secret_by_id(team, secret.id)

        assert found is not None
        assert found.id == secret.id

    def test_get_secret_by_id_not_found(self, org_id, make_team):
        """Returns None for non-existent secret ID."""
        team = make_team(org_id=org_id)

        found = SecretService.get_secret_by_id(team, "non-existent-id")

        assert found is None

    def test_get_secret_by_id_wrong_team(self, org_id, make_team, make_secret):
        """Cannot get secret from different team."""
        team1 = make_team(org_id=org_id, name="Team 1")
        team2 = make_team(org_id=org_id, name="Team 2")

        secret = make_secret(team1, name="TEAM1_ONLY")

        # Try to get from team2
        found = SecretService.get_secret_by_id(team2, secret.id)

        assert found is None

    def test_get_secret_by_name_success(self, org_id, make_team, make_secret):
        """Get secret by name within team."""
        team = make_team(org_id=org_id)
        make_secret(team, name="MY_SECRET")

        found = SecretService.get_secret_by_name(team, "MY_SECRET")

        assert found is not None
        assert found.name == "MY_SECRET"

    def test_get_secret_by_name_not_found(self, org_id, make_team):
        """Returns None for non-existent secret name."""
        team = make_team(org_id=org_id)

        found = SecretService.get_secret_by_name(team, "DOES_NOT_EXIST")

        assert found is None


# =============================================================================
# Audit Log Tests
# =============================================================================


@pytest.mark.django_db
class TestAuditLogs:
    """Tests for SecretService.get_audit_logs()"""

    def test_get_audit_logs_returns_all_events(
        self, org_id, make_team, make_secret, mock_aws_secrets_manager
    ):
        """Audit logs capture all secret lifecycle events."""
        team = make_team(org_id=org_id)
        secret = make_secret(team, name="AUDITED")

        # Rotate
        SecretService.rotate_secret(
            secret=secret,
            new_value="new-value-1234",
            rotated_by_id="user-123",
            rotated_by_name="Rotator",
        )

        # Disable
        SecretService.disable_secret(
            secret=secret,
            disabled_by_id="user-456",
            disabled_by_name="Disabler",
        )

        # Enable
        SecretService.enable_secret(
            secret=secret,
            enabled_by_id="user-789",
            enabled_by_name="Enabler",
        )

        logs = SecretService.get_audit_logs(secret)

        assert len(logs) == 4
        event_types = [log.event_type for log in logs]
        assert AuditEventType.CREATED in event_types
        assert AuditEventType.ROTATED in event_types
        assert AuditEventType.DISABLED in event_types
        assert AuditEventType.ENABLED in event_types

    def test_get_audit_logs_ordered_by_created_at_desc(
        self, org_id, make_team, make_secret, mock_aws_secrets_manager
    ):
        """Audit logs are ordered newest first."""
        team = make_team(org_id=org_id)
        secret = make_secret(team, name="ORDERED")

        SecretService.rotate_secret(
            secret=secret,
            new_value="new-value-1234",
            rotated_by_id="user-123",
            rotated_by_name="Rotator",
        )

        logs = SecretService.get_audit_logs(secret)

        # Most recent (ROTATED) should be first
        assert logs[0].event_type == AuditEventType.ROTATED
        assert logs[1].event_type == AuditEventType.CREATED

    def test_get_audit_logs_respects_limit(
        self, org_id, make_team, make_secret, mock_aws_secrets_manager
    ):
        """Audit log limit is respected."""
        team = make_team(org_id=org_id)
        secret = make_secret(team, name="LIMITED")

        # Create multiple events
        for i in range(5):
            SecretService.rotate_secret(
                secret=secret,
                new_value=f"value-{i}-1234",
                rotated_by_id="user-123",
                rotated_by_name="Rotator",
            )

        # Total logs: 1 (created) + 5 (rotated) = 6
        all_logs = SecretService.get_audit_logs(secret, limit=100)
        assert len(all_logs) == 6

        limited_logs = SecretService.get_audit_logs(secret, limit=3)
        assert len(limited_logs) == 3
