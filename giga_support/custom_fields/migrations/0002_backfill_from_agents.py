from django.db import migrations
import sys
import traceback


def backfill_custom_fields(apps, schema_editor):
    """Backfill custom fields from Agent.custom_fields JSONField to new attachment system.

    Strategy:
    - Process LIVE agent version for each template (currently serving traffic)
    - Create field definitions from fields in live versions
    - Create template-scoped attachments for each field

    This captures the current production configuration, avoiding historical/experimental fields.

    Migration best practice: Uses print() instead of Backend logger to avoid app imports.
    """
    Agent = apps.get_model('agents', 'Agent')
    AgentTemplate = apps.get_model('agents', 'AgentTemplate')
    CustomFieldDefinition = apps.get_model('custom_fields', 'CustomFieldDefinition')
    CustomFieldAttachment = apps.get_model('custom_fields', 'CustomFieldAttachment')

    stats = {
        'templates_processed': 0,
        'templates_with_live_version': 0,
        'definitions_created': 0,
        'attachments_created': 0,
        'templates_without_live': 0,
        'errors': 0,
    }

    # Iterate through all templates
    for tpl in AgentTemplate.objects.select_related('live_version').only(
        'id', 'org_id', 'live_version_id'
    ):
        stats['templates_processed'] += 1

        # Get the live version (currently serving traffic)
        if not tpl.live_version_id:
            stats['templates_without_live'] += 1
            continue

        try:
            live_agent = Agent.objects.only('id', 'custom_fields').get(id=tpl.live_version_id)
        except Agent.DoesNotExist:
            stats['templates_without_live'] += 1
            continue

        stats['templates_with_live_version'] += 1

        # Get custom fields from live agent
        fields = getattr(live_agent, 'custom_fields', None) or []
        if not isinstance(fields, list) or not fields:
            continue

        # Process each field in the live version
        for f in fields:
            try:
                fid = f.get('id')
                if not fid:
                    # Skip fields without ID; legacy data should have IDs
                    continue

                # Upsert definition (preserve id)
                defaults = {
                    'name': f.get('name', '')[:255],
                    'description': f.get('description', '') or '',
                    'field_type': f.get('field_type', 'string'),
                    'options': f.get('options') or None,
                    'examples': f.get('examples') or None,
                    'schema': f.get('schema') or None,
                    # Definition-level flags use model defaults (is_archived=False)
                }
                def_obj, created = CustomFieldDefinition.objects.update_or_create(
                    id=fid,
                    defaults=defaults,
                )
                if created:
                    stats['definitions_created'] += 1

                # Create template-scoped attachment (enabled=True)
                _, created = CustomFieldAttachment.objects.get_or_create(
                    custom_field_id=def_obj.id,
                    org_id=tpl.org_id,
                    agent_template_id=tpl.id,
                    defaults={
                        'enabled': True,
                    },
                )
                if created:
                    stats['attachments_created'] += 1

            except Exception as exc:
                stats['errors'] += 1
                # Log error without Backend logger (Django migration best practice)
                error_msg = (
                    f"ERROR: Backfill custom field failed for template={tpl.id}, "
                    f"org={tpl.org_id}, field_id={f.get('id')}, error={exc}\n"
                    f"Traceback: {traceback.format_exc()}"
                )
                print(error_msg, file=sys.stderr)
                continue

    # Print migration summary
    summary = (
        f"\n=== Custom Fields Migration Summary ===\n"
        f"Templates processed: {stats['templates_processed']}\n"
        f"Templates with live version: {stats['templates_with_live_version']}\n"
        f"Templates without live version (skipped): {stats['templates_without_live']}\n"
        f"Field definitions created: {stats['definitions_created']}\n"
        f"Attachments created: {stats['attachments_created']}\n"
        f"Errors encountered: {stats['errors']}\n"
        f"======================================="
    )
    print(summary)


class Migration(migrations.Migration):
    dependencies = [
        ('custom_fields', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(backfill_custom_fields, migrations.RunPython.noop),
    ]
