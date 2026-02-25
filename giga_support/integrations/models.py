from django.db import models
import uuid
from constants import WEBHOOK_CONFIG_ID_PREFIX
from integrations.types import Environment, MessageRole

def get_webhook_config_id():
    return f"{WEBHOOK_CONFIG_ID_PREFIX}{uuid.uuid4()}"

class WebhookConfig(models.Model):
    ENVIRONMENT_CHOICES = [
        (Environment.PROD, Environment.PROD),
        (Environment.DEV, Environment.DEV),
    ]

    MESSAGE_ROLE_CHOICES = [
        (MessageRole.ASSISTANT, MessageRole.ASSISTANT),
        (MessageRole.GIGA, MessageRole.GIGA) # Only used by Zepto right now
    ]

    id = models.CharField(primary_key=True, default=get_webhook_config_id, editable=False)
    org_id = models.CharField(max_length=255)
    user_id = models.CharField(max_length=255)

    name = models.CharField(default="", blank=True, max_length=255)
    description = models.TextField(default="", blank=True)
    environment = models.CharField(max_length=50, choices=ENVIRONMENT_CHOICES, default=Environment.PROD)
    message_role = models.CharField(default=MessageRole.ASSISTANT, choices=MESSAGE_ROLE_CHOICES, max_length=100)

    # The API webhook configurations
    send_message = models.JSONField(null=True, blank=False) # Type: WebhookEndpoint
    escalate = models.JSONField(null=True, blank=True) # Type: WebhookEndpoint
    close = models.JSONField(null=True, blank=True) # Type: WebhookEndpoint
    dwr_sms = models.JSONField(null=True, blank=True) # Type: WebhookEndpoint - for SMS DWR responses

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name
