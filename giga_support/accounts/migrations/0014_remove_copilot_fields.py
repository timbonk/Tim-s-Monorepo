# Generated manually for copilot cleanup

from django.db import migrations


def remove_copilot_fields(apps, schema_editor):
    """
    Remove copilot_secret and copilot_template_id fields from all OrgConfig records' config_data.
    These fields are no longer used and should be cleaned up from the database.
    """
    OrgConfig = apps.get_model('accounts', 'OrgConfig')
    updated_count = 0
    for config in OrgConfig.objects.all():
        if not config.config_data:
            continue
        
        updated = False
        if 'copilot_secret' in config.config_data:
            del config.config_data['copilot_secret']
            updated = True
        if 'copilot_template_id' in config.config_data:
            del config.config_data['copilot_template_id']
            updated = True
        
        if updated:
            config.save(update_fields=['config_data'])
            updated_count += 1
    
    print(f"Removed copilot fields from {updated_count} OrgConfig record(s)")


def reverse_remove_copilot_fields(apps, schema_editor):
    """
    No-op reverse migration since we don't want to restore the copilot fields
    """
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0013_drop_internal_chat"),
    ]

    operations = [
        migrations.RunPython(
            remove_copilot_fields,
            reverse_remove_copilot_fields
        ),
    ]

