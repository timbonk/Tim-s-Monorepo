from django.db import models
from accounts.models import Team
import uuid


class NotificationType(models.TextChoices):
    INFO = "info", "Info"
    SUCCESS = "success", "Success"
    WARNING = "warning", "Warning"
    ERROR = "error", "Error"
    TASK_COMPLETE = "task_complete", "Task Complete"
    SYSTEM_UPDATE = "system_update", "System Update"


class NotificationCategory(models.TextChoices):
    AGENT = "agent", "Agent"
    KNOWLEDGE_BASE = "knowledge_base", "Knowledge Base"
    ANALYTICS = "analytics", "Analytics"
    SYSTEM = "system", "System"
    INTEGRATION = "integration", "Integration"
    BILLING = "billing", "Billing"


class NotificationPriority(models.TextChoices):
    LOW = "low", "Low"
    MEDIUM = "medium", "Medium"
    HIGH = "high", "High"
    URGENT = "urgent", "Urgent"


class Notification(models.Model):
    # Primary key with custom prefix
    id = models.CharField(max_length=255, primary_key=True, editable=False)

    # Scoping
    org_id = models.CharField(max_length=255, db_index=True)
    team = models.ForeignKey(Team, on_delete=models.SET_NULL, null=True, blank=True)
    user_id = models.CharField(max_length=255, null=True, blank=True, db_index=True)  # null = org-wide

    # Content
    title = models.CharField(max_length=255)
    message = models.TextField()
    type = models.CharField(max_length=50, choices=NotificationType.choices)
    category = models.CharField(max_length=50, choices=NotificationCategory.choices)
    priority = models.CharField(max_length=50, choices=NotificationPriority.choices, default=NotificationPriority.MEDIUM)

    # Rich metadata
    metadata = models.JSONField(default=dict, blank=True)
    action_url = models.CharField(max_length=500, null=True, blank=True)
    action_label = models.CharField(max_length=100, null=True, blank=True)

    # Source tracking
    source_type = models.CharField(max_length=100)  # e.g., "test_suite_run", "signal_analysis"
    source_id = models.CharField(max_length=255, null=True, blank=True)

    # State
    is_read = models.BooleanField(default=False)
    is_dismissed = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'notifications'
        indexes = [
            models.Index(fields=['org_id', 'is_read', 'created_at'], name='notif_org_read_created_idx'),
            models.Index(fields=['user_id', 'is_read'], name='notif_user_read_idx'),
            models.Index(fields=['source_type', 'source_id'], name='notif_source_idx'),
        ]
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.id:
            self.id = f"notif_{uuid.uuid4().hex[:12]}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.title} - {self.org_id}"