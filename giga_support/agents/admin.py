from django.contrib import admin, messages
from django.contrib.admin import SimpleListFilter
from django.db.models import Count
from .models import (
    MobileNumbers,
    AgentTemplate,
    Agent,
    TestCase,
    TestCaseAssignment,
    TestCaseTemplate,
    TestResult,
    VoiceConfig,
    ChatConfig,
    AgentAction,
    AgentTransferableToRelationship,
    AgentPolicy,
    Experiment,
    ExperimentGroup,
    TestSuiteRun,
    AgentTemplateChangeLog,
    SharedPolicyTemplate,
    SharedPolicyVersion,
    AgentSharedPolicyAttachment,
    SystemPromptBuildLog,
)
from .models import SharedCodeTemplate, SharedCodeVersion, PublishStatus, AgentSharedCodeAttachment
from django.utils.html import format_html
from .types import ExperimentStatus, AgentType
from django.urls import path, reverse
from django.http import HttpResponse, HttpResponseRedirect

@admin.action(description="Migrate selected numbers to Twilio subaccount")
def migrate_numbers_to_subaccount(modeladmin, request, queryset):
    """Admin action to migrate selected MobileNumbers to org's Twilio subaccount."""
    from agents.migration_service import migrate_single_number
    
    for mobile_number in queryset:
        result = migrate_single_number(mobile_number.number)
        if result.success and not result.skipped:
            modeladmin.message_user(
                request,
                f"✅ {mobile_number.number}: Migrated successfully",
                level=messages.SUCCESS
            )
        elif result.skipped:
            modeladmin.message_user(
                request,
                f"⏭️ {mobile_number.number}: Skipped - {result.skip_reason}",
                level=messages.WARNING
            )
        else:
            modeladmin.message_user(
                request,
                f"❌ {mobile_number.number}: Failed - {result.error}",
                level=messages.ERROR
            )


@admin.register(MobileNumbers)
class MobileNumbersAdmin(admin.ModelAdmin):
    list_display = ('id', 'number', 'agent_name', 'agent_id', 'active', 'org_id', 'provider', 'migrated_to_subaccount')
    list_filter = ('active', 'migrated_to_subaccount', 'provider')
    search_fields = ('number', 'agent_name', 'agent_id', 'org_id')
    readonly_fields = ('id',)
    actions = [migrate_numbers_to_subaccount]

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        form.base_fields['agent_id'].required = False
        form.base_fields['agent_name'].required = False
        form.base_fields['inbound_trunk_sid'].required = False
        form.base_fields['outbound_trunk_sid'].required = False
        form.base_fields['default_initialization_values'].required = False
        return form

@admin.register(AgentTemplate)
class AgentTemplateAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'org_id', 'agent_type', 'created_at', 'updated_at')
    search_fields = ('id', 'name', 'org_id', 'user_id')
    readonly_fields = ('id', 'created_at', 'updated_at')
    raw_id_fields = ('team', 'live_version')
    actions = ["convert_to_multimodal"]

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        form.base_fields['description'].required = False
        return form

    @admin.action(description="Convert VOICE → MULTI_MODAL")
    def convert_to_multimodal(self, request, queryset):
        converted = 0
        skipped = 0
        errors = 0

        for template in queryset.prefetch_related('agents'):
            try:
                # Only support VOICE -> MULTI_MODAL conversions for now
                if template.agent_type != AgentType.VOICE:
                    skipped += 1
                    continue

                # Flip template type only
                template.agent_type = AgentType.MULTI_MODAL
                template.save(update_fields=["agent_type"])

                # Ensure ALL agent versions (including draft and live) have a ChatConfig row
                agents = list(template.agents.all())
                existing_cc_ids = set(ChatConfig.objects.filter(agent__in=agents).values_list('agent_id', flat=True))
                missing = [agent for agent in agents if agent.id not in existing_cc_ids]
                for agent in missing:
                    # Let model default supply realtime_variable_sync
                    ChatConfig.objects.create(agent=agent)

                converted += 1
            except Exception as e:
                errors += 1
                messages.error(request, f"Failed converting template {template.id}: {e}")

        if converted:
            level = messages.SUCCESS if errors == 0 else messages.WARNING
            self.message_user(request, f"Converted {converted} template(s). Skipped {skipped}. Errors {errors}.", level=level)
        else:
            level = messages.WARNING if errors or skipped else messages.INFO
            self.message_user(request, f"No templates converted. Skipped {skipped}. Errors {errors}.", level=level)

