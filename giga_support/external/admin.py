from django.contrib import admin
from .models import SlackAuthInfo
from .models import SlackRouting
from .models import ZendeskAuthInfo
from .models import EmailRouting

# Register your models here.
class SlackAuthInfoAdmin(admin.ModelAdmin):
    list_display = ('user_id', 'bot_access_token', 'channel_id')
    search_fields = ('user_id', 'bot_access_token', 'channel_id')

class ZendeskAuthInfoAdmin(admin.ModelAdmin):
    list_display = ('org_id', 'subdomain', 'access_token', 'created_at', 'updated_at')
    search_fields = ('org_id', 'subdomain', 'access_token')

admin.site.register(SlackAuthInfo, SlackAuthInfoAdmin)
admin.site.register(ZendeskAuthInfo, ZendeskAuthInfoAdmin)


@admin.register(SlackRouting)
class SlackRoutingAdmin(admin.ModelAdmin):
    list_display = (
        'org_id', 'team_id', 'channel_id', 'channel_name', 'agent_template', 'agent', 'created_at', 'updated_at'
    )
    search_fields = ('org_id', 'team_id', 'channel_id', 'channel_name')
    list_filter = ('team_id',)


@admin.register(EmailRouting)
class EmailRoutingAdmin(admin.ModelAdmin):
    list_display = (
        'email', 'org_id', 'team_id', 'domain', 'domain_id', 'agent_template', 'agent', 'from_name', 'created_at', 'updated_at'
    )
    search_fields = ('email', 'org_id', 'team_id', 'from_name')
    list_filter = ('team_id', 'domain')
