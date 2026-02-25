import uuid
from enum import StrEnum

from uuid_utils import uuid7
from django.db import models


class SecretStatus(StrEnum):
    ACTIVE = 'active'
    DISABLED = 'disabled'


class AuditEventType(StrEnum):
    CREATED = 'created'
    ROTATED = 'rotated'
    DISABLED = 'disabled'
    ENABLED = 'enabled'


def get_secret_id():
    return f"secret_{str(uuid.uuid4())}"


def get_secret_audit_log_id():
    # uuid_utils.uuid7() returns uuid_utils.UUID, but Django's UUIDField
    # expects stdlib uuid.UUID. Convert via bytes for compatibility.
    return uuid.UUID(bytes=uuid7().bytes)


class TeamSecret(models.Model):
    """Team-scoped secret metadata. Actual values are stored in AWS Secrets Manager."""

    id = models.CharField(primary_key=True, default=get_secret_id, max_length=100, editable=False)
    team = models.ForeignKey('accounts.Team', on_delete=models.PROTECT, related_name='secrets')
    org_id = models.CharField(max_length=100)  # Denormalized from team.org_id
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    aws_secret_arn = models.CharField(max_length=512, unique=True)
    status = models.CharField(max_length=20, choices=[(s, s) for s in SecretStatus], default=SecretStatus.ACTIVE)
    # Last 4 characters of the secret value for identification (e.g., "...x7Kf")
    value_hint = models.CharField(max_length=10, blank=True, default="")

    # Creation audit
    created_by_id = models.CharField(max_length=255)
    created_by_name = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('team', 'name')
        indexes = [
            models.Index(fields=['team', 'status'], name='teamsecret_team_status_idx'),
        ]

    def __str__(self):
        return f"{self.name} ({self.team.name})"


class ImmutableAuditLogQuerySet(models.QuerySet):
    """QuerySet that enforces immutability by blocking update and delete operations."""

    def update(self, **kwargs):
        raise ValueError("SecretAuditLog records are immutable and cannot be modified")

    def bulk_update(self, objs, fields, batch_size=None):
        raise ValueError("SecretAuditLog records are immutable and cannot be modified")

    def delete(self):
        raise ValueError("SecretAuditLog records are immutable and cannot be deleted")


class ImmutableAuditLogManager(models.Manager):
    """Manager that returns ImmutableAuditLogQuerySet for all queries."""

    def get_queryset(self):
        return ImmutableAuditLogQuerySet(self.model, using=self._db)

class SecretAuditLog(models.Model):
    """Immutable audit trail for secret operations.

    This model enforces append-only semantics:
    - Records can only be created, never updated or deleted
    - Bulk operations (QuerySet.update/delete) are blocked by ImmutableAuditLogManager
    - Single-instance operations (save/delete) are blocked by method overrides
    - Cascade deletes are blocked by PROTECT on the secret foreign key
    """

    id = models.UUIDField(primary_key=True, default=get_secret_audit_log_id, editable=False)
    secret = models.ForeignKey(TeamSecret, on_delete=models.PROTECT, related_name='audit_logs')
    event_type = models.CharField(max_length=10, choices=[(e, e) for e in AuditEventType])
    performed_by_id = models.CharField(max_length=255)
    performed_by_name = models.CharField(max_length=255)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = ImmutableAuditLogManager()

    class Meta:
        indexes = [
            models.Index(fields=['secret', 'event_type'], name='secretaudit_secret_event_idx'),
            models.Index(fields=['created_at'], name='secretaudit_created_idx'),
        ]
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        # Allow creation (no pk yet, or pk doesn't exist in DB)
        if self.pk and SecretAuditLog.objects.filter(pk=self.pk).exists():
            raise ValueError("SecretAuditLog records are immutable and cannot be modified")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("SecretAuditLog records are immutable and cannot be deleted")

    def __str__(self):
        return f"{self.event_type} on {self.secret.name} by {self.performed_by_name}"
