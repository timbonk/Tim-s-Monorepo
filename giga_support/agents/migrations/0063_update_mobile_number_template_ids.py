from django.db import migrations, models

def update_template_ids(apps, schema_editor):
    MobileNumbers = apps.get_model('agents', 'MobileNumbers')
    Agent = apps.get_model('agents', 'Agent')
    
    # Get all active mobile numbers that have an agent_id
    mobile_numbers = MobileNumbers.objects.filter(active=True).exclude(agent_id="")
    
    for mobile_number in mobile_numbers:
        # Try to get the agent and its template
        try:
            agent = Agent.objects.get(id=mobile_number.agent_id)
            # Set the agent_template_id from the agent's template
            mobile_number.agent_template_id = agent.agent_template.id
            mobile_number.save()
        except Agent.DoesNotExist:
            # If the agent doesn't exist, we can't get the template_id
            pass
        except Exception as e:
            print(f"Error updating mobile number {mobile_number.id}: {e}")

def reverse_func(apps, schema_editor):
    # No need to do anything when reversing this migration
    pass

class Migration(migrations.Migration):

    dependencies = [
        ('agents', '0062_agenttemplate_live_version'),  # Adjust this to the actual previous migration
    ]

    operations = [
        # First add the agent_template_id field to the table
        migrations.AddField(
            model_name='mobilenumbers',
            name='agent_template_id',
            field=models.CharField(max_length=100, default=""),
        ),
        # Then run the data migration to update the values
        migrations.RunPython(update_template_ids, reverse_func),
    ] 