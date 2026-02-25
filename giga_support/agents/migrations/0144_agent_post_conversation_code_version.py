from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("agents", "0143_alter_sharedcodeversion_version_decimal"),
    ]

    operations = [
        migrations.AddField(
            model_name="agent",
            name="post_conversation_code_version",
            field=models.ForeignKey(
                to="agents.sharedcodeversion",
                on_delete=models.deletion.PROTECT,
                related_name="agents_post_conversation",
                null=True,
                blank=True,
            ),
        ),
    ]
