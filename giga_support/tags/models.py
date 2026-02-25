from django.db import models
from django.db.models import UniqueConstraint
import uuid
from constants import TAG_ID_PREFIX, INTENT_ID_PREFIX

def get_tag_id():
    return f"{TAG_ID_PREFIX}{uuid.uuid4()}"

def get_intent_id():
    return f"{INTENT_ID_PREFIX}{uuid.uuid4()}"

class TicketTag(models.Model):
    id = models.CharField(primary_key=True, default=get_tag_id, editable=False)
    
    # Creator details
    org_id = models.CharField(max_length=255)
    user_id = models.CharField(max_length=255)

    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # Optional link to an intent bucket
    intent = models.ForeignKey(
        'TicketIntent',
        on_delete=models.PROTECT,
        related_name="tags",
    )
    
    class Meta:
        unique_together = ('org_id', 'name', 'intent')

    def __str__(self):
        return self.name

class TicketIntent(models.Model):
    id = models.CharField(primary_key=True, default=get_intent_id, editable=False)
    
    # Creator details
    org_id = models.CharField(max_length=255)
    user_id = models.CharField(max_length=255)

    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")

    # Optional scoping to an AgentTemplate; NULL means global intent.
    agent_template = models.ForeignKey(
        'agents.AgentTemplate',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="intents",
    )

    # Team scoping (nullable for backfill; will be set for all records via migration)
    team = models.ForeignKey(
        'accounts.Team',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='ticket_intents'
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        # Ensure unique name per template (or global).
        constraints = [
            # Unique within org + team + template scope (global is agent_template=NULL)
            UniqueConstraint(fields=["org_id", "team", "name", "agent_template"], name="uniq_intent_per_team_template")
        ]

    def __str__(self):
        return self.name
