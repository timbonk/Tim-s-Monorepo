from django.db import migrations, models
import uuid

# Using a hard-coded prefix here to avoid external dependencies during migration
INTENT_ID_PREFIX = "intent_"


def generate_intent_id():
    return f"{INTENT_ID_PREFIX}{uuid.uuid4()}"


def forwards(apps, schema_editor):
    TicketTag = apps.get_model('tags', 'TicketTag')
    TicketIntent = apps.get_model('tags', 'TicketIntent')

    # Get list of organisations that currently have tags
    org_ids = TicketTag.objects.values_list('org_id', flat=True).distinct()

    for org_id in org_ids:
        # Use first tag to fetch user_id for creator reference (fallback '')
        first_tag = TicketTag.objects.filter(org_id=org_id).first()
        user_id = getattr(first_tag, 'user_id', '') if first_tag else ''

        # Create default intent 'General' if it doesn't exist
        intent, _ = TicketIntent.objects.get_or_create(
            org_id=org_id,
            name='Uncategorized',
            defaults={
                'user_id': user_id,
                'description': 'Default intent bucket',
            }
        )

        # Assign all existing tags without an intent to this default intent
        TicketTag.objects.filter(org_id=org_id, intent__isnull=True).update(intent=intent)


def backwards(apps, schema_editor):
    # On reverse, simply unset the intent field on TicketTag and delete created intents
    TicketTag = apps.get_model('tags', 'TicketTag')
    TicketIntent = apps.get_model('tags', 'TicketIntent')

    TicketTag.objects.update(intent=None)
    TicketIntent.objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ('tags', '0002_rename_tag_tickettag'),
    ]

    operations = [
        # Create TicketIntent model
        migrations.CreateModel(
            name='TicketIntent',
            fields=[
                ('id', models.CharField(primary_key=True, default=generate_intent_id, editable=False, max_length=255, serialize=False)),
                ('org_id', models.CharField(max_length=255)),
                ('user_id', models.CharField(max_length=255)),
                ('name', models.CharField(max_length=255)),
                ('description', models.TextField(blank=True, default='')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'unique_together': {('org_id', 'name')},
            },
        ),
        # Add intent field initially nullable so we can populate defaults
        migrations.AddField(
            model_name='tickettag',
            name='intent',
            field=models.ForeignKey(null=True, blank=True, to='tags.TicketIntent', on_delete=models.PROTECT, related_name='tags'),
        ),
        migrations.RunPython(forwards, backwards),
        # Now make the field non-nullable
        migrations.AlterField(
            model_name='tickettag',
            name='intent',
            field=models.ForeignKey(to='tags.TicketIntent', on_delete=models.PROTECT, related_name='tags'),
        ),
    ] 