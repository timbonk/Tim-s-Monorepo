"""
Seed default billing SKUs for existing organizations.

Creates three default SKUs for each organization:
- voice_call: Total calls count (card only, no price)
- voice_minute: Billed minutes with ceiling (card only, no price)
- sms_outbound: Successful SMS sent (card only, no price)
"""

from django.db import migrations
from services.types import TicketMedium


def seed_default_skus(apps, schema_editor):
    """Create default billing SKUs for all existing organizations."""
    BillingSKU = apps.get_model('analytics', 'BillingSKU')
    OrgConfig = apps.get_model('accounts', 'OrgConfig')

    # Get all organization IDs
    org_ids = OrgConfig.objects.values_list('org_id', flat=True)

    default_skus = [
        {
            "sku_code": "voice_call",
            "name": "Voice Calls",
            "ticket_medium": TicketMedium.VOICE,
            "unit_name": "calls",
            "price_usd_per_unit": None,
            "active": True,
            "query_key": "voice_calls_count",
            "query_spec": {
                "medium": TicketMedium.VOICE,
                "time_field": "created_at",
                "must": [
                    {"term": {"environment": "prod"}}
                ],
                "aggregator": {
                    "type": "count"
                },
                "requires_team_scope": True
            }
        },
        {
            "sku_code": "voice_minute",
            "name": "Voice Minutes",
            "ticket_medium": TicketMedium.VOICE,
            "unit_name": "minutes",
            "price_usd_per_unit": None,
            "active": True,
            "query_key": "voice_minutes_ceil_sum",
            "query_spec": {
                "medium": TicketMedium.VOICE,
                "time_field": "created_at",
                "must": [
                    {"term": {"environment": "prod"}}
                ],
                "aggregator": {
                    "type": "sum_script",
                    "script": "Math.ceil((doc.containsKey('duration_seconds') && !doc['duration_seconds'].empty ? doc['duration_seconds'].value : 0) / 60.0)"
                },
                "requires_team_scope": True
            }
        },
        {
            "sku_code": "sms_outbound",
            "name": "Outbound SMS",
            "ticket_medium": TicketMedium.VOICE,
            "unit_name": "messages",
            "price_usd_per_unit": None,
            "active": True,
            "query_key": "sms_sent_count",
            "query_spec": {
                "medium": TicketMedium.VOICE,
                "time_field": "tool_logs_v2.timestamp",
                "nested_path": "tool_logs_v2",
                "must": [
                    {"term": {"tool_logs_v2.name": "send_sms"}},
                    {"term": {"tool_logs_v2.success": True}},
                    {"term": {"environment": "prod"}}
                ],
                "aggregator": {
                    "type": "value_count",
                    "field": "tool_logs_v2.name"
                },
                "requires_team_scope": True
            }
        }
    ]

    created_count = 0
    skipped_count = 0

    for org_id in org_ids:
        for sku_template in default_skus:
            sku_code = sku_template["sku_code"]

            # Check if SKU already exists for this org
            if BillingSKU.objects.filter(org_id=org_id, sku_code=sku_code).exists():
                skipped_count += 1
                continue

            # Create SKU for this organization
            try:
                sku_data = {**sku_template, "org_id": org_id}
                BillingSKU.objects.create(**sku_data)
                created_count += 1
            except Exception as e:
                # Handle any other integrity errors gracefully
                print(f"Skipped creating SKU {sku_code} for org {org_id}: {str(e)}")
                skipped_count += 1

    print(f"Created {created_count} default billing SKUs (skipped {skipped_count} existing)")


def reverse_seed_skus(apps, schema_editor):
    """Remove default billing SKUs."""
    BillingSKU = apps.get_model('analytics', 'BillingSKU')

    # Delete default SKUs
    BillingSKU.objects.filter(
        sku_code__in=['voice_call', 'voice_minute', 'sms_outbound']
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('analytics', '0060_alter_dashboardchart_filter_expression_billingsku'),
    ]

    operations = [
        migrations.RunPython(seed_default_skus, reverse_seed_skus),
    ]
