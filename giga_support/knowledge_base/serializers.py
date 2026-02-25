from rest_framework import serializers
from .models import KnowledgeBase, KBDocumentAuditLog, UrlConfig
from tasks.models import Task
from tasks.serializers import TaskSerializer
from knowledge_base.types import KnowledgeBaseDocumentFilter, KnowledgeBaseSortFields
from services.types import SortOrder
from clients.elastic import elastic_client

class UrlConfigBaseMixin:
    """Mixin to handle crawl_options flattening for both read and write serializers"""
    def to_internal_value(self, data):
        if 'crawl_options' in data:
            crawl_options = data['crawl_options']
            # Transform the nested structure to flat structure
            flat_data = {
                'url': data['url'],
                'frequency': data.get('frequency', 'monthly'),
                'sitemap_only': crawl_options.get('sitemap_only', False),
                'include_subdomains': crawl_options.get('include_subdomains', False),
                'max_urls': crawl_options.get('max_urls', 100),
                'depth_limit': crawl_options.get('depth_limit'),
                'path_filters': crawl_options.get('path_filters', []),
                'exclude_patterns': crawl_options.get('exclude_patterns', [])
            }
            # Pass the transformed data through normal validation
            return super().to_internal_value(flat_data)
        return super().to_internal_value(data)

class UrlConfigSerializer(UrlConfigBaseMixin, serializers.ModelSerializer):
    class Meta:
        model = UrlConfig
        fields = '__all__'

    def to_representation(self, instance):
        data = super().to_representation(instance)
        return {
            "id": data['id'],
            "url": data['url'],
            "frequency": data['frequency'],
            "crawl_options": {
                "sitemap_only": data['sitemap_only'],
                "include_subdomains": data['include_subdomains'],
                "max_urls": data['max_urls'],
                "path_filters": data['path_filters'],
                "exclude_patterns": data['exclude_patterns'],
                "depth_limit": data['depth_limit']
            }
        }

class UrlConfigWriteSerializer(UrlConfigBaseMixin, serializers.ModelSerializer):
    class Meta:
        model = UrlConfig
        exclude = ('id', 'knowledge_base', 'created_at', 'updated_at')  # Exclude fields set by the view

class KnowledgeBaseSerializer(serializers.ModelSerializer):
    class Meta:
        model = KnowledgeBase
        fields = '__all__'

    created_at = serializers.SerializerMethodField()
    updated_at = serializers.SerializerMethodField()
    documents = serializers.SerializerMethodField()
    document_count = serializers.SerializerMethodField()

    # For reads: Gets the tasks from 'tasks' field in the KnowledgeBase model.
    tasks = TaskSerializer(many=True, read_only=True)
    # For writes: Accepts a list of task ids (primary keys) and save them as a list of Task objects.
    task_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Task.objects.all(),
        write_only=True,
        source='tasks',
        default=[]
    )

    def get_created_at(self, obj: KnowledgeBase):
        return int(obj.created_at.timestamp() * 1000)

    def get_updated_at(self, obj: KnowledgeBase):
        return int(obj.updated_at.timestamp() * 1000)
    
    def get_documents(self, obj):
        # Import here to avoid circular import
        from services.kb_service import KnowledgeBaseService
        
        default_filters = KnowledgeBaseDocumentFilter(
            page=1,
            items_per_page=10,
            sort_by=KnowledgeBaseSortFields.UPDATED_AT.value,
            sort_order=SortOrder.DESC.value,
            search_term=""
        )
        
        response = KnowledgeBaseService.fetch_documents(obj.org_id, obj.id, default_filters)
        return [doc.model_dump() for doc in response.documents]

    def get_document_count(self, obj):
        query = {
            "bool": {
                "must": [
                    {"term": {"tags": obj.id}}
                ]
            }
        }

        count_result = elastic_client.client.count(
            index=elastic_client.get_kb_index(obj.org_id),
            body={"query": query}
        )
        return count_result.get('count', 0)


class KBDocumentAuditLogSerializer(serializers.ModelSerializer):
    created_at = serializers.SerializerMethodField()

    class Meta:
        model = KBDocumentAuditLog
        fields = [
            "id",
            "event_type",
            "document_id",
            "performed_by_id",
            "performed_by_name",
            "before_snapshot",
            "after_snapshot",
            "metadata",
            "created_at",
        ]

    def get_created_at(self, obj) -> int:
        if obj.created_at:
            return int(obj.created_at.timestamp() * 1000)
        return 0