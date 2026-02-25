"""
Rename model LLMAction → LLMActionVersion in Django state.

The DB table stays as 'actions_llmaction' (set via Meta.db_table),
so this migration issues no SQL — it only updates Django's internal
model registry.
"""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ('actions', '0021_llmaction_versioning_constraints'),
        # All agents migrations that reference 'actions.llmaction' must run
        # before the rename, otherwise fresh-DB migrations fail to resolve
        # the old model name.
        ('agents', '0200_update_agenttemplate_live_version'),
    ]

    operations = [
        # Pin the table name before renaming so RenameModel sees a custom
        # db_table and does not attempt a physical table rename.
        migrations.AlterModelTable(
            name='LLMAction',
            table='actions_llmaction',
        ),
        migrations.RenameModel(
            old_name='LLMAction',
            new_name='LLMActionVersion',
        ),
    ]
