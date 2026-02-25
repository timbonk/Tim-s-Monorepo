from django.contrib import admin
from django.contrib import messages
from django.utils import timezone
from django.http import HttpResponse
import copy
import json
# fmt: off
from .models import (
    DashboardView,
    TicketsTableView,
    DashboardChart,
    ChartFilter,
    TicketsTableFilter,
    TicketSet,
    TicketItem,
    Insight,
    InsightRun,
    InsightRunItem,
    BillingSKU,
    get_insight_id,
)
# fmt: on
from qa.services.qa_dashboard_service import redeploy_qa_dashboard_charts, QA_DASHBOARD_VIEW_NAME
from services.types import TicketMedium

# Register your models here.

@admin.register(DashboardView)
class DashboardViewAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'org_id', 'ticket_medium', 'is_public', 'created_at')
    search_fields = ('name', 'org_id')
    list_filter = ('org_id', 'ticket_medium', 'is_public')
    actions = ['export_dashboard_data', 'redeploy_qa_charts']
    
    @admin.action(description="Export portable dashboard data (empty org/team references)")
    def export_dashboard_data(self, request, queryset):
        """Export portable dashboard data with org_id/team_id set to empty strings"""
        from agents.models import Agent, AgentTemplate
        
        views = list(queryset)
        org_ids = set(v.org_id for v in views)
        export_data = []
        
        # Helper to process fields: set org_id and team_id to empty string
        def portable_fields(obj):
            fields = {}
            for k, v in obj.__dict__.items():
                if k.startswith('_') or k == 'id':
                    continue
                # Set org_id and team_id and user_id to empty string for portability
                if k in ['org_id', 'team_id', 'user_id']:
                    fields[k] = ''
                else:
                    fields[k] = v
            return fields
        
        # Export Agent Templates (minimal fields only)
        agent_templates = AgentTemplate.objects.filter(org_id__in=org_ids, is_internal=False)
        for obj in agent_templates:
            export_data.append({
                'model': 'agents.AgentTemplate',
                'pk': str(obj.id),
                'fields': {
                    'name': obj.name,
                    'org_id': '',
                    'user_id': '',
                    'team_id': '',
                    'created_at': obj.created_at.isoformat() if obj.created_at else None,
                    'updated_at': obj.updated_at.isoformat() if obj.updated_at else None,
                }
            })
        
        # Export Agents (minimal fields only)
        template_ids = [t.id for t in agent_templates]
        agents = Agent.objects.filter(agent_template_id__in=template_ids)
        for obj in agents:
            export_data.append({
                'model': 'agents.Agent',
                'pk': str(obj.id),
                'fields': {
                    'agent_template_id': obj.agent_template_id,
                    'version': str(obj.version),
                    'created_at': obj.created_at.isoformat() if obj.created_at else None,
                    'updated_at': obj.updated_at.isoformat() if obj.updated_at else None,
                }
            })
        
        # Export Dashboard Views
        for obj in views:
            export_data.append({
                'model': 'analytics.DashboardView',
                'pk': str(obj.id),
                'fields': portable_fields(obj)
            })
        
        # Export Dashboard Charts
        view_ids = [v.id for v in views]
        charts = DashboardChart.objects.filter(view_id__in=view_ids)
        for obj in charts:
            export_data.append({
                'model': 'analytics.DashboardChart',
                'pk': str(obj.id),
                'fields': portable_fields(obj)
            })
        
        # Export Chart Filters
        chart_ids = [c.id for c in charts]
        filters = ChartFilter.objects.filter(chart_id__in=chart_ids)
        for obj in filters:
            export_data.append({
                'model': 'analytics.ChartFilter',
                'pk': str(obj.id),
                'fields': portable_fields(obj)
            })
        
        # Convert to JSON
        json_data = json.dumps(export_data, indent=2, default=str)
        
        # Create HTTP response with JSON file
        response = HttpResponse(json_data, content_type='application/json')
        filename = f"dashboard_export_portable.json"
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        
        self.message_user(
            request,
            f"Exported {len(export_data)} objects ({len(views)} views, {len(charts)} charts, {len(filters)} filters, {len(agents)} agents, {len(agent_templates)} templates)",
            messages.SUCCESS
        )
        
        return response
    
    @admin.action(description="Redeploy QA dashboard charts (delete and recreate)")
    def redeploy_qa_charts(self, request, queryset):
        """
        Redeploy QA dashboard charts for selected views.
        
        This deletes and recreates all charts in QA Review dashboard views,
        useful for migrating to new chart structures or applying backend changes.
        
        WARNING: This will delete ALL charts in the selected QA dashboard views,
        including rubric custom field charts. Rubric CF charts will need to be
        recreated separately.
        """
        # Filter to only QA Review views
        qa_views = queryset.filter(name=QA_DASHBOARD_VIEW_NAME)
        
        if not qa_views.exists():
            self.message_user(
                request,
                "No QA Review dashboard views selected. Please select QA Review views only.",
                messages.WARNING
            )
            return
        
        # Group by org/medium/team to redeploy
        redeployed_count = 0
        total_deleted = 0
        total_recreated = 0
        total_rubric_cf = 0
        
        for view in qa_views:
            ticket_medium_enum = TicketMedium(view.ticket_medium)
            team = view.team if hasattr(view, 'team') else None
            
            result = redeploy_qa_dashboard_charts(
                org_id=view.org_id,
                ticket_medium=ticket_medium_enum,
                team=team,
            )
            
            redeployed_count += 1
            total_deleted += result['deleted']
            total_recreated += result['recreated']
            total_rubric_cf += result['rubric_cf_recreated']
        
        self.message_user(
            request,
            f"Successfully redeployed {redeployed_count} QA dashboard view(s): "
            f"deleted {total_deleted} charts, recreated {total_recreated} base charts, "
            f"{total_rubric_cf} rubric CF charts.",
            messages.SUCCESS
        )

