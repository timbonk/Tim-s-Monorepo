from django.contrib import admin
from .models import CustomFieldDefinition, CustomFieldAttachment, CustomFieldFeedback


@admin.register(CustomFieldDefinition)
class CustomFieldDefinitionAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'name', 'field_type',
        'used_in_rubrics',
        'is_premium', 'is_computed', 'is_archived', 'updated_at'
    )
    list_filter = (
        'field_type', 'used_in_rubrics', 'is_premium', 'is_computed', 'is_archived',
    )
    search_fields = (
        'id', 'name', 'description'
    )
    ordering = ('name',)
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('id', 'name', 'description', 'field_type')
        }),
        ('Type-Specific Configuration', {
            'fields': ('options', 'examples', 'schema'),
            'description': 'Options for SELECTOR, examples for STRING, schema for OBJECT'
        }),
        ('AQA / Rubrics', {
            'fields': ('used_in_rubrics',),
            'description': 'Enable field for Rubrics/AQA.'
        }),
        ('Premium Field Configuration', {
            'fields': ('is_premium', 'premium_system_prompt', 'premium_user_message', 'is_message_level', 'is_computed', 'llm_model_config'),
            'description': (
                'Premium fields are extracted separately with dedicated LLM calls. '
                'Max 10 premium fields per org/agent/template scope. '
                'Configure model and reasoning_effort via llm_model_config. '
                'Message-level fields evaluate per assistant message instead of per conversation. '
                'Computed fields skip LLM extraction and are populated manually in PCC code.'
            )
        }),
        ('Status', {
            'fields': ('is_archived',)
        }),
    )


@admin.register(CustomFieldFeedback)
class CustomFieldFeedbackAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'org_id', 'ticket_medium', 'ticket_id',
        'custom_field', 'is_correct', 'created_at'
    )
    list_filter = (
        'ticket_medium', 'is_correct', 'created_at'
    )
    search_fields = (
        'id', 'ticket_id', 'custom_field__name', 'reason'
    )
    readonly_fields = ('id', 'created_at', 'embedding_model')
    ordering = ('-created_at',)
    
    fieldsets = (
        ('Ticket Information', {
            'fields': ('id', 'org_id', 'ticket_medium', 'ticket_id')
        }),
        ('Custom Field', {
            'fields': ('custom_field',)
        }),
        ('Field Values', {
            'fields': ('field_value_string', 'field_value_number', 'field_value_boolean', 'field_value_json')
        }),
        ('Feedback', {
            'fields': ('is_correct', 'reason')
        }),
        ('Embedding & Transcript', {
            'fields': ('embedding_model', 'embedding', 'transcript', 'created_at'),
            'description': 'Embedding data for similarity search and stored conversation transcript'
        }),
    )


@admin.register(CustomFieldAttachment)
class CustomFieldAttachmentAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'org_id', 'custom_field', 'is_premium_field', 'enabled', 'display_scope', 'team', 'agent_template', 'agent'
    )
    list_filter = (
        'enabled', 'custom_field__is_premium', 'team', 'agent_template', 'agent',
    )
    search_fields = (
        'org_id', 'custom_field__id', 'custom_field__name'
    )
    raw_id_fields = ('team', 'custom_field', 'agent_template', 'agent')

    def display_scope(self, obj):
        return obj.scope
    display_scope.short_description = 'scope'
    
    def is_premium_field(self, obj):
        return obj.custom_field.is_premium
    is_premium_field.short_description = 'Premium'
    is_premium_field.boolean = True
