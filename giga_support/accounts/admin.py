from django.contrib import admin, messages
from django.db.models import Count

from .models import Profile, OrgConfig, MemoryConfig, Memory, WhitelistedIp, Team, TeamMembership

# Register your models here.

class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'user_email')
    search_fields = ['user__email']

    def user_email(self, obj):
        return obj.user.email
    user_email.short_description = 'User Email'

class OrgConfigAdmin(admin.ModelAdmin):
    list_display = ('org_id', 'has_atlas_template', 'has_twilio_subaccount')
    search_fields = ('org_id',)
    actions = ['clear_atlas_template_ids', 'bootstrap_twilio_subaccount', 'migrate_all_numbers_to_subaccount', 'assign_messaging_service']

    def has_atlas_template(self, obj):
        """Display whether org has atlas_template_id set"""
        return bool(obj.atlas_template_id)
    has_atlas_template.boolean = True
    has_atlas_template.short_description = 'Has Atlas Template'

    def has_twilio_subaccount(self, obj):
        """Display whether org has Twilio subaccount configured"""
        twilio_config = obj.twilio_config or {}
        return bool(twilio_config.get('subaccount_sid'))
    has_twilio_subaccount.boolean = True
    has_twilio_subaccount.short_description = 'Has Twilio Subaccount'

    @admin.action(description='Clear atlas_template_id for selected orgs')
    def clear_atlas_template_ids(self, request, queryset):
        """Clear atlas_template_id for all selected OrgConfig instances"""
        count = 0
        for org_config in queryset:
            data = org_config.config_data or {}
            if data.get('atlas_template_id'):
                data['atlas_template_id'] = None
                org_config.config_data = data
                org_config.save(update_fields=['config_data'])
                count += 1

        self.message_user(
            request,
            f"Successfully cleared atlas_template_id for {count} organization(s)."
        )

    @admin.action(description='Bootstrap Twilio subaccount')
    def bootstrap_twilio_subaccount(self, request, queryset):
        """Bootstrap Twilio subaccount, messaging service, and SIP trunk for selected orgs."""
        from services.twilio_service import bootstrap_org_twilio
        
        for org_config in queryset:
            twilio_config = org_config.twilio_config or {}
            if twilio_config.get('subaccount_sid'):
                self.message_user(
                    request,
                    f"⏭️ Org {org_config.org_id}: Already has Twilio subaccount ({twilio_config.get('subaccount_sid')})",
                    level=messages.INFO
                )
                continue
            
            try:
                result = bootstrap_org_twilio(org_config=org_config)
                self.message_user(
                    request,
                    f"✅ Org {org_config.org_id}: Bootstrapped Twilio subaccount ({result.get('subaccount_sid')})",
                    level=messages.SUCCESS
                )
            except Exception as e:
                self.message_user(
                    request,
                    f"❌ Org {org_config.org_id}: Failed to bootstrap - {e}",
                    level=messages.ERROR
                )

    @admin.action(description='Migrate all phone numbers to Twilio subaccount')
    def migrate_all_numbers_to_subaccount(self, request, queryset):
        """Migrate all active phone numbers for selected orgs to their Twilio subaccounts."""
        from agents.migration_service import migrate_org_numbers
        
        for org_config in queryset:
            # Check if org has subaccount
            twilio_config = org_config.twilio_config or {}
            if not twilio_config.get('subaccount_sid'):
                self.message_user(
                    request,
                    f"⏭️ Org {org_config.org_id}: Skipped - no Twilio subaccount configured",
                    level=messages.WARNING
                )
                continue
            
            results = migrate_org_numbers(org_config.org_id)
            
            if not results:
                self.message_user(
                    request,
                    f"ℹ️ Org {org_config.org_id}: No numbers to migrate",
                    level=messages.INFO
                )
                continue
            
            success_count = sum(1 for r in results if r.success and not r.skipped)
            skip_count = sum(1 for r in results if r.skipped)
            fail_count = sum(1 for r in results if not r.success and not r.skipped)
            
            if fail_count > 0:
                self.message_user(
                    request,
                    f"⚠️ Org {org_config.org_id}: {success_count} migrated, {skip_count} skipped, {fail_count} failed",
                    level=messages.WARNING
                )
            else:
                self.message_user(
                    request,
                    f"✅ Org {org_config.org_id}: {success_count} migrated, {skip_count} skipped",
                    level=messages.SUCCESS
                )

    @admin.action(description='Assign migrated numbers to messaging service')
    def assign_messaging_service(self, request, queryset):
        """Assign all migrated phone numbers to the org's messaging service for SMS."""
        from agents.migration_service import assign_org_messaging_service
        
        for org_config in queryset:
            twilio_config = org_config.twilio_config or {}
            if not twilio_config.get('subaccount_sid'):
                self.message_user(
                    request,
                    f"⏭️ Org {org_config.org_id}: Skipped - no Twilio subaccount configured",
                    level=messages.WARNING
                )
                continue
            
            if not twilio_config.get('messaging_service_sid'):
                self.message_user(
                    request,
                    f"⏭️ Org {org_config.org_id}: Skipped - no messaging service configured",
                    level=messages.WARNING
                )
                continue
            
            results = assign_org_messaging_service(org_config.org_id)
            
            if not results:
                self.message_user(
                    request,
                    f"ℹ️ Org {org_config.org_id}: No migrated numbers to assign",
                    level=messages.INFO
                )
                continue
            
            success_count = sum(1 for r in results if r.success and not r.skipped)
            skip_count = sum(1 for r in results if r.skipped)
            fail_count = sum(1 for r in results if not r.success and not r.skipped)
            
            if fail_count > 0:
                self.message_user(
                    request,
                    f"⚠️ Org {org_config.org_id}: {success_count} assigned, {skip_count} skipped, {fail_count} failed",
                    level=messages.WARNING
                )
            else:
                self.message_user(
                    request,
                    f"✅ Org {org_config.org_id}: {success_count} assigned, {skip_count} skipped",
                    level=messages.SUCCESS
                )

