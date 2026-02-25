"""Tests for SecretAuditLog immutability enforcement.

Validates that audit logs are truly append-only:
- New records can be created
- Existing records cannot be updated (via save or QuerySet.update)
- Records cannot be deleted (via delete or QuerySet.delete)
- Cascade deletes are blocked (PROTECT on FK)
"""

import pytest
from django.db.models import ProtectedError

from credentials.models import AuditEventType, SecretAuditLog, TeamSecret


# =============================================================================
# Create Audit Log Tests (should work)
# =============================================================================


@pytest.mark.django_db
class TestAuditLogCreate:
    """Tests that creating audit logs still works."""

    def test_create_audit_log_success(self, org_id, make_team, make_secret):
        """New audit logs can be created normally."""
        team = make_team(org_id=org_id)
        secret = make_secret(team, name="TEST_SECRET")

        # Create should work (this is what SecretService does)
        log = SecretAuditLog.objects.create(
            secret=secret,
            event_type=AuditEventType.ROTATED,
            performed_by_id="user-123",
            performed_by_name="Test User",
            metadata={"test": "data"},
        )

        assert log.pk is not None
        assert log.event_type == AuditEventType.ROTATED
        assert log.performed_by_name == "Test User"

    def test_create_multiple_audit_logs(self, org_id, make_team, make_secret):
        """Multiple audit logs can be created for the same secret."""
        team = make_team(org_id=org_id)
        secret = make_secret(team, name="MULTI_LOG")

        # Secret creation already made one log, create more
        for event_type in [AuditEventType.ROTATED, AuditEventType.DISABLED]:
            SecretAuditLog.objects.create(
                secret=secret,
                event_type=event_type,
                performed_by_id="user-123",
                performed_by_name="Test User",
            )

        # 1 from creation + 2 we added = 3
        assert SecretAuditLog.objects.filter(secret=secret).count() == 3


# =============================================================================
# Update Blocked Tests
# =============================================================================


@pytest.mark.django_db
class TestAuditLogUpdateBlocked:
    """Tests that updating audit logs is blocked."""

    def test_save_on_existing_record_raises(self, org_id, make_team, make_secret):
        """Calling save() on an existing audit log raises ValueError."""
        team = make_team(org_id=org_id)
        secret = make_secret(team, name="NO_UPDATE")

        # Get the audit log created by make_secret
        log = SecretAuditLog.objects.filter(secret=secret).first()
        original_event_type = log.event_type

        # Try to modify and save
        log.event_type = AuditEventType.DISABLED

        with pytest.raises(ValueError, match="immutable"):
            log.save()

        # Verify nothing changed in DB
        log.refresh_from_db()
        assert log.event_type == original_event_type

    def test_queryset_update_raises(self, org_id, make_team, make_secret):
        """QuerySet.update() raises ValueError."""
        team = make_team(org_id=org_id)
        secret = make_secret(team, name="NO_BULK_UPDATE")

        with pytest.raises(ValueError, match="immutable"):
            SecretAuditLog.objects.filter(secret=secret).update(
                performed_by_name="Hacker"
            )

    def test_queryset_update_all_raises(self, org_id, make_team, make_secret):
        """QuerySet.all().update() raises ValueError."""
        team = make_team(org_id=org_id)
        make_secret(team, name="NO_UPDATE_ALL")

        with pytest.raises(ValueError, match="immutable"):
            SecretAuditLog.objects.all().update(performed_by_name="Hacker")

    def test_bulk_update_raises(self, org_id, make_team, make_secret):
        """bulk_update() raises ValueError."""
        team = make_team(org_id=org_id)
        secret = make_secret(team, name="NO_BULK_UPDATE_METHOD")

        logs = list(SecretAuditLog.objects.filter(secret=secret))
        for log in logs:
            log.performed_by_name = "Hacker"

        with pytest.raises(ValueError, match="immutable"):
            SecretAuditLog.objects.bulk_update(logs, ["performed_by_name"])


# =============================================================================
# Delete Blocked Tests
# =============================================================================


@pytest.mark.django_db
class TestAuditLogDeleteBlocked:
    """Tests that deleting audit logs is blocked."""

    def test_delete_on_instance_raises(self, org_id, make_team, make_secret):
        """Calling delete() on an audit log instance raises ValueError."""
        team = make_team(org_id=org_id)
        secret = make_secret(team, name="NO_DELETE")

        log = SecretAuditLog.objects.filter(secret=secret).first()
        log_id = log.pk

        with pytest.raises(ValueError, match="immutable"):
            log.delete()

        # Verify record still exists
        assert SecretAuditLog.objects.filter(pk=log_id).exists()

    def test_queryset_delete_raises(self, org_id, make_team, make_secret):
        """QuerySet.delete() raises ValueError."""
        team = make_team(org_id=org_id)
        secret = make_secret(team, name="NO_BULK_DELETE")

        initial_count = SecretAuditLog.objects.filter(secret=secret).count()

        with pytest.raises(ValueError, match="immutable"):
            SecretAuditLog.objects.filter(secret=secret).delete()

        # Verify nothing was deleted
        assert SecretAuditLog.objects.filter(secret=secret).count() == initial_count

    def test_queryset_delete_all_raises(self, org_id, make_team, make_secret):
        """QuerySet.all().delete() raises ValueError."""
        team = make_team(org_id=org_id)
        make_secret(team, name="NO_DELETE_ALL")

        initial_count = SecretAuditLog.objects.count()

        with pytest.raises(ValueError, match="immutable"):
            SecretAuditLog.objects.all().delete()

        # Verify nothing was deleted
        assert SecretAuditLog.objects.count() == initial_count


# =============================================================================
# Cascade Delete Blocked Tests (PROTECT)
# =============================================================================


@pytest.mark.django_db
class TestCascadeDeleteBlocked:
    """Tests that deleting a secret with audit logs is blocked by PROTECT."""

    def test_delete_secret_with_audit_logs_raises_protected_error(
        self, org_id, make_team, make_secret
    ):
        """Deleting a TeamSecret that has audit logs raises ProtectedError."""
        team = make_team(org_id=org_id)
        secret = make_secret(team, name="PROTECTED_SECRET")

        # Verify audit log exists
        assert SecretAuditLog.objects.filter(secret=secret).exists()

        # Try to delete the secret - should be blocked by PROTECT
        with pytest.raises(ProtectedError):
            secret.delete()

        # Verify secret still exists
        assert TeamSecret.objects.filter(pk=secret.pk).exists()

    def test_queryset_delete_secret_with_audit_logs_raises(
        self, org_id, make_team, make_secret
    ):
        """QuerySet.delete() on TeamSecret with audit logs raises ProtectedError."""
        team = make_team(org_id=org_id)
        secret = make_secret(team, name="PROTECTED_QS")

        with pytest.raises(ProtectedError):
            TeamSecret.objects.filter(pk=secret.pk).delete()

        # Verify secret still exists
        assert TeamSecret.objects.filter(pk=secret.pk).exists()
