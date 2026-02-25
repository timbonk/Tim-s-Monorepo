from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0018_disable_git_sync_for_github_migration'),
    ]

    operations = [
        migrations.AddField(
            model_name='orgconfig',
            name='github_installation_id_secret_name',
            field=models.CharField(
                blank=True,
                help_text='Secret key name for org-specific GitHub App installation ID (e.g., GITHUB_INSTALLATION_ID_<org_id>)',
                max_length=100,
                null=True,
            ),
        ),
    ]
