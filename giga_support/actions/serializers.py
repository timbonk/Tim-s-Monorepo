from typing import Any, Dict, List, Optional, Tuple

from rest_framework import serializers

from .models import LLMActionVersion, LLMActionTemplate
from agents.models import AgentAction
from shared.utils.pydantic_model_generator import generate_pydantic_model


class LLMActionDraftSerializer(serializers.Serializer):
    """Validates draft content fields before persistence.

    All fields are optional with no defaults so that partial payloads only
    include the fields explicitly provided — validated_data will not contain
    keys the caller omitted, preventing accidental overwrites of existing
    draft data during partial updates.
    """
    method = serializers.ChoiceField(choices=LLMActionVersion.METHOD_CHOICES, required=False)
    url = serializers.CharField(required=False, allow_blank=True)
    headers = serializers.ListField(required=False)
    input_schema = serializers.DictField(required=False)
    tested_fields = serializers.ListField(child=serializers.CharField(), required=False)

    def validate_headers(self, value: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        for i, item in enumerate(value):
            if not isinstance(item, dict):
                raise serializers.ValidationError(
                    f"headers[{i}] must be an object with 'key' and 'value' fields"
                )
            if 'key' not in item or 'value' not in item:
                raise serializers.ValidationError(
                    f"headers[{i}] must have 'key' and 'value' fields"
                )
        return value

    def validate_input_schema(self, value: Dict[str, Any]) -> Dict[str, Any]:
        if value.get('type') != 'object':
            raise serializers.ValidationError("input_schema.type must be 'object'")
        props = value.get('properties')
        if not isinstance(props, dict):
            raise serializers.ValidationError("input_schema.properties must be an object")
        try:
            generate_pydantic_model(value, "Schema")
        except Exception as e:
            raise serializers.ValidationError(f"Invalid input schema: {str(e)}")
        return value


class LLMActionVersionSerializer(serializers.ModelSerializer):
    """Serializer for LLMActionVersion rows (both draft and committed)."""
    published_at = serializers.SerializerMethodField()
    created_at = serializers.SerializerMethodField()
    updated_at = serializers.SerializerMethodField()

    class Meta:
        model = LLMActionVersion
        fields = (
            'id', 'version', 'method', 'url', 'headers', 'input_schema',
            'tested_fields', 'tested', 'content_hash',
            'published_at', 'created_at', 'updated_at',
        )

    def get_published_at(self, obj: LLMActionVersion) -> Optional[int]:
        return int(obj.published_at.timestamp() * 1000) if obj.published_at else None

    def get_created_at(self, obj: LLMActionVersion) -> int:
        return int(obj.created_at.timestamp() * 1000)

    def get_updated_at(self, obj: LLMActionVersion) -> int:
        return int(obj.updated_at.timestamp() * 1000)


class LLMActionTemplateListSerializer(serializers.ModelSerializer):
    """Minimal serializer for the actions list page."""
    versions_count = serializers.SerializerMethodField()
    updated_at = serializers.SerializerMethodField()

    class Meta:
        model = LLMActionTemplate
        fields = ('id', 'name', 'description', 'versions_count', 'updated_at')

    def _cached_versions(self, obj: LLMActionTemplate) -> Tuple[Optional[LLMActionVersion], List[LLMActionVersion]]:
        if not hasattr(obj, '_split_versions'):
            drafts: List[LLMActionVersion] = []
            committed: List[LLMActionVersion] = []
            for v in obj.versions.all():
                if v.version is None:
                    drafts.append(v)
                else:
                    committed.append(v)
            committed.sort(key=lambda v: v.version, reverse=True)
            obj._draft = drafts[0] if drafts else None
            obj._committed = committed
            obj._split_versions = True
        return obj._draft, obj._committed

    def get_versions_count(self, obj: LLMActionTemplate) -> int:
        _, committed = self._cached_versions(obj)
        return len(committed)

    def get_updated_at(self, obj: LLMActionTemplate) -> int:
        return int(obj.updated_at.timestamp() * 1000)


class LLMActionTemplateAttachSerializer(LLMActionTemplateListSerializer):
    """Serializer for the attach-actions modal — includes version summary with url."""
    has_draft = serializers.SerializerMethodField()
    latest_version_summary = serializers.SerializerMethodField()
    draft_method = serializers.SerializerMethodField()
    team_id = serializers.CharField(read_only=True, allow_null=True)
    created_at = serializers.SerializerMethodField()

    class Meta(LLMActionTemplateListSerializer.Meta):
        fields = LLMActionTemplateListSerializer.Meta.fields + (
            'org_id', 'team_id', 'user_id',
            'has_draft', 'latest_version_summary', 'draft_method',
            'created_at',
        )

    def get_has_draft(self, obj: LLMActionTemplate) -> bool:
        draft, _ = self._cached_versions(obj)
        return draft is not None

    def get_latest_version_summary(self, obj: LLMActionTemplate) -> Optional[Dict[str, str]]:
        _, committed = self._cached_versions(obj)
        if committed:
            return {'id': committed[0].id, 'method': committed[0].method, 'url': committed[0].url}
        return None

    def get_draft_method(self, obj: LLMActionTemplate) -> Optional[str]:
        draft, _ = self._cached_versions(obj)
        return draft.method if draft else None

    def get_created_at(self, obj: LLMActionTemplate) -> int:
        return int(obj.created_at.timestamp() * 1000)


class LLMActionTemplateSerializer(serializers.ModelSerializer):
    """Serializer for LLMActionTemplate with draft content and version metadata."""
    draft = serializers.SerializerMethodField()
    versions_count = serializers.SerializerMethodField()
    latest_version = serializers.SerializerMethodField()
    has_draft = serializers.SerializerMethodField()
    team_id = serializers.CharField(read_only=True, allow_null=True)
    created_at = serializers.SerializerMethodField()
    updated_at = serializers.SerializerMethodField()
    attachments_count = serializers.SerializerMethodField()

    class Meta:
        model = LLMActionTemplate
        fields = (
            'id', 'org_id', 'team_id', 'name', 'description', 'user_id',
            'draft', 'versions_count', 'latest_version', 'has_draft',
            'attachments_count',
            'created_at', 'updated_at',
        )

    def _cached_versions(self, obj: LLMActionTemplate) -> Tuple[Optional[LLMActionVersion], List[LLMActionVersion]]:
        """Return prefetched versions split into (draft, committed) lists.

        Uses .all() so Django's prefetch cache is honoured; filtering is
        done in Python to avoid extra DB queries per template.

        Callers must ensure versions are workspace-scoped via Prefetch
        before passing objects to this serializer.
        """
        if not hasattr(obj, '_split_versions'):
            drafts: List[LLMActionVersion] = []
            committed: List[LLMActionVersion] = []
            for v in obj.versions.all():
                if v.version is None:
                    drafts.append(v)
                else:
                    committed.append(v)
            committed.sort(key=lambda v: v.version, reverse=True)
            obj._draft = drafts[0] if drafts else None
            obj._committed = committed
            obj._split_versions = True
        return obj._draft, obj._committed

    def get_draft(self, obj: LLMActionTemplate) -> Optional[Dict[str, Any]]:
        draft, _ = self._cached_versions(obj)
        if draft:
            return LLMActionVersionSerializer(draft).data
        return None

    def get_versions_count(self, obj: LLMActionTemplate) -> int:
        _, committed = self._cached_versions(obj)
        return len(committed)

    def get_latest_version(self, obj: LLMActionTemplate) -> Optional[Dict[str, Any]]:
        _, committed = self._cached_versions(obj)
        if committed:
            return LLMActionVersionSerializer(committed[0]).data
        return None

    def get_has_draft(self, obj: LLMActionTemplate) -> bool:
        draft, _ = self._cached_versions(obj)
        return draft is not None

    def get_created_at(self, obj: LLMActionTemplate) -> int:
        return int(obj.created_at.timestamp() * 1000)

    def get_updated_at(self, obj: LLMActionTemplate) -> int:
        return int(obj.updated_at.timestamp() * 1000)

    def get_attachments_count(self, obj: LLMActionTemplate) -> int:
        """Count how many AgentActions reference any version of this template.

        Uses pre-computed counts from context['attachment_counts'] if available
        (batched in the view to avoid N+1 queries). Falls back to per-template
        query if context is not provided (e.g., single-object serialization).
        """
        # Use pre-computed counts from context if available (batched query)
        attachment_counts = self.context.get('attachment_counts')
        if attachment_counts is not None:
            return attachment_counts.get(str(obj.id), 0)

        # Fallback for single-object serialization (e.g., create/update responses)
        draft, committed = self._cached_versions(obj)
        version_ids = [v.id for v in committed]
        if draft:
            version_ids.append(draft.id)
        if not version_ids:
            return 0
        return AgentAction.objects.filter(action_id__in=version_ids).count()