import traceback

from django.contrib.auth.models import User
from rest_framework import serializers

from shared.schemas import OpenAIMessage
from logger import Backend

from .models import OrgConfig, Memory, MemoryConfig, Team, TeamMembership

class OrgConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrgConfig
        fields = '__all__'

class MemoryConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = MemoryConfig
        fields = '__all__'

class MemorySerializer(serializers.ModelSerializer):
    memory_config = MemoryConfigSerializer(read_only=True)
    
    class Meta:
        model = Memory
        fields = '__all__'


# ---------------------------------------------------------------------------
# Team Serializers for Stage 1 Implementation  
# ---------------------------------------------------------------------------

class TeamSerializer(serializers.ModelSerializer):
    member_count = serializers.SerializerMethodField()

    class Meta:
        model = Team
        fields = ['id', 'name', 'description', 'is_default', 'created_at', 'member_count', 'git_sync_enabled']
    
    def get_member_count(self, obj):
        return obj.memberships.count()
    
    def validate_name(self, value: str):
        """Validate team name follows naming conventions"""
        if not value or len(value.strip()) < 2:
            raise serializers.ValidationError("Team name must be at least 2 characters")
        if len(value.strip()) > 100:
            raise serializers.ValidationError("Team name must be less than 100 characters")
        return value.strip()
    
    def validate_description(self, value: str):
        """Validate description length"""
        if value and len(value) > 500:
            raise serializers.ValidationError("Description must be less than 500 characters")
        return value

class TeamMembershipSerializer(serializers.ModelSerializer):
    team_name = serializers.CharField(source='team.name', read_only=True)
    
    class Meta:
        model = TeamMembership
        fields = ['id', 'team', 'team_name', 'user_id', 'user_name', 'user_email', 'created_at']

class TicketsTableViewSerializer(serializers.Serializer):
    """Serializer for TicketsTableView data"""
    id = serializers.CharField()
    name = serializers.CharField()
    ticket_medium = serializers.CharField()
    columns = serializers.ListField(child=serializers.CharField())
    primary_columns = serializers.ListField(child=serializers.CharField())
    filters = serializers.SerializerMethodField()
    
    def get_filters(self, obj):
        """Get the filter configuration from the model"""
        if hasattr(obj, 'filter_config'):
            return obj.filter_config
        return []