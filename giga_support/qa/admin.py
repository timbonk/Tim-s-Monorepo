from django.contrib import admin
from .models import QATicket


@admin.register(QATicket)
class QATicketAdmin(admin.ModelAdmin):
    list_display = [
        'id',
        'ticket_id',
        'ticket_medium',
        'org_id',
        'agent_template_id',
        'agent_id',
        'reviewer_name',
        'priority',
        'status',
        'is_giga_only',
        'flagged_by_id',
        'created_at',
        'updated_at'
    ]
    
    list_filter = [
        'ticket_medium',
        'priority',
        'status',
        'is_giga_only',
        'org_id',
        'created_at',
        'updated_at'
    ]
    
    search_fields = [
        'id',
        'ticket_id',
        'agent_template_id',
        'agent_id',
        'reviewer_name',
        'flagged_by_id',
        'org_id'
    ]
    
    readonly_fields = [
        'id',
        'created_at',
        'updated_at'
    ]
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('id', 'ticket_id', 'ticket_medium', 'org_id')
        }),
        ('Agent Information', {
            'fields': ('agent_template_id', 'agent_id')
        }),
        ('Review Information', {
            'fields': ('reviewer_id', 'reviewer_name', 'assigned_at', 'is_giga_only')
        }),
        ('Content', {
            'fields': ('call_notes', 'priority', 'status', 'review_comments')
        }),
        ('Metadata', {
            'fields': ('flagged_by_id', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )
    
    ordering = ['-created_at']
    
    list_per_page = 50
