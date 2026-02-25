from typing import Optional
from datetime import datetime
from django.db import models
from django.utils import timezone
from notifications.models import Notification, NotificationType, NotificationCategory, NotificationPriority
from accounts.models import Team, TeamMembership


class NotificationService:
    @staticmethod
    def _build_user_visibility_filter(user_id: str) -> models.Q:
        """
        Build a Q filter for notifications visible to a user.

        A notification is visible if:
        1. It's user-specific (user_id matches)
        2. It's org-wide (user_id is null AND team is null)
        3. It's team-wide (user_id is null AND team is in user's teams)

        Args:
            user_id: User ID

        Returns:
            Django Q filter object
        """
        # Get user's team memberships
        user_team_ids = list(
            TeamMembership.objects.filter(user_id=user_id)
            .values_list('team_id', flat=True)
        )

        # User-specific notifications
        q_filter = models.Q(user_id=user_id)

        # Org-wide notifications (no user, no team)
        q_filter |= models.Q(user_id__isnull=True, team__isnull=True)

        # Team-wide notifications (no user, team in user's teams)
        if user_team_ids:
            q_filter |= models.Q(user_id__isnull=True, team_id__in=user_team_ids)

        return q_filter
    @staticmethod
    def create_notification(
        org_id: str,
        title: str,
        message: str,
        type: NotificationType,
        category: NotificationCategory,
        source_type: str,
        source_id: Optional[str] = None,
        user_id: Optional[str] = None,  # None = org-wide
        team: Optional[Team] = None,
        priority: NotificationPriority = NotificationPriority.MEDIUM,
        metadata: dict = None,
        action_url: Optional[str] = None,
        action_label: Optional[str] = None,
        expires_at: Optional[datetime] = None
    ) -> Notification:
        """
        Generic notification creation method that can be called from anywhere.

        Args:
            org_id: Organization ID
            title: Notification title (max 255 chars)
            message: Notification message body
            type: Notification type (info, success, warning, error, task_complete, system_update)
            category: Notification category (agent, knowledge_base, analytics, system, integration, billing)
            source_type: Source type identifier (e.g., "test_suite_run", "signal_analysis", "kb_ingestion")
            source_id: Optional source entity ID
            user_id: Optional user ID (None for org-wide notifications)
            team: Optional Team object
            priority: Priority level (low, medium, high, urgent)
            metadata: Optional flexible metadata dictionary
            action_url: Optional URL to navigate to on click
            action_label: Optional button label for action
            expires_at: Optional expiration datetime

        Returns:
            Created Notification object
        """
        notification = Notification.objects.create(
            org_id=org_id,
            title=title,
            message=message,
            type=type,
            category=category,
            priority=priority,
            source_type=source_type,
            source_id=source_id,
            user_id=user_id,
            team=team,
            metadata=metadata or {},
            action_url=action_url,
            action_label=action_label,
            expires_at=expires_at
        )
        return notification

    @staticmethod
    def get_user_notifications(
        user_id: str,
        org_id: str,
        is_read: Optional[bool] = None,
        category: Optional[str] = None,
        priority: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
        include_total: bool = False
    ):
        """
        Query notifications for a specific user.

        Args:
            user_id: User ID to fetch notifications for
            org_id: Organization ID
            is_read: Optional filter for read/unread status
            category: Optional category filter
            priority: Optional priority filter
            limit: Maximum number of results
            offset: Offset for pagination
            include_total: If True, returns tuple of (notifications, total_count)

        Returns:
            QuerySet of Notification objects, or tuple of (QuerySet, int) if include_total=True
        """
        # Build visibility filter (includes team membership lookup)
        visibility_filter = NotificationService._build_user_visibility_filter(user_id)

        queryset = Notification.objects.filter(
            org_id=org_id,
            is_dismissed=False
        ).filter(visibility_filter)

        if is_read is not None:
            queryset = queryset.filter(is_read=is_read)

        if category:
            queryset = queryset.filter(category=category)

        if priority:
            queryset = queryset.filter(priority=priority)

        if include_total:
            total = queryset.count()
            return queryset[offset:offset + limit], total

        return queryset[offset:offset + limit]

    @staticmethod
    def get_unread_count(user_id: str, org_id: str) -> int:
        """
        Get count of unread notifications for a user.

        Args:
            user_id: User ID
            org_id: Organization ID

        Returns:
            Count of unread notifications
        """
        # Build visibility filter (includes team membership lookup)
        visibility_filter = NotificationService._build_user_visibility_filter(user_id)

        return Notification.objects.filter(
            org_id=org_id,
            is_read=False,
            is_dismissed=False
        ).filter(visibility_filter).count()

    @staticmethod
    def mark_as_read(notification_id: str, user_id: str, org_id: str) -> bool:
        """
        Mark a notification as read.

        Args:
            notification_id: Notification ID
            user_id: User ID (for verification)
            org_id: Organization ID (for verification)

        Returns:
            True if successful, False otherwise
        """
        # Build visibility filter (includes team membership lookup)
        visibility_filter = NotificationService._build_user_visibility_filter(user_id)

        notification = Notification.objects.filter(
            id=notification_id,
            org_id=org_id
        ).filter(visibility_filter).first()

        if notification:
            notification.is_read = True
            notification.read_at = timezone.now()
            notification.save(update_fields=['is_read', 'read_at'])
            return True
        return False

    @staticmethod
    def mark_all_as_read(user_id: str, org_id: str) -> int:
        """
        Mark all notifications as read for a user.

        Args:
            user_id: User ID
            org_id: Organization ID

        Returns:
            Number of notifications marked as read
        """
        # Build visibility filter (includes team membership lookup)
        visibility_filter = NotificationService._build_user_visibility_filter(user_id)

        count = Notification.objects.filter(
            org_id=org_id,
            is_read=False
        ).filter(visibility_filter).update(is_read=True, read_at=timezone.now())
        return count

    @staticmethod
    def dismiss_notification(notification_id: str, user_id: str, org_id: str) -> bool:
        """
        Dismiss a notification (soft delete).

        Args:
            notification_id: Notification ID
            user_id: User ID (for verification)
            org_id: Organization ID (for verification)

        Returns:
            True if successful, False otherwise
        """
        # Build visibility filter (includes team membership lookup)
        visibility_filter = NotificationService._build_user_visibility_filter(user_id)

        notification = Notification.objects.filter(
            id=notification_id,
            org_id=org_id
        ).filter(visibility_filter).first()

        if notification:
            notification.is_dismissed = True
            notification.save(update_fields=['is_dismissed'])
            return True
        return False