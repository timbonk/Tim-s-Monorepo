from django.db import models

from .helpers import get_agent_transferable_to_relationship_id


class AgentTransferableToRelationship(models.Model):
    """
    Stores information about agent transfer relationships, including which agent
    can transfer to which other agent and metadata about the transfer.
    """

    id = models.CharField(
        primary_key=True, default=get_agent_transferable_to_relationship_id, editable=False
    )
    from_agent = models.ForeignKey(
        'Agent', on_delete=models.CASCADE, related_name='transferable_to_agents'
    )
    to_agent = models.ForeignKey(
        'Agent', on_delete=models.CASCADE, related_name='transferable_from_agents'
    )

    transfer_instructions = models.TextField()

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('from_agent', 'to_agent')

