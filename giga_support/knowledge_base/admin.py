from django.contrib import admin

from .models import KnowledgeBase, UrlConfig


class TaskInline(admin.TabularInline):
    model = KnowledgeBase.tasks.through
    extra = 0
    readonly_fields = ('task',)
    can_delete = False
    verbose_name = "Associated Task"
    verbose_name_plural = "Associated Tasks"

    def task(self, instance):
        task = instance.task
        return f"ID: {task.id} - Status: {task.status}"

@admin.register(KnowledgeBase)
class KnowledgeBaseAdmin(admin.ModelAdmin):
    list_display = ('name', 'created_at', 'updated_at', 'task_count', 'unfinished_tasks')
    search_fields = ('name', 'description')
    readonly_fields = ('id', 'created_at', 'updated_at', 'task_count', 'unfinished_tasks')
    inlines = [TaskInline]
    exclude = ('tasks',)

    def task_count(self, obj):
        return obj.tasks.count()
    task_count.short_description = 'Total Tasks'

    def unfinished_tasks(self, obj):
        count = obj.tasks.filter(status__in=['PROCESSING', 'STARTED']).count()
        return f"{count} pending" if count > 0 else "All completed"
    unfinished_tasks.short_description = 'Pending Tasks'

# Register UrlConfig with admin site
@admin.register(UrlConfig)
class UrlConfigAdmin(admin.ModelAdmin):
    list_display = (
        'url',
        'knowledge_base',
        'frequency',
        'sitemap_only',
        'max_urls',
        'created_at',
    )
    search_fields = (
        'url',
        'knowledge_base__name',
    )
    list_filter = ('frequency', 'sitemap_only')
    readonly_fields = ('created_at', 'updated_at')
