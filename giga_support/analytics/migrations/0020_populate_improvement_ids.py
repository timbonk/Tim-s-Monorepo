from django.db import migrations
import uuid
from django.db.models import F, Q

def generate_ids(apps, schema_editor):
    # Get the models
    ResolutionRateImprovementRun = apps.get_model('analytics', 'ResolutionRateImprovementRun')
    ResolutionRateImprovementItem = apps.get_model('analytics', 'ResolutionRateImprovementItem')
    
    # Generate IDs for existing run records
    for run in ResolutionRateImprovementRun.objects.filter(Q(id__isnull=True) | Q(id='')):
        run.id = f"imprun_{uuid.uuid4()}"
        run.save()
    
    # Generate IDs for existing item records
    for item in ResolutionRateImprovementItem.objects.filter(Q(id__isnull=True) | Q(id='')):
        item.id = f"impitem_{uuid.uuid4()}"
        item.save()

class Migration(migrations.Migration):
    dependencies = [
        ('analytics', '0019_alter_resolutionrateimprovementitem_id_and_more'),
    ]

    operations = [
        migrations.RunPython(generate_ids, migrations.RunPython.noop),
    ]