@admin.register(Agent)
class AgentAdmin(admin.ModelAdmin):
    list_display = ('get_agent_template_name', 'version', 'created_at', 'get_available_actions')
    list_filter = ('use_sandbox_executor',)
    search_fields = ('agent_template__name', 'version', 'id')
    readonly_fields = ('created_at',)
    raw_id_fields = ('agent_template', 'actions', 'reasoning_actions', 'post_conversation_code_version', 'policies', 'voice_config')

    def get_agent_template_name(self, obj):
        return obj.agent_template.name

    def get_available_actions(self, obj):
        available_actions = obj.agent_actions.all()
        return ", ".join([
            ava.action.template.name
            for ava in available_actions
        ])

    get_available_actions.short_description = 'Available Actions'
    get_agent_template_name.short_description = 'Agent Template'
    get_agent_template_name.admin_order_field = 'agent_template__name'

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        form.base_fields['system_prompt'].required = False
        form.base_fields['metadata'].required = False
        form.base_fields['mcp_config'].required = False
        form.base_fields['output_schema'].required = False
        form.base_fields['guardrails'].required = False
        form.base_fields['llm_reasoning_schema'].required = False
        form.base_fields['initialization_schema'].required = False
        form.base_fields['variable_store_schema'].required = False
        return form

class TestCaseAssignmentInline(admin.TabularInline):
    """Inline for TestCaseAssignment on TestCaseTemplate admin."""
    model = TestCaseAssignment
    extra = 0
    show_change_link = True
    fields = ('agent_template',)
    readonly_fields = ()
    raw_id_fields = ('agent_template',)
    fk_name = 'test_case_template'


class TestCaseInline(admin.TabularInline):
    """Inline for TestCase versions on TestCaseTemplate admin."""
    model = TestCase
    extra = 0
    show_change_link = True
    fields = ('version', 'workspace', 'published_at', 'created_at')
    readonly_fields = ('version', 'workspace', 'published_at', 'created_at')
    fk_name = 'test_case_template'
    ordering = ['-version']


@admin.register(TestCaseTemplate)
class TestCaseTemplateAdmin(admin.ModelAdmin):
    """Admin for TestCaseTemplate - the stable identity for test cases."""
    list_display = ('name', 'git_name', 'team', 'get_assignment_count', 'get_version_count', 'created_at')
    search_fields = ('name', 'git_name', 'team__name')
    readonly_fields = ('id', 'created_at', 'updated_at')
    raw_id_fields = ('team',)
    list_filter = ('team',)
    inlines = [TestCaseAssignmentInline, TestCaseInline]

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.annotate(
            assignment_count=Count('assignments', distinct=True),
            version_count=Count('versions', distinct=True)
        )

    def get_assignment_count(self, obj):
        return obj.assignment_count
    get_assignment_count.short_description = 'Assignments'
    get_assignment_count.admin_order_field = 'assignment_count'

    def get_version_count(self, obj):
        return obj.version_count
    get_version_count.short_description = 'Versions'
    get_version_count.admin_order_field = 'version_count'


