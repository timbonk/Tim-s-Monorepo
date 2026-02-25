"""
Replace old unique_together and index with new partial UniqueConstraints
for SharedPolicyVersion, and make workspace non-nullable.
"""

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ('agents', '0191_sharedpolicyversion_versioning_data'),
    ]

    operations = [
        # 1. Remove old unique_together
        migrations.AlterUniqueTogether(
            name='sharedpolicyversion',
            unique_together=set(),
        ),
        # 2. Remove old index
        migrations.RemoveIndex(
            model_name='sharedpolicyversion',
            name='idx_sspv_tpl_ver',
        ),
        # 3. Add partial unique constraint: one draft per template+workspace
        migrations.AddConstraint(
            model_name='sharedpolicyversion',
            constraint=models.UniqueConstraint(
                fields=['template', 'workspace'],
                condition=models.Q(version__isnull=True),
                name='uq_spv_template_workspace_draft',
            ),
        ),
        # 4. Add partial unique constraint: unique version numbers per template+workspace
        migrations.AddConstraint(
            model_name='sharedpolicyversion',
            constraint=models.UniqueConstraint(
                fields=['template', 'workspace', 'version'],
                condition=models.Q(version__isnull=False),
                name='uq_spv_template_workspace_version',
            ),
        ),
        # 5. Make workspace non-nullable (all rows now have a workspace from data migration)
        migrations.AlterField(
            model_name='sharedpolicyversion',
            name='workspace',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='sharedpolicyversion_set',
                to='workspace.workspace',
            ),
        ),

        migrations.AlterField(
            model_name='sharedpolicyversion',
            name='content_hash',
            field=models.CharField(blank=True, help_text='SHA-256 hash of semantic content', max_length=64),
        ),
        migrations.AlterField(
            model_name='sharedpolicyversion',
            name='published_at',
            field=models.DateTimeField(blank=True, help_text='When this version was committed', null=True),
        ),
        migrations.AlterField(
            model_name='sharedpolicyversion',
            name='workspace',
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='%(class)s_set', to='workspace.workspace'),
        ),
    ]
