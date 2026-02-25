from rest_framework import serializers
from notifications.models import Notification
from django.utils import timezone


class NotificationSerializer(serializers.ModelSerializer):
    time_ago = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = [
            'id',
            'org_id',
            'team',
            'user_id',
            'title',
            'message',
            'type',
            'category',
            'priority',
            'metadata',
            'action_url',
            'action_label',
            'source_type',
            'source_id',
            'is_read',
            'is_dismissed',
            'read_at',
            'expires_at',
            'created_at',
            'time_ago',
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Make all fields read-only since this serializer is only used for display
        for field in self.fields.values():
            field.read_only = True

    def get_time_ago(self, obj):
        """
        Generate human-readable time ago string.
        """
        now = timezone.now()
        diff = now - obj.created_at

        seconds = diff.total_seconds()

        if seconds < 60:
            return "just now"
        elif seconds < 3600:
            minutes = int(seconds / 60)
            return f"{minutes}m ago" if minutes > 1 else "1m ago"
        elif seconds < 86400:
            hours = int(seconds / 3600)
            return f"{hours}h ago" if hours > 1 else "1h ago"
        elif seconds < 604800:
            days = int(seconds / 86400)
            return f"{days}d ago" if days > 1 else "1d ago"
        elif seconds < 2592000:
            weeks = int(seconds / 604800)
            return f"{weeks}w ago" if weeks > 1 else "1w ago"
        else:
            months = int(seconds / 2592000)
            return f"{months}mo ago" if months > 1 else "1mo ago"