@admin.register(TestCase)
class TestCaseAdmin(admin.ModelAdmin):
    """Admin for TestCase - versioned test case data."""
    list_display = ('get_name', 'get_team', 'version', 'is_draft', 'workspace', 'created_at', 'updated_at')
    search_fields = ('test_case_template__name', 'description', 'test_case_template__team__name')
    readonly_fields = ('id', 'content_hash', 'created_at', 'updated_at', 'published_at')
    raw_id_fields = ('test_case_template', 'workspace')
    list_filter = ('test_case_template__team', 'workspace')

    def get_name(self, obj):
        return obj.name
    get_name.short_description = 'Name'
    get_name.admin_order_field = 'test_case_template__name'

    def get_team(self, obj):
        return obj.team
    get_team.short_description = 'Team'
    get_team.admin_order_field = 'test_case_template__team'

    def is_draft(self, obj):
        return obj.version is None
    is_draft.short_description = 'Draft'
    is_draft.boolean = True

    def get_list_filter(self, request):
        class TagListFilter(SimpleListFilter):
            title = "Tag"
            parameter_name = "tag"

            def lookups(self, request, model_admin):
                tags = set()
                for row in TestCase.objects.values_list("tags", flat=True):
                    if isinstance(row, list):
                        for t in row:
                            if t:
                                tags.add(t)
                return [(t, t) for t in sorted(tags)]

            def queryset(self, request, queryset):
                value = self.value()
                if value:
                    return queryset.filter(tags__contains=[value])
                return queryset

        # Return a tuple with our dynamic filter class included
        return ('test_case_template__team', 'workspace', TagListFilter,)


@admin.register(TestCaseAssignment)
class TestCaseAssignmentAdmin(admin.ModelAdmin):
    """Admin for TestCaseAssignment - links templates to agent templates."""
    list_display = ('get_test_case_name', 'agent_template')
    search_fields = ('test_case_template__name', 'agent_template__name')
    readonly_fields = ('id',)
    raw_id_fields = ('test_case_template', 'agent_template')
    list_filter = ('agent_template__team',)

    def get_test_case_name(self, obj):
        return obj.test_case_template.name
    get_test_case_name.short_description = 'Test Case'
    get_test_case_name.admin_order_field = 'test_case_template__name'

@admin.register(TestResult)
class TestResultAdmin(admin.ModelAdmin):
    list_display = ('test_case', 'get_agent_template_name', 'created_at')
    search_fields = ('test_case__test_case_template__name', 'agent__agent_template__name')
    readonly_fields = ('created_at',)
    raw_id_fields = ('test_case', 'agent', 'test_suite_run')

    def get_agent_template_name(self, obj):
        return obj.agent.agent_template.name
    get_agent_template_name.short_description = 'Agent Template'
    get_agent_template_name.admin_order_field = 'agent__agent_template__name'

@admin.register(VoiceConfig)
class VoiceConfigAdmin(admin.ModelAdmin):
    list_display = ('get_agent_name',)
    search_fields = ('agent__agent_template__name', 'agent__id')

    def get_agent_name(self, obj):
        return obj.agent.agent_template.name
    get_agent_name.short_description = 'Agent'
    get_agent_name.admin_order_field = 'agent__agent_template__name'

@admin.register(ChatConfig)
class ChatConfigAdmin(admin.ModelAdmin):
    list_display = ('get_agent_name',)
    search_fields = ('agent__agent_template__name', 'agent__id')

    def get_agent_name(self, obj):
        return obj.agent.agent_template.name
    get_agent_name.short_description = 'Agent'
    get_agent_name.admin_order_field = 'agent__agent_template__name'

@admin.register(AgentAction)
class AgentActionAdmin(admin.ModelAdmin):
    list_display = ('agent', 'get_agent_template_name', 'action', 'is_available_to_llm')
    search_fields = ('agent__agent_template__name', 'action__name', 'agent__id')
    raw_id_fields = ('agent', 'action')

    def get_agent_template_name(self, obj):
        return obj.agent.agent_template.name
    get_agent_template_name.short_description = 'Agent Template Name'
    get_agent_template_name.admin_order_field = 'agent__agent_template__name'