class MemoryConfigAdmin(admin.ModelAdmin):
    list_display = ('org_id', 'enabled', 'agent_id', 'agent_template_id', 'created_at', 'updated_at')
    search_fields = ('org_id', 'agent_id', 'agent_template_id')
    list_filter = ('enabled', 'created_at')
    readonly_fields = ('created_at', 'updated_at')

class MemoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'end_user_id', 'memory_config_org_id', 'memory_config_agent_id', 'memory_config_agent_template_id', 'created_at', 'updated_at')
    search_fields = ('end_user_id', 'id', 'memory_config__org_id', 'memory_config__agent_id', 'memory_config__agent_template_id')
    list_filter = ('memory_config', 'created_at')
    readonly_fields = ('id', 'created_at', 'updated_at')
    raw_id_fields = ('memory_config',)

    def memory_config_org_id(self, obj):
        return obj.memory_config.org_id
    memory_config_org_id.short_description = 'Organization ID'

    def memory_config_agent_id(self, obj):
        return obj.memory_config.agent_id
    memory_config_agent_id.short_description = 'Agent ID'

    def memory_config_agent_template_id(self, obj):
        return obj.memory_config.agent_template_id
    memory_config_agent_template_id.short_description = 'Agent Template ID'

class WhitelistedIpAdmin(admin.ModelAdmin):
    list_display = ("org_config", "enabled", "ips", "created_at", "updated_at")
    list_filter = ("enabled", )
    search_fields = ("org_config__org_id", "ips")
    readonly_fields = ("created_at", "updated_at")


# ---------------------------------------------------------------------------
# Team Admin Interfaces for Stage 1 Implementation
# ---------------------------------------------------------------------------

class TeamAdmin(admin.ModelAdmin):
    list_display = ('team_id', 'name', 'org_id', 'is_default', 'member_count', 'created_at')
    list_filter = ('is_default', 'created_at', 'org_id')
    search_fields = ('name', 'org_id', 'id')
    readonly_fields = ('id', 'created_at', 'updated_at')
    ordering = ('org_id', '-is_default', 'name')
    exclude = ('is_default',)  # Hide is_default field from team creation/edit forms
    
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.annotate(memberships_count=Count('memberships'))
    
    def team_id(self, obj):
        return str(obj.id)
    team_id.short_description = 'Team ID'
    
    @admin.display(ordering='memberships_count', description='Members')
    def member_count(self, obj):
        return obj.memberships_count
    # description and ordering are handled by @admin.display above

class TeamMembershipAdmin(admin.ModelAdmin):
    list_display = ('membership_id', 'user_display', 'user_email', 'team_name', 'team_id_display', 'org_id', 'created_at')
    list_filter = ('created_at', 'team__org_id', 'team__is_default', 'team', 'user_id')
    search_fields = ('user_id', 'user_name', 'user_email', 'team__name', 'team__org_id', 'team__id', 'id')
    readonly_fields = ('id', 'created_at')
    ordering = ('team__org_id', 'team__name', 'user_name', 'user_id')
    fields = ('team', 'user_id', 'user_name', 'user_email')  # Customize form field order
    
    def get_form(self, request, obj=None, **kwargs):
        """Customize the admin form with better help text"""
        form = super().get_form(request, obj, **kwargs)
        
        # Add help text to make it clearer for manual entry
        form.base_fields['user_id'].help_text = 'PropelAuth User ID (required). Name and email will be auto-populated on user login if left empty.'
        form.base_fields['user_name'].help_text = 'Optional: User display name. Will be auto-populated from PropelAuth if empty.'
        form.base_fields['user_email'].help_text = 'Optional: User email. Will be auto-populated from PropelAuth if empty.'
        
        return form
    
    def membership_id(self, obj):
        return str(obj.id)
    membership_id.short_description = 'Membership ID'
    
    def user_display(self, obj):
        if obj.user_name:
            return f"{obj.user_name} ({obj.user_id})"
        return obj.user_id
    user_display.short_description = 'User'
    
    def team_name(self, obj):
        return obj.team.name
    team_name.short_description = 'Team'
    
    def team_id_display(self, obj):
        return str(obj.team.id)
    team_id_display.short_description = 'Team ID'
    
    def org_id(self, obj):
        return obj.team.org_id
    org_id.short_description = 'Organization'

admin.site.register(Profile, ProfileAdmin)
admin.site.register(OrgConfig, OrgConfigAdmin)
admin.site.register(MemoryConfig, MemoryConfigAdmin)
admin.site.register(Memory, MemoryAdmin)
admin.site.register(WhitelistedIp, WhitelistedIpAdmin)

# Register team models
admin.site.register(Team, TeamAdmin)
admin.site.register(TeamMembership, TeamMembershipAdmin)
