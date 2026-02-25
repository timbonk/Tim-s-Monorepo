from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0016_memoryconfig_agent_id_memoryconfig_agent_template_id_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='team',
            name='github_repo_name',
            field=models.CharField(blank=True, max_length=100, null=True, unique=True),
        ),
    ]