@admin.register(AgentTransferableToRelationship)
class AgentTransferableToRelationshipAdmin(admin.ModelAdmin):
    list_display = ('from_agent', 'get_from_agent_template_name', 'to_agent', 'get_to_agent_template_name', 'transfer_instructions')
    search_fields = ('from_agent__agent_template__name', 'to_agent__agent_template__name', 'from_agent__id', 'to_agent__id')
    raw_id_fields = ('from_agent', 'to_agent')

    def get_from_agent_template_name(self, obj):
        return obj.from_agent.agent_template.name
    get_from_agent_template_name.short_description = 'From Agent Template'
    get_from_agent_template_name.admin_order_field = 'from_agent__agent_template__name'
    
    def get_to_agent_template_name(self, obj):
        return obj.to_agent.agent_template.name
    get_to_agent_template_name.short_description = 'To Agent Template'
    get_to_agent_template_name.admin_order_field = 'to_agent__agent_template__name'


@admin.register(SharedPolicyTemplate)
class SharedPolicyTemplateAdmin(admin.ModelAdmin):
    list_display = ('name', 'policy_type', 'org_id', 'team', 'created_by_id', 'created_at')
    search_fields = ('name', 'org_id', 'created_by_id')
    list_filter = ('policy_type', 'team')
    readonly_fields = ('id', 'created_at', 'updated_at')
    raw_id_fields = ('team',)


@admin.register(SharedPolicyVersion)
class SharedPolicyVersionAdmin(admin.ModelAdmin):
    list_display = ('template', 'version', 'workspace', 'published_at', 'content_hash', 'created_at')
    search_fields = ('template__name',)
    list_filter = ('version',)
    raw_id_fields = ('template', 'workspace')
    readonly_fields = ('id', 'created_at', 'updated_at', 'content_hash')

    def get_form(self, request, obj=None, **kwargs):
        from django import forms
        from django.forms import ModelForm
        
        # Create a custom form class dynamically
        class SharedPolicyVersionForm(ModelForm):
            scenario_prompt = forms.CharField(
                label='Scenario Prompt',
                required=False,
                widget=forms.Textarea(attrs={'rows': 20, 'cols': 100}),
                help_text='System prompt for this scenario (extracted from computed.scenario_section.scenario_prompt)'
            )
            
            summary = forms.CharField(
                label='Summary',
                required=False,
                widget=forms.Textarea(attrs={'rows': 5, 'cols': 100}),
                help_text='Summary for this scenario (extracted from computed.scenario_section.summary)'
            )
            
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                # Populate initial values from computed field
                if self.instance and self.instance.pk and self.instance.computed:
                    scenario_section = self.instance.computed.get('scenario_section', {})
                    self.fields['scenario_prompt'].initial = scenario_section.get('scenario_prompt', '')
                    self.fields['summary'].initial = scenario_section.get('summary', '')
            
            class Meta:
                model = SharedPolicyVersion
                fields = '__all__'
        
        kwargs['form'] = SharedPolicyVersionForm
        return super().get_form(request, obj, **kwargs)

    def save_model(self, request, obj, form, change):
        # Extract scenario_prompt and summary from form and save to computed JSON
        # Only update if scenario_section already exists (was properly computed by jobs service)
        if obj.computed.get('scenario_section'):
            if 'scenario_prompt' in form.cleaned_data:
                obj.computed['scenario_section']['scenario_prompt'] = form.cleaned_data['scenario_prompt']
            if 'summary' in form.cleaned_data:
                obj.computed['scenario_section']['summary'] = form.cleaned_data['summary']
        
        super().save_model(request, obj, form, change)


@admin.register(AgentSharedPolicyAttachment)
class AgentSharedPolicyAttachmentAdmin(admin.ModelAdmin):
    list_display = ('agent', 'template', 'pinned_version', 'org_id', 'created_by_id', 'created_at')
    search_fields = ('agent__id', 'template__name', 'org_id', 'created_by_id')
    list_filter = ('org_id', 'template')
    raw_id_fields = ('agent', 'template', 'pinned_version')
    readonly_fields = ('id', 'created_at')

