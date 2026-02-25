from django.contrib import admin, messages

from .models import Workspace


@admin.register(Workspace)
class WorkspaceAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'git_branch_name', 'team', 'org_id', 'is_default', 'last_synced_at', 'created_at')
    list_filter = ('is_default', 'created_at', 'org_id')
    search_fields = ('name', 'git_branch_name', 'org_id', 'team__name')
    readonly_fields = ('id', 'created_at', 'updated_at')
    raw_id_fields = ('team',)

    def delete_queryset(self, request, queryset):
        """Prevent bulk deletion of default workspaces via admin list view."""
        default_workspaces = queryset.filter(is_default=True)
        if default_workspaces.exists():
            names = ", ".join(ws.name for ws in default_workspaces[:5])
            messages.error(
                request,
                f"Cannot delete default workspace(s): {names}. "
                "Assign different workspace(s) as default first."
            )
            # Only delete non-default workspaces
            queryset = queryset.filter(is_default=False)

        if queryset.exists():
            super().delete_queryset(request, queryset)