class TicketsTableFilterInline(admin.TabularInline):
    model = TicketsTableFilter
    extra = 1
    verbose_name = "Table Filter"
    verbose_name_plural = "Table Filters"

@admin.register(TicketsTableView)
class TicketsTableViewAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'org_id', 'ticket_medium', 'columns', 'is_public', 'created_at')
    search_fields = ('name', 'org_id')
    list_filter = ('ticket_medium', 'is_public')
    inlines = [TicketsTableFilterInline]

class ChartFilterInline(admin.TabularInline):
    model = ChartFilter
    extra = 1
    verbose_name = "Chart Filter"
    verbose_name_plural = "Chart Filters"

@admin.register(DashboardChart)
class DashboardChartAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'chart_type', 'view', 'get_org_id', 'created_at')
    search_fields = ('title', 'chart_type', 'view__org_id')
    list_filter = ('view__org_id', 'chart_type', 'is_show_legend', 'view')
    inlines = [ChartFilterInline]

    def get_org_id(self, obj):
        return obj.view.org_id if obj.view else None
    get_org_id.short_description = 'Org ID'

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        if 'view' in form.base_fields:
            form.base_fields['view'].queryset = DashboardView.objects.all()
            form.base_fields['view'].empty_label = "Select a view..."
            form.base_fields['view'].label_from_instance = lambda obj: f"{obj.name} (Org: {obj.org_id})"
        return form

# ---------------------------------------------------------------------------
# Insight Admin registration
# ---------------------------------------------------------------------------

class InsightRunItemInline(admin.TabularInline):
    model = InsightRunItem
    extra = 0
    verbose_name = "Insight Run Item"
    verbose_name_plural = "Insight Run Items"
    fields = ("title", "expected_improvement", "category", "improvement_direction", "created_at")
    readonly_fields = ("created_at",)

class InsightRunInline(admin.TabularInline):
    model = InsightRun
    extra = 0
    show_change_link = True
    verbose_name = "Insight Run"
    verbose_name_plural = "Insight Runs"

