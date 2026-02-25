from integrations.models import WebhookConfig
from integrations.serializers import WebhookConfigSerializer
from django.core.exceptions import ObjectDoesNotExist, MultipleObjectsReturned
from integrations.types import Environment


class IntegrationsService:
    @staticmethod
    def get_all_webhook_configs(org_id: str, environment: Environment) -> dict:
        """
        Get all webhook configs for an organization, optionally filtered by environment.
        """
        webhook_configs = WebhookConfig.objects.filter(org_id=org_id, environment=environment)

        if len(webhook_configs) == 0:
            # Raise not found error if no webhook config is found
            raise ObjectDoesNotExist(f"No webhook config found for org_id={org_id} and environment={environment}")
        elif len(webhook_configs) > 1:
            # Raise error for multiple configs
            raise MultipleObjectsReturned(f"Expected one webhook config, but found {len(webhook_configs)} for org_id={org_id} and environment={environment}")
        
        # Return the first and only webhook config
        return WebhookConfigSerializer(webhook_configs[0]).data