@admin.register(AgentPolicy)
class AgentPolicyAdmin(admin.ModelAdmin):
    list_display = ('id', 'get_agent_name', 'download_markdown')
    search_fields = ('id', 'agent__agent_template__name')
    
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('<path:object_id>/download-markdown/', self.admin_site.admin_view(self.download_markdown_view), name='agents_agentpolicy_download_markdown'),
        ]
        return custom_urls + urls
    
    def download_markdown_view(self, request, object_id):
        policy = self.get_object(request, object_id)
        
        if policy:
            # Convert to pydantic model
            policy_model = policy.to_pydantic()
            
            # Generate full policy content in markdown format
            markdown_content = self.get_full_policy_content(policy_model)
            
            # Create response with markdown content
            response = HttpResponse(markdown_content, content_type='text/markdown')
            
            # Set filename using agent name if available
            try:
                filename = f"{policy.agent.agent_template.name}_policy.md"
            except:
                filename = f"policy_{object_id}.md"
                
            response['Content-Disposition'] = f'attachment; filename="{filename}"'
            return response
        
        # If policy not found
        messages.error(request, "Policy not found")
        return HttpResponseRedirect("../../")
    
    def download_markdown(self, obj):
        """
        Button to download policy as markdown
        """
        return format_html(
            '<a class="button" href="{}">Download Markdown</a>',
            reverse('admin:agents_agentpolicy_download_markdown', args=[obj.pk])
        )
    download_markdown.short_description = "Download"
    
    def get_full_policy_content(self, policy):
        """
        Extracts the full content of all policy sections.
        Returns a string with all policy content formatted as markdown.
        Similar to the function in jobs/agent_policies/policy_service.py
        """
        policy_content = ""
                    
        if policy.overrides:
            policy_content += f"# Overrides\n{policy.overrides.markdown}\n\n"
            
        # Add scenarios
        for i, scenario in enumerate(policy.scenarios):
            policy_content += f"# Scenario {scenario.name}\n\n{scenario.markdown}\n\n"

        # Add supporting documents
        for i, document in enumerate(policy.supporting_docs):
            policy_content += f"# Supporting documents {document.name}\n\n{document.markdown}\n\n"

        # Add rules section if it exists
        if policy.rules:
            policy_content += f"# Rules\n{policy.rules.markdown}\n\n"

        # Get transfer reasons from agent if available
        try:
            agent = policy.agent
            if agent and hasattr(agent, 'human_transfer_config'):
                transfer_reasons = agent.human_transfer_config.get('transfer_reasons', [])
                if transfer_reasons:
                    transfer_reasons_content = "\n\n# Transfer Reasons\nAny time you call the transfer_conversation(reason: str) tool, you must use one of the following reasons. You cannot use any other reason.\n"
                    for reason in transfer_reasons:
                        transfer_reasons_content += f"- Reason: '{reason.get('name', '')}': {reason.get('description', '')}\n"
                    policy_content += transfer_reasons_content
        except Exception:
            # Skip if there's any error getting transfer reasons
            pass

        if policy.brand:
            policy_content += f"# Brand\n{policy.brand.markdown}\n\n"

        return policy_content
    
    def get_agent_name(self, obj):
        try:
            return obj.agent.agent_template.name
        except:
            return "No agent associated"
    
    get_agent_name.short_description = 'Agent Name'
    get_agent_name.admin_order_field = 'agent__agent_template__name'
    
    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        form.base_fields['scenarios'].required = False
        form.base_fields['supporting_docs'].required = False
        form.base_fields['rules'].required = False
        form.base_fields['brand'].required = False
        form.base_fields['overrides'].required = False
        form.base_fields['staged_policy'].required = False
        return form

