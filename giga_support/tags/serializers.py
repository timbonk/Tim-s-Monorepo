from rest_framework import serializers

from .models import TicketTag
from .models import TicketIntent

class TicketTagSerializer(serializers.ModelSerializer):
    # Expose intent id for front-end consumption
    intent_id = serializers.SerializerMethodField()
    
    class Meta:
        model = TicketTag
        fields = '__all__'
        extra_kwargs = {
            'intent': {'write_only': True, 'required': False},  # prevent duplicate exposure
        }
    
    created_at = serializers.SerializerMethodField()
    updated_at = serializers.SerializerMethodField()
    
    def get_created_at(self, obj: TicketTag):
        return int(obj.created_at.timestamp() * 1000)
    
    def get_updated_at(self, obj: TicketTag):
        return int(obj.updated_at.timestamp() * 1000)

    def get_intent_id(self, obj: TicketTag):
        return obj.intent.id if obj.intent else None

# Serializer for ticket intents
class TicketIntentSerializer(serializers.ModelSerializer):
    # Expose agent_template_id for front-end / service consumers
    agent_template_id = serializers.SerializerMethodField()
    # Expose team_id for reads
    team_id = serializers.SerializerMethodField()

    class Meta:
        model = TicketIntent
        fields = '__all__'
        extra_kwargs = {
            'agent_template': {
                'write_only': True,
                'required': False,
            },
            'team': {
                'write_only': True,
                'required': False,
            },
        }

    created_at = serializers.SerializerMethodField()
    updated_at = serializers.SerializerMethodField()

    def get_created_at(self, obj: TicketIntent):
        return int(obj.created_at.timestamp() * 1000)

    def get_updated_at(self, obj: TicketIntent):
        return int(obj.updated_at.timestamp() * 1000)

    def get_agent_template_id(self, obj: TicketIntent):
        return obj.agent_template_id

    def get_team_id(self, obj: TicketIntent):
        return obj.team_id
