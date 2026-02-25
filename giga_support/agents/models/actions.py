from django.db import models

import uuid
from actions.models import LLMActionVersion


class AgentAction(models.Model):
    """
    Through model storing extra info about the relationship between an Agent and
    an LLMActionVersion — in particular, whether it's available to the LLM.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    agent = models.ForeignKey(
        'Agent',
        on_delete=models.CASCADE,
        related_name='agent_actions',
    )
    action = models.ForeignKey(
        LLMActionVersion,
        on_delete=models.CASCADE,
        related_name='agent_actions',
    )
    is_available_to_llm = models.BooleanField(default=True)

    class Meta:
        unique_together = ('agent', 'action')

    def __str__(self):
        return f"{self.agent} -> {self.action} (is_available={self.is_available_to_llm})"
