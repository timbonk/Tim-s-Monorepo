from django.db import migrations


def forwards(apps, schema_editor):
    DashboardView = apps.get_model('analytics', 'DashboardView')
    DashboardChart = apps.get_model('analytics', 'DashboardChart')
    ChartFilter = apps.get_model('analytics', 'ChartFilter')

    # Target QA views by name
    qa_views = DashboardView.objects.filter(name='QA Review')

    for view in qa_views:
        charts = DashboardChart.objects.filter(view=view, title='Hallucination Severity Trend')
        for chart in charts:
            # Load filters ordered by PK to reflect processing order
            filters = list(chart.chart_filters.all().order_by('id'))

            # Find existing filters
            cf_severity = next((f for f in filters if f.field == 'hallucination_severity'), None)
            cf_types = [f for f in filters if f.field == 'hallucination_type']

            # Deduplicate hallucination_type filters (keep the first if multiple)
            if len(cf_types) > 1:
                for extra in cf_types[1:]:
                    extra.delete()
                cf_types = cf_types[:1]

            # Capture current values (if any) and rebuild type/severity filters in canonical order
            # without creating 'created_at' and without touching it if present
            type_values = (cf_types[0].values if cf_types else []) or []
            sev_values = (cf_severity.values if cf_severity else []) or []

            # Remove existing type and severity filters to enforce order deterministically
            for f in cf_types:
                f.delete()
            if cf_severity:
                cf_severity.delete()

            # Recreate in order: hallucination_type (first), hallucination_severity (second, if it existed)
            ChartFilter.objects.create(chart=chart, field='hallucination_type', values=type_values)
            if sev_values is not None and (len(sev_values) > 0 or cf_severity is not None):
                ChartFilter.objects.create(chart=chart, field='hallucination_severity', values=sev_values)


def backwards(apps, schema_editor):
    # No-op: we don't attempt to restore original IDs/order
    pass


class Migration(migrations.Migration):

    # Rebased to follow 0064 (alter_chartfilter_add_hallucination_type)
    dependencies = [
        ("analytics", "0064_alter_chartfilter_add_hallucination_type"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
