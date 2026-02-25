from django.db import models
from django.db.models import Q


class ChatConfig(models.Model):
    """Chat-specific configuration for agents."""

    agent = models.OneToOneField(
        'Agent', on_delete=models.CASCADE, related_name='chat_settings'
    )
    # Realtime variable-store update config (feature-gated)
    realtime_variable_sync = models.BooleanField(default=False)

    # Stale session timeout: sessions with no activity beyond this threshold
    # will be automatically closed by the cleanup cron job.
    # null = disabled (session never auto-closes)
    stale_session_timeout_minutes = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="Minutes of inactivity after which a chat session is considered stale and auto-closed. null = disabled."
    )

    class Meta:
        indexes = [
            models.Index(
                fields=['stale_session_timeout_minutes'],
                name='chatconfig_stale_timeout_idx',
                condition=Q(stale_session_timeout_minutes__isnull=False),
            )
        ]
