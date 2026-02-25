"""
Add versioning fields to SharedPolicyVersion.

Adds workspace FK, content_hash, published_at, updated_at, and changes
version from IntegerField(NOT NULL) to PositiveIntegerField(NULL) to
support drafts (version=NULL).
"""

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ('agents', '0189_publish_orphan_drafts'),
        ('workspace', '0002_backfill_workspaces'),
    ]

    operations = [
        migrations.AddField(
            model_name='sharedpolicyversion',
            name='workspace',
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name='sharedpolicyversion_set',
                to='workspace.workspace',
            ),
        ),
        migrations.AddField(
            model_name='sharedpolicyversion',
            name='content_hash',
            field=models.CharField(blank=True, default='', max_length=64),
        ),
        migrations.AddField(
            model_name='sharedpolicyversion',
            name='published_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='sharedpolicyversion',
            name='updated_at',
            field=models.DateTimeField(auto_now=True),
        ),
        migrations.AlterField(
            model_name='sharedpolicyversion',
            name='version',
            field=models.PositiveIntegerField(
                blank=True,
                db_index=True,
                null=True,
                help_text='NULL for drafts, version number for committed versions',
            ),
        ),
    ]