@admin.register(Experiment)
class ExperimentAdmin(admin.ModelAdmin):
    list_display = ('name', 'get_agent_template_name', 'status', 'org_id', 'get_variants_display', 'created_at')
    search_fields = ('name', 'agent_template__name', 'org_id', 'id')
    list_filter = ('status', 'org_id')
    readonly_fields = ('id', 'created_at', 'updated_at', 'get_variants_display')
    raw_id_fields = ('agent_template', 'control', 'variants')

    def get_agent_template_name(self, obj):
        return obj.agent_template.name
    get_agent_template_name.short_description = 'Agent Template'
    get_agent_template_name.admin_order_field = 'agent_template__name'
    
    def get_variants_display(self, obj):
        groups = obj.experiment_groups.select_related('agent__agent_template').all()
        if not groups:
            return "-"
            
        variants_html = ""
        for index, group in enumerate(groups):
            agent = group.agent
            template_name = agent.agent_template.name
            version = agent.version
            percentage = group.traffic_percentage
            control_indicator = "<-- (Control)" if obj.control == agent else ""
            variants_html += f"{index+1}. {template_name} v{version} ({percentage}%) {control_indicator}<br/><br/>"
        return format_html(variants_html)
    get_variants_display.short_description = 'Variants'

    def delete_model(self, request, obj):
        """Prevents deletion of experiments that are currently running."""
        if obj.status == ExperimentStatus.RUNNING:
            messages.error(request, f"Cannot delete experiment '{obj.name}' because it is currently running. Please set its status to Inactive first.")
        else:
            super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        """Prevents deletion of running experiments from the list view action."""
        running_experiments = queryset.filter(status=ExperimentStatus.RUNNING)
        if running_experiments.exists():
            count = running_experiments.count()
            messages.error(request, f"Cannot delete {count} experiment(s) because they are currently running. Please set their status to Inactive first.")
            # Exclude running experiments from deletion
            queryset = queryset.exclude(status=ExperimentStatus.RUNNING)
        
        if queryset.exists():
            super().delete_queryset(request, queryset)

@admin.register(ExperimentGroup)
class ExperimentGroupAdmin(admin.ModelAdmin):
    list_display = ('name', 'get_experiment_name', 'get_agent_template_name', 'traffic_percentage')
    search_fields = ('name', 'experiment__name', 'agent__agent_template__name', 'agent__id', 'experiment__id')
    list_filter = ('experiment__name',)
    readonly_fields = ('id',)
    raw_id_fields = ('experiment', 'agent')

    def get_experiment_name(self, obj):
        return obj.experiment.name
    get_experiment_name.short_description = 'Experiment'
    get_experiment_name.admin_order_field = 'experiment__name'

    def get_agent_template_name(self, obj):
        return obj.agent.agent_template.name
    get_agent_template_name.short_description = 'Agent Template'
    get_agent_template_name.admin_order_field = 'agent__agent_template__name'

@admin.register(TestSuiteRun)
class TestSuiteRunAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'get_agent_template_name',
        'get_agent_version',
        'status',
        'total_simulations',
        'pass_rate',
        'created_at',
    )
    search_fields = ('id', 'agent__agent_template__name', 'agent__id')
    list_filter = ('status',)
    readonly_fields = (
        'id',
        'created_at',
        'updated_at',
        'total_simulations',
        'pass_rate',
    )
    raw_id_fields = ('agent', 'test_cases')

    def get_agent_template_name(self, obj):
        return obj.agent.agent_template.name
    get_agent_template_name.short_description = 'Agent Template'
    get_agent_template_name.admin_order_field = 'agent__agent_template__name'

    def get_agent_version(self, obj):
        return obj.agent.version
    get_agent_version.short_description = 'Agent Version'
    get_agent_version.admin_order_field = 'agent__version'


