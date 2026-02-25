from django.contrib import admin
from .models import Task

@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ('id', 'status', 'created_at', 'updated_at')
    list_filter = ('status',)
    search_fields = ('id', 'external_job_id')
    readonly_fields = ('id', 'created_at', 'updated_at', 'org_id', 'user_id')
    ordering = ('-created_at',)