from rest_framework import serializers
from .models import QATicket
from .types import QAPriority, QAStatus
from services.types import TicketMedium

class QATicketSerializer(serializers.ModelSerializer):
    class Meta:
        model = QATicket
        fields = '__all__'

class QATicketWithTicketDataSerializer(serializers.Serializer):
    # QA Ticket fields
    id = serializers.CharField()
    agent_template_id = serializers.CharField()
    agent_id = serializers.CharField()
    ticket_id = serializers.CharField()
    ticket_medium = serializers.CharField()
    org_id = serializers.CharField()
    flagged_by_id = serializers.CharField(allow_null=True)
    reviewer_id = serializers.CharField(allow_null=True)
    reviewer_name = serializers.CharField(allow_null=True)
    assigned_at = serializers.DateTimeField(allow_null=True)
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()
    call_notes = serializers.CharField()
    priority = serializers.CharField()
    status = serializers.CharField()
    review_comments = serializers.CharField()
    
    # Associated ticket data (from Elasticsearch)
    ticket_data = serializers.DictField(required=False, allow_null=True)
    
    def to_representation(self, instance):
        # If instance is a dict (from get_all view), return it as is
        if isinstance(instance, dict):
            return instance
        # Otherwise, serialize the instance normally
        return super().to_representation(instance)

class QAAttributesSerializer(serializers.Serializer):
    reviewers = serializers.ListField(child=serializers.DictField())
    agents = serializers.ListField(child=serializers.DictField())
    statuses = serializers.ListField(child=serializers.CharField())
    priorities = serializers.ListField(child=serializers.CharField())

class QAUpdateSerializer(serializers.Serializer):
    reviewer_id = serializers.CharField(required=False, allow_null=True)
    reviewer_name = serializers.CharField(required=False, allow_null=True)
    call_notes = serializers.CharField(required=False, allow_blank=True)
    priority = serializers.ChoiceField(choices=[choice.value for choice in QAPriority], required=False)
    status = serializers.ChoiceField(choices=[choice.value for choice in QAStatus], required=False)
    review_comments = serializers.CharField(required=False, allow_blank=True)
    is_giga_only = serializers.BooleanField(required=False)
    
    def validate_priority(self, value):
        if value and value not in [choice.value for choice in QAPriority]:
            raise serializers.ValidationError(f"Invalid priority: {value}")
        return value
    
    def validate_status(self, value):
        if value and value not in [choice.value for choice in QAStatus]:
            raise serializers.ValidationError(f"Invalid status: {value}")
        return value

class QACreateSerializer(serializers.Serializer):
    agent_id = serializers.CharField(required=True)
    ticket_id = serializers.CharField(required=True)
    ticket_medium = serializers.ChoiceField(choices=[choice.value for choice in TicketMedium], required=True)
    reviewer_id = serializers.CharField(required=False, allow_null=True)
    reviewer_name = serializers.CharField(required=False, allow_null=True)
    call_notes = serializers.CharField(required=False, allow_blank=True, default='')
    priority = serializers.ChoiceField(choices=[choice.value for choice in QAPriority], required=False, default=QAPriority.P1_IMPORTANT.value)
    status = serializers.ChoiceField(choices=[choice.value for choice in QAStatus], required=False, default=QAStatus.BACKLOG.value)
    review_comments = serializers.CharField(required=False, allow_blank=True, default='')
    is_giga_only = serializers.BooleanField(required=False, default=False) 