from django.contrib import admin
from .models import WebhookConfig

@admin.register(WebhookConfig)
class WebhookConfigAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'org_id', 'environment', 'message_role', 'created_at', 'updated_at')
    list_filter = ('environment', 'message_role')
    search_fields = ('id', 'name', 'org_id', 'user_id')
    readonly_fields = ('id', 'created_at', 'updated_at')
    fieldsets = (
        ('Basic Information', {
            'fields': ('id', 'name', 'description', 'org_id', 'user_id')
        }),
        ('Configuration', {
            'fields': ('environment', 'message_role')
        }),
        ('Webhook Endpoints', {
            'fields': ('send_message', 'escalate', 'close', 'dwr_sms'),
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
        }),
    )
