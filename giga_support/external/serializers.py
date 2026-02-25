from typing import Optional

from rest_framework import serializers

from agents.models import AgentTemplate, Agent
from agents.types.base_types import AgentType
from .models import SlackRouting, Domain, EmailRouting


class SlackRouteConfigSerializer(serializers.Serializer):
    """Validates an agent selection for Slack routing.

    Ensures:
    - agent_template belongs to the org and is a CHAT agent
    - if agent_id provided, it belongs to the org and the same template
    """

    agent_template_id = serializers.CharField(required=True, allow_blank=False)
    agent_id = serializers.CharField(required=False, allow_blank=True, allow_null=True)

    def validate(self, attrs):
        org_id: str = self.context.get("org_id")
        if not org_id:
            raise serializers.ValidationError("org_id is required in context")

        agent_template_id: str = attrs.get("agent_template_id")
        agent_id: Optional[str] = attrs.get("agent_id")

        try:
            template: AgentTemplate = AgentTemplate.objects.get(id=agent_template_id, org_id=org_id)
        except AgentTemplate.DoesNotExist:
            raise serializers.ValidationError("Agent template not found")

        if template.agent_type != AgentType.CHAT.value:
            raise serializers.ValidationError("Agent is not a chat agent")

        agent: Optional[Agent] = None
        if agent_id:
            try:
                agent = Agent.objects.get(id=agent_id, agent_template__org_id=org_id)
            except Agent.DoesNotExist:
                raise serializers.ValidationError("Agent not found")

            if agent.agent_template_id != template.id:
                raise serializers.ValidationError("agent_id does not belong to the provided agent_template_id")

        # Stash resolved instances for the view to use
        attrs["agent_template"] = template
        attrs["agent"] = agent
        return attrs


class SlackRoutingSerializer(serializers.ModelSerializer):
    agent_template_name = serializers.SerializerMethodField()
    effective_agent_id = serializers.SerializerMethodField()

    class Meta:
        model = SlackRouting
        fields = (
            "id",
            "org_id",
            "team_id",
            "channel_id",
            "channel_name",
            "agent_template_id",
            "agent_template_name",
            "agent_id",
            "effective_agent_id",
            "updated_at",
        )

    def get_agent_template_name(self, obj: SlackRouting) -> Optional[str]:
        try:
            return getattr(obj.agent_template, "name", None)
        except Exception:
            return None

    def get_effective_agent_id(self, obj: SlackRouting) -> Optional[str]:
        try:
            if obj.agent_id:
                return obj.agent_id
            live = obj.agent_template.live_version
            return live.id if live else None
        except Exception:
            return None


class DomainSerializer(serializers.ModelSerializer):
    class Meta:
        model = Domain
        fields = (
            "id",
            "org_id",
            "team_id",
            "name",
            "provider",
            "provider_domain_id",
            "region",
            "status",
            "records",
            "capabilities",
            "custom_return_path",
            "receiving_mx",
            "verified_at",
            "last_synced_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "org_id",
            "team_id",
            "provider",
            "provider_domain_id",
            "status",
            "records",
            "capabilities",
            "verified_at",
            "last_synced_at",
            "created_at",
            "updated_at",
        )


class EmailRoutingSerializer(serializers.ModelSerializer):
    agent_template_name = serializers.SerializerMethodField()
    effective_agent_id = serializers.SerializerMethodField()
    domain_name = serializers.SerializerMethodField()

    # Accept ids on write; expose ids on read
    agent_template_id = serializers.CharField(write_only=True, required=True)
    agent_id = serializers.CharField(write_only=True, allow_null=True, allow_blank=True, required=False)
    domain_id = serializers.CharField(write_only=True, required=True)

    class Meta:
        model = EmailRouting
        fields = (
            "id",
            "org_id",
            "team_id",
            "email",
            "domain_id",
            "domain_name",
            "agent_template_id",
            "agent_template_name",
            "agent_id",
            "effective_agent_id",
            "from_address",
            "from_name",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "org_id",
            "created_at",
            "updated_at",
            "agent_template_name",
            "effective_agent_id",
            "domain_name",
        )

    def to_representation(self, instance: EmailRouting):
        data = super().to_representation(instance)
        # Expose persisted agent_template_id/agent_id on read
        data["agent_template_id"] = str(instance.agent_template_id)
        data["agent_id"] = str(instance.agent_id) if instance.agent_id else None
        data["domain_id"] = str(instance.domain_id) if instance.domain_id else None
        return data

    def validate_email(self, value: str) -> str:
        if not value:
            raise serializers.ValidationError("email is required")
        return value.strip().lower()

    def validate(self, attrs):
        org_id: str = self.context.get("org_id") or attrs.get("org_id")
        if not org_id:
            raise serializers.ValidationError("org_id is required")

        agent_template_id = attrs.get("agent_template_id")
        agent_id = attrs.get("agent_id")
        domain_id = attrs.get("domain_id")

        try:
            template: AgentTemplate = AgentTemplate.objects.get(id=agent_template_id, org_id=org_id)
        except AgentTemplate.DoesNotExist:
            raise serializers.ValidationError("Agent template not found for org")

        if template.agent_type != AgentType.MULTI_MODAL.value:
            raise serializers.ValidationError("Agent template must be a MULTI_MODAL agent")

        agent: Optional[Agent] = None
        if agent_id:
            try:
                agent = Agent.objects.get(id=agent_id, agent_template__org_id=org_id)
            except Agent.DoesNotExist:
                raise serializers.ValidationError("Agent not found for org")
            if agent.agent_template_id != template.id:
                raise serializers.ValidationError("agent_id does not belong to the provided agent_template_id")

        try:
            domain: Domain = Domain.objects.get(id=domain_id, org_id=org_id)
        except Domain.DoesNotExist:
            raise serializers.ValidationError("Domain not found for org")

        # Require domain to be verified before creating email routes
        if domain.status != "verified":
            raise serializers.ValidationError("Domain must be verified before creating email routes")

        # Optional team alignment check (team_id comes from context, set via X-Team-Id header)
        team_id = self.context.get("team_id")
        if getattr(domain, "team_id", None):
            if not team_id or str(team_id) != str(domain.team_id):
                raise serializers.ValidationError("team_id must match domain's team scope")

        # Enforce email domain matches domain.name
        if attrs.get("email") and "@" in attrs.get("email"):
            email_domain = attrs["email"].split("@")[-1].lower()
            if email_domain != domain.name.lower():
                raise serializers.ValidationError("email domain must match selected domain.name")

        attrs["agent_template"] = template
        attrs["agent"] = agent
        attrs["domain"] = domain
        attrs["org_id"] = org_id
        # Drop write-only IDs to prevent confusion downstream
        attrs.pop("agent_template_id", None)
        attrs.pop("agent_id", None)
        attrs.pop("domain_id", None)
        return attrs

    def get_agent_template_name(self, obj: EmailRouting) -> Optional[str]:
        try:
            return getattr(obj.agent_template, "name", None)
        except Exception:
            return None

    def get_effective_agent_id(self, obj: EmailRouting) -> Optional[str]:
        return obj.effective_agent_id

    def get_domain_name(self, obj: EmailRouting) -> Optional[str]:
        try:
            return getattr(obj.domain, "name", None)
        except Exception:
            return None