@admin.register(Insight)
class InsightAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "org_id",
        "ticket_medium",
        "is_active",
        "run_period",
        "created_at",
    )
    list_filter = ("ticket_medium", "is_active", "run_period")
    search_fields = ("name", "org_id")
    inlines = [InsightRunInline]

    actions = ["duplicate_insights"]

    @admin.action(description="Duplicate selected insights")
    def duplicate_insights(self, request, queryset):
        """Create a copy of each selected Insight, preserving all fields except the primary key.

        The new Insight will receive a freshly generated ID and its name will be suffixed with
        " (Copy)" to make it distinguishable from the original. Other timestamp fields are
        refreshed to the current time.
        """
        created_count = 0

        for insight in queryset:
            # Use shallow copy to clone the model instance
            insight_copy = copy.copy(insight)
            # Reset the primary key and ID so Django treats it as a new object
            insight_copy.pk = None
            insight_copy.id = get_insight_id()
            # Make the name distinguishable in the UI
            insight_copy.name = f"{insight_copy.name} (Copy)"
            # Refresh timestamps
            insight_copy.created_at = timezone.now()
            insight_copy.updated_at = timezone.now()
            insight_copy.save()
            created_count += 1

        self.message_user(request, f"Successfully duplicated {created_count} insight(s).", messages.SUCCESS)

@admin.register(InsightRun)
class InsightRunAdmin(admin.ModelAdmin):
    list_display = ("id", "insight", "created_at")
    list_filter = ("created_at",)
    search_fields = ("id", "insight__name")
    inlines = [InsightRunItemInline]

@admin.register(InsightRunItem)
class InsightRunItemAdmin(admin.ModelAdmin):
    list_display = ("title", "expected_improvement", "category", "improvement_direction", "created_at")
    list_filter = ("expected_improvement", "category", "improvement_direction")
    search_fields = ("title", "description")

class TicketItemInline(admin.TabularInline):
    model = TicketItem
    extra = 0
    fields = ('ticket_id', 'created_at')
    readonly_fields = ('created_at',)


@admin.register(TicketSet)
class TicketSetAdmin(admin.ModelAdmin):
    list_display = ("name", "org_id", "ticket_medium", "get_ticket_count", "created_by", "created_at")
    list_filter = ("ticket_medium", "created_at")
    search_fields = ("name", "org_id", "created_by")
    inlines = [TicketItemInline]
    
    def get_ticket_count(self, obj):
        return obj.items.count()
    get_ticket_count.short_description = 'Ticket Count'


@admin.register(TicketItem)
class TicketItemAdmin(admin.ModelAdmin):
    list_display = ("ticket_set", "ticket_id", "created_at")
    list_filter = ("created_at",)
    search_fields = ("ticket_id", "ticket_set__name")
    raw_id_fields = ("ticket_set",)

# ---------------------------------------------------------------------------
# Billing Admin registration
# ---------------------------------------------------------------------------

@admin.register(BillingSKU)
class BillingSKUAdmin(admin.ModelAdmin):
    list_display = (
        "sku_code",
        "name",
        "org_id",
        "ticket_medium",
        "unit_name",
        "price_usd_per_unit",
        "min_monthly_commitment_usd",
        "active",
        "query_key",
        "created_at",
    )
    list_filter = ("ticket_medium", "active", "org_id")
    search_fields = ("sku_code", "name", "org_id", "query_key")
    readonly_fields = ("id", "created_at", "updated_at")
    fieldsets = (
        ("Basic Information", {
            "fields": ("id", "sku_code", "name", "org_id")
        }),
        ("Ticket Configuration", {
            "fields": ("ticket_medium", "unit_name")
        }),
        ("Pricing", {
            "fields": ("price_usd_per_unit", "min_monthly_commitment_usd")
        }),
        ("Query Configuration", {
            "fields": ("query_key", "query_spec"),
            "classes": ("collapse",)  # Collapsed by default
        }),
        ("Status", {
            "fields": ("active",)
        }),
        ("Timestamps", {
            "fields": ("created_at", "updated_at"),
            "classes": ("collapse",)
        }),
    )
