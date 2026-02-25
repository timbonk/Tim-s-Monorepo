from rest_framework import serializers
from custom_fields.models import CustomFieldDefinition, CustomFieldAttachment


# ---------------------------------------------------------------------------
# Attachment meta (for nested attachments on a definition)
# ---------------------------------------------------------------------------

class AttachmentMetaSerializer(serializers.Serializer):
    attachment_id = serializers.CharField()
    enabled = serializers.BooleanField()
    scope = serializers.CharField()
    org_id = serializers.CharField()
    team_id = serializers.CharField(required=False, allow_null=True)
    team_name = serializers.CharField(required=False, allow_null=True)
    agent_template_id = serializers.CharField(required=False, allow_null=True)
    agent_id = serializers.CharField(required=False, allow_null=True)
    # Back-compat key for FE (duplicate of agent_template_name below when TEMPLATE scope)
    agent_name = serializers.CharField(required=False, allow_null=True)
    # New friendly label for AGENT scope
    agent_version_label = serializers.CharField(required=False, allow_null=True)
    # New key name for template label (keep old agent_name for now)
    agent_template_name = serializers.CharField(required=False, allow_null=True)

    def to_representation(self, instance: CustomFieldAttachment):
        tpl = instance.agent_template
        ag = instance.agent
        data = {
            'attachment_id': str(instance.id),
            'enabled': bool(instance.enabled),
            'scope': instance.scope,
            'org_id': instance.org_id,
            'team_id': str(instance.team_id) if instance.team_id else None,
            'team_name': getattr(instance.team, 'name', None) if instance.team_id else None,
            'agent_template_id': None,
            'agent_id': str(ag.id) if ag else None,
            'agent_name': None,  # back-compat (TEMPLATE only)
            'agent_template_name': None,  # new key for template name
            'agent_version_label': None,  # new key for agent-friendly label
        }

        # TEMPLATE scope metadata
        if tpl is not None and ag is None:
            data['agent_template_id'] = str(tpl.id)
            # keep old key for now to avoid FE breakage
            data['agent_name'] = getattr(tpl, 'name', None)
            data['agent_template_name'] = getattr(tpl, 'name', None)

        # AGENT scope metadata
        if ag is not None and tpl is None:
            # include template id via agent relation
            try:
                atpl = ag.agent_template
                data['agent_template_id'] = str(atpl.id) if atpl else None
                version_val = getattr(ag, 'version', None)
                name_val = getattr(atpl, 'name', None) if atpl else None
                if version_val is not None:
                    # Friendly: v{version} — {template name or template id}
                    label_suffix = name_val or (str(atpl.id) if atpl else str(ag.id))
                    data['agent_version_label'] = f"v{version_val} — {label_suffix}"
            except Exception:
                # best-effort; leave fields as None on failure
                pass

        return data


# ---------------------------------------------------------------------------
# Definition-level serializer with nested attachments (preferred shape)
# ---------------------------------------------------------------------------

class CustomFieldDefinitionWithAttachmentsSerializer(serializers.ModelSerializer):
    attachments = serializers.SerializerMethodField()

    class Meta:
        model = CustomFieldDefinition
        fields = (
            'id', 'name', 'description', 'field_type',
            'options', 'examples', 'schema',
            'premium_system_prompt',
            'premium_user_message',
            'llm_model_config',
            'is_premium',
            'is_message_level',
            'is_computed',
            'used_in_rubrics',
            'is_archived',
            'created_at', 'updated_at', 'attachments'
        )
        read_only_fields = ('created_at', 'updated_at')

    def get_attachments(self, obj: CustomFieldDefinition):
        siblings_map = self.context.get('attachments_by_cf') or {}
        siblings = siblings_map.get(obj.id, [])
        return AttachmentMetaSerializer(siblings, many=True, context=self.context).data