@admin.register(AgentTemplateChangeLog)
class AgentTemplateChangeLogAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'agent_template',
        'event_type',
        'created_by_name',
        'created_at',
    )
    list_filter = ('event_type',)
    search_fields = (
        'agent_template__name',
        'title',
        'created_by_name',
        'created_by_id',
    )
    readonly_fields = ('id', 'created_at')
    raw_id_fields = ('agent_template', 'agent_version')

    actions = ['copy_change_logs']

    def copy_change_logs(self, request, queryset):
        """Duplicate selected change log entries with a fresh ID and timestamp."""
        created = 0
        for log in queryset:
            AgentTemplateChangeLog.objects.create(
                agent_template=log.agent_template,
                agent_version=log.agent_version,
                event_type=log.event_type,
                title=log.title,
                body=log.body,
                metadata=log.metadata,
                created_by_id=log.created_by_id,
                created_by_name=log.created_by_name,
            )
            created += 1
        self.message_user(request, f"Successfully copied {created} change log{'s' if created != 1 else ''}.")
    copy_change_logs.short_description = "Copy selected change logs"


# ---------------------------------------------------------------------------
# Shared Code (Templates + Versions)
# ---------------------------------------------------------------------------

class SharedCodeVersionInline(admin.TabularInline):
    model = SharedCodeVersion
    extra = 0
    show_change_link = True
    fields = (
        'version',
        'status',
        'commit_message',
        'created_by_name',
        'created_at',
    )
    readonly_fields = ('created_at',)
    ordering = ('-version',)


@admin.register(SharedCodeTemplate)
class SharedCodeTemplateAdmin(admin.ModelAdmin):
    list_display = (
        'name',
        'kind',
        'org_id',
        'team',
        'is_active',
        'versions_count',
        'created_at',
    )
    list_filter = ('kind', 'is_active', 'org_id', 'team')
    search_fields = ('name', 'description', 'org_id', 'team__name')
    readonly_fields = ('id', 'created_at', 'updated_at')
    raw_id_fields = ('team',)
    inlines = [SharedCodeVersionInline]

    def versions_count(self, obj):
        return obj.versions.count()
    versions_count.short_description = 'Versions'


@admin.register(SharedCodeVersion)
class SharedCodeVersionAdmin(admin.ModelAdmin):
    list_display = (
        'template',
        'version',
        'status',
        'created_by_name',
        'created_at',
    )
    list_filter = ('status', 'template__kind', 'template__org_id')
    search_fields = ('template__name', 'commit_message', 'created_by_name')
    readonly_fields = ('id', 'created_at')
    raw_id_fields = ('template',)
    ordering = ('-created_at',)

    actions = ['mark_published', 'mark_draft', 'mark_archived']

    @admin.action(description="Mark selected as Published")
    def mark_published(self, request, queryset):
        updated = queryset.update(status=PublishStatus.PUBLISHED.value)
        self.message_user(request, f"Marked {updated} version(s) as Published.")

    @admin.action(description="Mark selected as Draft")
    def mark_draft(self, request, queryset):
        updated = queryset.update(status=PublishStatus.DRAFT.value)
        self.message_user(request, f"Marked {updated} version(s) as Draft.")

    @admin.action(description="Mark selected as Archived")
    def mark_archived(self, request, queryset):
        updated = queryset.update(status=PublishStatus.ARCHIVED.value)
        self.message_user(request, f"Marked {updated} version(s) as Archived.")


@admin.register(AgentSharedCodeAttachment)
class AgentSharedCodeAttachmentAdmin(admin.ModelAdmin):
    list_display = ('agent', 'template', 'version', 'org_id', 'created_by_id', 'created_at')
    search_fields = ('agent__id', 'template__name', 'org_id', 'created_by_id')
    list_filter = ('org_id', 'template__kind')
    raw_id_fields = ('agent', 'template', 'version')
    readonly_fields = ('id', 'created_at')
@admin.register(SystemPromptBuildLog)
class SystemPromptBuildLogAdmin(admin.ModelAdmin):
    list_display = ('id', 'agent', 'created_at')
    search_fields = ('agent__id', 'id')
    readonly_fields = ('id', 'agent', 'created_at')
    raw_id_fields = ('agent',)
