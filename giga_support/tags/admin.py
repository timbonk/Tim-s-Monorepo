from django.contrib import admin

from .models import TicketTag
from .models import TicketIntent

@admin.register(TicketTag)
class TagAdmin(admin.ModelAdmin):
    list_display = ('name', 'id', 'description', 'org_id', 'created_at', 'updated_at')
    list_filter = ('org_id',)
    search_fields = ('name', 'description', 'org_id')
    readonly_fields = ('id', 'created_at', 'updated_at')

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        form.base_fields['description'].required = False
        return form

# Admin for intents
@admin.register(TicketIntent)
class IntentAdmin(admin.ModelAdmin):
    list_display = ('name', 'id', 'description', 'org_id', 'created_at', 'updated_at')
    list_filter = ('org_id',)
    search_fields = ('name', 'description', 'org_id')
    readonly_fields = ('id', 'created_at', 'updated_at')
