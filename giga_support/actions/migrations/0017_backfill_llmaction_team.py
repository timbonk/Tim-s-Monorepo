from django.db import migrations
import logging

logger = logging.getLogger(__name__)


def backfill_llm_action_team(apps, schema_editor):
    LLMAction = apps.get_model('actions', 'LLMAction')
    Team = apps.get_model('accounts', 'Team')

    org_to_default_team = {}
    for action in LLMAction.objects.filter(team__isnull=True).only('id', 'org_id', 'team_id'):
        try:
            org_id = action.org_id
            default_team = org_to_default_team.get(org_id)
            if default_team is None:
                default_team = Team.objects.filter(org_id=org_id, is_default=True).first()
                if default_team is None:
                    # Skip if no default team
                    continue
                org_to_default_team[org_id] = default_team
            action.team_id = default_team.id
            action.save(update_fields=['team'])
        except Exception as exc:
            logger.error(
                f"LLMAction team backfill failed for action %s (org %s): %s",
                action.id,
                action.org_id,
                exc,
            )


def reverse_noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("actions", "0016_llmaction_team"),
    ]

    operations = [
        migrations.RunPython(backfill_llm_action_team, reverse_noop)
    ]


