from django.db import models

from agents.defaults import get_default_system_prompt_config
from .helpers import get_system_prompt_build_log_id


class SystemPromptBuildLog(models.Model):
    id = models.CharField(
        primary_key=True, default=get_system_prompt_build_log_id, editable=False
    )
    agent = models.ForeignKey('Agent', on_delete=models.CASCADE, related_name='system_prompt_build_logs')
    system_prompt = models.TextField()
    system_prompt_config = models.JSONField(default=get_default_system_prompt_config, null=True)
    policies_snapshot = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('-created_at',)

