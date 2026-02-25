from rest_framework import serializers
from services.types import TicketMedium, TicketFilter, GetTicketsResponse
from .models import (
    Insight,
    InsightRun,
    InsightRunItem,
    TicketSet,
    TicketItem,
)

# ---------------------------------------------------------------------------
# Insight serializers
# ---------------------------------------------------------------------------

class InsightRunItemSerializer(serializers.ModelSerializer):
    """Serializer for InsightRunItem model"""

    class Meta:
        model = InsightRunItem
        fields = [
            'id',
            'title',
            'description',
            'ticket_ids',
            'action_items',
            'expected_improvement',
            'category',
            'improvement_direction',
            'created_at',
        ]

class InsightRunSerializer(serializers.ModelSerializer):
    """Serializer for InsightRun model including nested items and insight metadata"""

    items = InsightRunItemSerializer(many=True, read_only=True)
    # Expose the parent Insight's name and ticket medium so the frontend
    # does not need an additional round-trip to fetch these details.
    insight_name = serializers.CharField(source="insight.name", read_only=True)
    ticket_medium = serializers.CharField(source="insight.ticket_medium", read_only=True)
    improvement_direction = serializers.CharField(source="insight.improvement_direction", read_only=True)

    class Meta:
        model = InsightRun
        fields = [
            'id',
            'insight',  # FK id
            'insight_name',
            'ticket_medium',
            'improvement_direction',
            'ticket_statistics',
            'noise_ticket_ids',
            'created_at',
            'items',
        ]

class CreateInsightRunSerializer(serializers.ModelSerializer):
    """Serializer for creating an InsightRun with nested InsightRunItems"""

    items = InsightRunItemSerializer(many=True)

    class Meta:
        model = InsightRun
        fields = [
            'insight',
            'ticket_statistics',
            'noise_ticket_ids',
            'items',
        ]

    def create(self, validated_data):
        items_data = validated_data.pop('items')

        # Validate and coerce ticket_statistics if provided as pydantic model
        ticket_stats = validated_data.get('ticket_statistics')
        # Ensure it's a dict for JSONField
        if ticket_stats is None:
            validated_data['ticket_statistics'] = {}

        run = InsightRun.objects.create(**validated_data)

        for item_data in items_data:
            # Inherit improvement_direction from the parent insight if not explicitly provided
            if 'improvement_direction' not in item_data:
                item_data['improvement_direction'] = run.insight.improvement_direction
            
            InsightRunItem.objects.create(insight_run=run, **item_data)

        return run

class InsightSerializer(serializers.ModelSerializer):
    """Full serializer for Insight model including nested runs (detail views)."""

    runs = InsightRunSerializer(many=True, read_only=True)
    is_amazon_connect = serializers.SerializerMethodField()

    class Meta:
        model = Insight
        fields = '__all__'

    def get_is_amazon_connect(self, obj):
        # Keep legacy behavior for detail endpoints
        return obj.is_amazon_connect


# Model fields for lightweight insight list queries (used by .only() in views)
INSIGHT_LIST_MODEL_FIELDS = (
    'id',
    'org_id',
    'team_id',  # Use team_id instead of team to avoid N+1 queries
    'name',
    'description',
    'ticket_medium',
    'sample_size',
    'run_period',
    'ticket_filter_config',
    'cluster_config',
    'is_active',
    'objective',
    'summarization_prompt',
    'agent_template_id',
    'improvement_direction',
    'created_at',
    'updated_at',
)


class InsightListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for insight listing endpoints.

    Intentionally excludes nested runs/items to keep payloads small while
    returning the fields required by the frontend and jobs orchestration.
    """

    is_amazon_connect = serializers.SerializerMethodField()
    team_id = serializers.SerializerMethodField()

    class Meta:
        model = Insight
        fields = (*INSIGHT_LIST_MODEL_FIELDS, 'is_amazon_connect')

    def get_is_amazon_connect(self, obj):
        # Use cached OrgConfig from context to avoid N+1 queries
        org_configs = self.context.get('org_configs', {})
        org_config = org_configs.get(obj.org_id)
        if org_config:
            return getattr(org_config, 'is_amazon_connect', False)
        # Fallback to property if context not provided (for backward compatibility)
        return obj.is_amazon_connect

    def get_team_id(self, obj):
        """Return team_id as string if present, avoiding N+1 queries by accessing team_id directly"""
        return str(obj.team_id) if obj.team_id else None


class CreateInsightSerializer(serializers.ModelSerializer):
    """Serializer for creating a new Insight"""

    class Meta:
        model = Insight
        # Explicitly list only the fields that should be settable by the API
        fields = [
            'org_id',
            'name',
            'description',
            'objective',
            'ticket_filter_config',
            'cluster_config',
            'ticket_medium',
            'sample_size',
            'run_period',
            'is_active',
            'agent_template_id',
            'improvement_direction',
        ]

# ---------------------------------------------------------------------------
# Ticket Set serializers
# ---------------------------------------------------------------------------

class TicketItemSerializer(serializers.ModelSerializer):
    """Serializer for TicketItem model"""
    
    class Meta:
        model = TicketItem
        fields = ['id', 'ticket_id', 'created_at']
        read_only_fields = ['id', 'created_at']


class TicketSetSerializer(serializers.ModelSerializer):
    """Serializer for TicketSet model"""
    
    ticket_count = serializers.SerializerMethodField()
    team_id = serializers.SerializerMethodField()
    
    class Meta:
        model = TicketSet
        fields = [
            'id',
            'name',
            'description',
            'ticket_medium',
            'ticket_count',
            'created_by',
            'created_at',
            'updated_at',
            'team_id',
        ]
        read_only_fields = ['id', 'created_by', 'created_at', 'updated_at']
    
    def get_ticket_count(self, obj):
        """Calculate ticket count from items relationship"""
        return obj.items.count()
    
    def get_team_id(self, obj):
        """Return team_id as string if present"""
        return str(obj.team_id) if obj.team_id else None
