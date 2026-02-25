import re

from rest_framework import serializers

from .models import SecretAuditLog, TeamSecret


class TeamSecretSerializer(serializers.ModelSerializer):
    """Response serializer for TeamSecret. NEVER includes secret values."""

    team_id = serializers.CharField(source="team.id", read_only=True)
    team_name = serializers.CharField(source="team.name", read_only=True)
    created_at = serializers.SerializerMethodField()
    updated_at = serializers.SerializerMethodField()

    class Meta:
        model = TeamSecret
        fields = [
            "id",
            "name",
            "description",
            "status",
            "value_hint",
            "team_id",
            "team_name",
            "created_by_id",
            "created_by_name",
            "created_at",
            "updated_at",
        ]

    def get_created_at(self, obj) -> int:
        """Return created_at as epoch milliseconds."""
        if obj.created_at:
            return int(obj.created_at.timestamp() * 1000)
        return 0

    def get_updated_at(self, obj) -> int:
        """Return updated_at as epoch milliseconds."""
        if obj.updated_at:
            return int(obj.updated_at.timestamp() * 1000)
        return 0


class SecretCreateSerializer(serializers.Serializer):
    """Input serializer for creating a secret."""

    name = serializers.CharField(max_length=100)
    value = serializers.CharField(write_only=True, max_length=65536)
    description = serializers.CharField(required=False, allow_blank=True, default="")

    def validate_name(self, value):
        """Validate secret name format.

        Name must:
        - Start with a letter
        - Contain only alphanumeric characters, underscores, and hyphens
        - Be 1-100 characters long
        """
        if not re.match(r"^[A-Za-z][A-Za-z0-9_-]{0,99}$", value):
            raise serializers.ValidationError(
                "Name must start with a letter and contain only alphanumeric characters, underscores, and hyphens"
            )
        return value


class SecretRotateSerializer(serializers.Serializer):
    """Input serializer for rotating a secret."""

    value = serializers.CharField(write_only=True, max_length=65536)


class SecretAuditLogSerializer(serializers.ModelSerializer):
    """Serializer for audit log entries."""

    created_at = serializers.SerializerMethodField()

    class Meta:
        model = SecretAuditLog
        fields = [
            "id",
            "event_type",
            "performed_by_id",
            "performed_by_name",
            "metadata",
            "created_at",
        ]

    def get_created_at(self, obj) -> int:
        """Return created_at as epoch milliseconds."""
        if obj.created_at:
            return int(obj.created_at.timestamp() * 1000)
        return 0
