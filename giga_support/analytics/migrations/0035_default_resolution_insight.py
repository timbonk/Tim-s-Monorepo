from django.db import migrations


def add_default_resolution_rate_insights(apps, schema_editor):
    """Insert template Insight records for resolution-rate improvement.

    These serve as default insights for each ticket medium, mirroring the
    configuration that the jobs service uses when computing resolution-rate
    improvements (focus on transferred tickets, daily cadence).
    """

    Insight = apps.get_model("analytics", "Insight")

    description = (
        "Insight template that surfaces opportunities to reduce transfers and "
        "increase first-call/chat/email resolution. It analyses recently "
        "transferred tickets and clusters them to suggest improvements."
    )

    mediums = ["chat", "voice", "email"]

    # Helper to upsert an insight
    def upsert_insight(org_id: str, medium: str):
        name = f"Resolution Rate Improvement ({medium.capitalize()})"
        Insight.objects.update_or_create(
            org_id=org_id,
            name=name,
            ticket_medium=medium,
            defaults={
                "description": description,
                "ticket_filter_config": {
                    "type": "static",
                    "elastic_filter": {"status": ["transferred"]},
                },
                "sample_size": 3000,
                "is_active": False,
                "run_period": "daily",
            },
        )

    # 1. Global template insight (org_id="template")
    for medium in mediums:
        upsert_insight("template", medium)

    # 2. For every existing organization config
    OrgConfig = apps.get_model("accounts", "OrgConfig")
    for org in OrgConfig.objects.all():
        for medium in getattr(org, "ticket_mediums", mediums):
            upsert_insight(org.org_id, medium)


def remove_default_resolution_rate_insights(apps, schema_editor):
    Insight = apps.get_model("analytics", "Insight")
    Insight.objects.filter(org_id="template", name__startswith="Resolution Rate Improvement").delete()


class Migration(migrations.Migration):

    dependencies = [
        ("analytics", "0034_alter_insightrun_ticket_statistics"),
    ]

    operations = [
        migrations.RunPython(add_default_resolution_rate_insights, remove_default_resolution_rate_insights),
    ] 