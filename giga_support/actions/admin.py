from django.contrib import admin
from .models import LLMActionVersion, LLMActionTemplate


@admin.register(LLMActionTemplate)
class LLMActionTemplateAdmin(admin.ModelAdmin):
    list_display = ('name', 'id', 'org_id', 'team', 'created_at', 'updated_at')
    list_filter = ('team',)
    search_fields = ('name', 'description', 'org_id')
    readonly_fields = ('id', 'created_at', 'updated_at')


@admin.register(LLMActionVersion)
class LLMActionVersionAdmin(admin.ModelAdmin):
    list_display = ('name', 'id', 'template', 'version', 'method', 'status', 'org_id', 'created_at', 'updated_at')
    list_filter = ('status', 'method', 'version')
    search_fields = ('name', 'description', 'org_id')
    readonly_fields = ('id', 'created_at', 'updated_at')

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        form.base_fields['input_schema'].required = False
        form.base_fields['tested_fields'].required = False
        return form
