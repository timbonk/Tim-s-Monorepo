from django.contrib import admin
from notifications.models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ['id', 'title', 'type', 'category', 'priority', 'org_id', 'user_id', 'is_read', 'created_at']
    list_filter = ['type', 'category', 'priority', 'is_read', 'is_dismissed', 'created_at']
    search_fields = ['title', 'message', 'org_id', 'user_id', 'source_type', 'source_id']
    readonly_fields = ['id', 'created_at', 'read_at']
    date_hierarchy = 'created_at'
    ordering = ['-created_at']