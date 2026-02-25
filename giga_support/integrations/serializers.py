from rest_framework import serializers
from integrations.models import WebhookConfig
from integrations.types import WebhookEndpoint

class WebhookConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = WebhookConfig
        fields = '__all__'

    created_at = serializers.SerializerMethodField()
    updated_at = serializers.SerializerMethodField()

    def get_created_at(self, obj: WebhookConfig):
        return int(obj.created_at.timestamp() * 1000)

    def get_updated_at(self, obj: WebhookConfig):
        return int(obj.updated_at.timestamp() * 1000)
    
    def validate_send_message(self, send_message_config: dict):
        WebhookEndpoint.model_validate(send_message_config)
        return send_message_config
    
    def validate_escalate(self, escalate_config: dict):
        WebhookEndpoint.model_validate(escalate_config)
        return escalate_config
    
    def validate_receive_message(self, receive_message_config: dict):
        WebhookEndpoint.model_validate(receive_message_config)
        return receive_message_config
