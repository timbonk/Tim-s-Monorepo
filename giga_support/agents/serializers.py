import re
import time

from rest_framework import serializers
from decimal import Decimal
import pytz
import traceback
from agents.types.policy_types import SystemPromptConfig
from shared.schemas import OpenAIMessage
from constants import DEFAULT_TIMEZONE, RESERVED_TRANSFER_REASON_MAX_DURATION
from tags.models import TicketTag, TicketIntent
from tags.serializers import TicketTagSerializer, TicketIntentSerializer
from .models import (
    Agent,
    AgentTemplate,
    AgentTransferableToRelationship,
    VoiceConfig,
    ChatConfig,
    MobileNumbers,
    AgentAction,
    AgentPolicy,
    Experiment,
    ExperimentGroup,
    TestCase,
    TestCaseAssignment,
    TestCaseTemplate,
    TestResult,
    TestSuiteRun,
    SharedPolicyTemplate,
    SharedPolicyVersion,
    AgentSharedPolicyAttachment,
)
from actions.models import LLMActionVersion
from agents.types import (
    AgentType,
    SupportedChannel,
    PostConversationSource,
    InactivityConfig,
    Guardrail,
    RAGConfig,
    WelcomeMessage,
    HumanTransferConfig,
    CloseTicketConfig,
    ExecutableCode,
    ClientSideTool,
    IdentityConfig,
    TranscriptionConfig,
    TranscriptionService,
    ExperimentStatus,
    SimulationResult,
    VoicemailConfig,
    SMSConfig,
    DWRConfig,
    CallDurationConfig,
    StagedChanges,
    MCPConfig,
    CustomTransferCode,
)
from shared.enums import (
    Language,
    VoiceProvider,
    get_supported_tts_models,
    is_stt_provider_supported,
    is_tts_model_supported,
)
from voices.models import Voice
from shared.utils.pydantic_model_generator import generate_pydantic_model
from agents.defaults import default_welcome_message_config, default_recording_config
from agents.models.helpers import default_transcription_config
from .voice_validators import VoiceValidators
from .utils import validate_alphaspace, validate_ivr_input
from services.types import AgentMemoryStatus
import tiktoken
from agents.models import AgentTemplateChangeLog
from agents.models import SharedCodeTemplate, SharedCodeVersion, SharedCodeKind, AgentSharedCodeAttachment
from logger import Backend
from constants import VOICE_RESPONSE_SEPARATOR
from agents.utils import is_voice_update_context

GPT4_ENCODER = tiktoken.encoding_for_model("gpt-4")

class VoiceConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = VoiceConfig
        fields = '__all__'
        read_only_fields = ('agent',)

    def update(self, instance: VoiceConfig, validated_data: dict):            
        #sip transfer and warm transfer cannot be enabled at the same time
        if validated_data.get('should_transfer_using_sip_refer') and validated_data.get('warm_transfer_config').get('enabled'):
            raise serializers.ValidationError("SIP transfer and warm transfer cannot be enabled at the same time")
            
        return super().update(instance, validated_data)
    
    def validate_transcription_config(self, transcription_config: dict):
        # Ensure prompt is None for non-GPT-4O transcription services
        if transcription_config.get('service') not in [TranscriptionService.GPT_4O_TRANSCRIBER, TranscriptionService.GPT_4O_MINI_TRANSCRIBER]:
            transcription_config['prompt'] = None
            
        # Validate with the Pydantic model
        TranscriptionConfig.model_validate(transcription_config)
        return transcription_config
    
    def validate_inactivity_config(self, inactivity_config: dict):
        InactivityConfig.model_validate(inactivity_config)
        return inactivity_config
    
    def validate_sensitivity_threshold(self, value: float):
        if value < 0 or value > 1:
            raise serializers.ValidationError("Sensitivity threshold must be between 0 and 1")
        return value
    
    def validate_min_silence_duration(self, value: float):
        if value < 0:
            raise serializers.ValidationError("Min silence duration must be greater than 0")
        return value
    
    def validate_min_speech_duration_seconds(self, value: float):
        if value < 0:
            raise serializers.ValidationError("Min speech duration seconds must be greater than 0")
        return value
    
    def validate_voicemail_config(self, voicemail_config: dict):
        VoicemailConfig.model_validate(voicemail_config)
        return voicemail_config
    
    def validate_sms_config(self, sms_config: dict):
        SMSConfig.model_validate(sms_config)
        return sms_config
    
    def validate_dwr_config(self, dwr_config: dict):
        DWRConfig.model_validate(dwr_config)
        return dwr_config

    def validate_call_duration_config(self, call_duration_config: dict):
        CallDurationConfig.model_validate(call_duration_config)

        if call_duration_config.get('transfer_on_max_duration'):
            phone = call_duration_config.get('transfer_phone_number', '')
            if phone:
                try:
                    call_duration_config['transfer_phone_number'] = _clean_and_validate_phone_number(phone)
                except ValueError as e:
                    raise serializers.ValidationError(f"Invalid transfer phone number: {e}")

        return call_duration_config

    def validate(self, attrs: dict) -> dict:
        """Cross-field validation for language and STT provider compatibility."""
        # Get language from attrs or instance
        language_value = attrs.get('language')
        if language_value is None and self.instance:
            language_value = self.instance.language

        # Get transcription service from attrs, instance, or default
        transcription_config = attrs.get('transcription_config')
        if transcription_config is None:
            if self.instance and self.instance.transcription_config:
                transcription_config = self.instance.transcription_config
            else:
                # For creates or when instance has no config, use default
                transcription_config = default_transcription_config()

        # Validate language-provider compatibility
        # Both language_value and transcription_config are guaranteed to be populated
        # by the fallback logic above
        service_value = transcription_config.get('service')
        if service_value:
            try:
                language_enum = Language(language_value)
                service_enum = TranscriptionService(service_value)
                if not is_stt_provider_supported(language_enum, service_enum):
                    raise serializers.ValidationError({
                        'transcription_config': f"STT provider '{service_value}' is not supported for language '{language_value}'. "
                                                f"Please select a compatible provider."
                    })
            except ValueError:
                # If language or service is not a valid enum, let other validation handle it
                pass

        return attrs

class ChatConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChatConfig
        fields = '__all__'
        read_only_fields = ('agent',)


class MobileNumbersSerializer(serializers.ModelSerializer):
    class Meta:
        model = MobileNumbers
        fields = '__all__'

    live_agent_id = serializers.SerializerMethodField()
    draft_agent_id = serializers.SerializerMethodField()

    def validate_description(self, value):
        """Validate that description is a string and within length limits."""
        if value is None:
            value = ''
        if not isinstance(value, str):
            raise serializers.ValidationError("Description must be a string")
        if len(value) > 500:
            raise serializers.ValidationError("Description must not exceed 500 characters")
        return value

    def get_live_agent_id(self, obj: MobileNumbers) -> str | None:
        try:
            agent_template: AgentTemplate = AgentTemplate.objects.get(id=obj.agent_template_id)
            return agent_template.live_version.id if agent_template.live_version else None
        except Exception as e:
            Backend.error(f"Error retrieving live agent ID: {str(e)}")
            return None
    
    def get_draft_agent_id(self, obj: MobileNumbers) -> str | None:
        try:
            agent_template: AgentTemplate = AgentTemplate.objects.get(id=obj.agent_template_id)
            draft = agent_template.draft_version()
            if draft is None:
                Backend.warning(f"No draft found for agent_template {obj.agent_template_id}")
            return draft.id if draft else None
        except Exception as e:
            Backend.error(f"Error retrieving draft agent ID: {str(e)}")
            return None

class LLMActionSerializer(serializers.ModelSerializer):
    team_id = serializers.SerializerMethodField()

    def get_team_id(self, obj):
        """Expose team_id for agents service (LLMActionVersion model expects team_id, not team)."""
        return str(obj.team_id) if obj.team_id else None

    class Meta:
        model = LLMActionVersion
        fields = '__all__'

class AgentPreviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = AgentTemplate
        fields = '__all__'

    live_agent_id = serializers.SerializerMethodField()
    draft_agent_id = serializers.SerializerMethodField()

    def get_live_agent_id(self, obj: AgentTemplate):
        try:
            return obj.live_version.id if obj.live_version else None
        except Exception as e:
            Backend.error(f"Error retrieving live agent ID: {str(e)}")
            return None
    
    def get_draft_agent_id(self, obj: AgentTemplate):
        try:
            draft = obj.draft_version()
            return draft.id if draft else None
        except Exception as e:
            Backend.error(f"Error retrieving draft agent ID: {str(e)}")
            return None

    latest_version = serializers.SerializerMethodField()

    def get_latest_version(self, obj: AgentTemplate):
        latest = obj.latest_version()
        return latest.id if latest else None

    def validate_boosted_words(self, boosted_words: list[str]):
        """Validate that boosted words are strings and not too long"""
        for word in boosted_words:
            if not isinstance(word, str):
                raise serializers.ValidationError("Each boosted word must be a string")
            if len(word) > 200:
                raise serializers.ValidationError(f"Boosted word '{word}' exceeds maximum length of 200 characters")
        
        return boosted_words

class AgentConfigValidator:
    """
    Validator class for agent configurations that can be used across serializers and services.
    """
    @staticmethod
    def validate_human_transfer_config(human_transfer_config: dict, agent_type: str = None) -> dict:
        """
        Validates that human transfer configuration has required fields when enabled.
        
        Args:
            human_transfer_config: The human transfer configuration dictionary
            agent_type: The type of agent (VOICE, CHAT, REASONING)
            
        Raises:
            ValueError: If validation fails
        """
        if human_transfer_config.get('enabled', False):
            transfer_reasons = human_transfer_config.get('transfer_reasons', [])
            if not transfer_reasons or len(transfer_reasons) == 0:
                raise ValueError("At least one transfer reason must be provided when human transfer is enabled")
            
            # Validate each transfer reason has name and description and ivr input is a valid DTMF code
            for i, reason in enumerate(transfer_reasons):
                name = reason.get('name') 
                description = reason.get('description')

                if not name:
                    raise ValueError(f"Transfer reason #{i+1} is missing an internal tag")
                
                # Check for reserved keywords
                if name == RESERVED_TRANSFER_REASON_MAX_DURATION:
                    raise ValueError(f"Transfer reason #{i+1}: '{RESERVED_TRANSFER_REASON_MAX_DURATION}' is a reserved keyword and cannot be used as a transfer reason name")
                
                if not description:
                    raise ValueError(f"Transfer reason #{i+1} is missing a description")
                
                validate_alphaspace(name, "Transfer reason", "internal tag", i, include_special_chars=True)
                
                # Only validate phone numbers for voice agents
                if agent_type == AgentType.VOICE:
                    if not reason.get('phone_number'):
                        raise ValueError(f"Transfer reason #{i+1} is missing a phone number")
                    try:
                        reason['phone_number'] = _clean_and_validate_phone_number(reason.get('phone_number'))
                    except ValueError as e:
                        raise ValueError(f"Transfer reason #{i+1} has an invalid phone number: {e}")
                    
            if human_transfer_config.get('enable_ivr_input'):
                for reason in transfer_reasons:
                    validate_ivr_input(reason.get('ivr_input', ""))

        # Validate custom_transfer_code if present
        custom_transfer_code = human_transfer_config.get('custom_transfer_code') or {}
        if custom_transfer_code.get('enabled', False):
            code = custom_transfer_code.get('code', '')
            if not code or not code.strip():
                raise ValueError("Custom transfer code must not be empty when enabled")
                    
        return human_transfer_config
    @staticmethod
    def validate_close_ticket_config(close_ticket_config: dict) -> None:
        """
        Validates that close ticket configuration has required fields when enabled.
        
        Args:
            close_ticket_config: The close ticket configuration dictionary
            
        Raises:
            ValueError: If validation fails
        """
        if close_ticket_config.get('enabled', False):
            close_reasons = close_ticket_config.get('close_reasons', [])
            if not close_reasons or len(close_reasons) == 0:
                raise ValueError("At least one close reason must be provided when end conversation is enabled")
            
            # Validate each hangup reason has name and description
            for i, reason in enumerate(close_reasons):
                name = reason.get('name')
                description = reason.get('description')
                if not name:
                    raise ValueError(f"Hangup reason #{i+1} is missing an internal tag")
                if not description:
                    raise ValueError(f"Hangup reason #{i+1} is missing a description")

                validate_alphaspace(name, "Hangup reason", "internal tag", i, include_special_chars=True)

class AgentPolicySerializer(serializers.ModelSerializer):
    """
    Serializer for the AgentPolicy model that includes all policy components.
    """
    class Meta:
        model = AgentPolicy
        fields = "__all__"

class UserLogsSerializer(serializers.Serializer):
    last_locked_by_id = serializers.CharField(allow_null=True)
    last_locked_by_name = serializers.CharField(allow_null=True)
    last_locked_date = serializers.DateTimeField(allow_null=True)
    last_edited_by_id = serializers.CharField(allow_null=True)
    last_edited_by_name = serializers.CharField(allow_null=True)
    last_edited_date = serializers.DateTimeField(allow_null=True)
    last_published_by_id = serializers.CharField(allow_null=True)
    last_published_by_name = serializers.CharField(allow_null=True)
    last_published_date = serializers.DateTimeField(allow_null=True)
    

class AgentSerializer(serializers.ModelSerializer):
    initial_speaker = serializers.CharField(required=False)
    starting_static_message = serializers.CharField(read_only=True)
    is_draft = serializers.SerializerMethodField(read_only=True)
    is_live = serializers.SerializerMethodField(read_only=True)
    agent_memory_status = serializers.SerializerMethodField(read_only=True)
    user_logs = UserLogsSerializer(read_only=False)

    custom_fields = serializers.SerializerMethodField(read_only=True)
    system_prompt_config = serializers.JSONField(required=False, allow_null=False)
    
    class Meta:
        model = Agent
        fields = '__all__'
        # Prevent modification of the ID/commit_message from the API
        read_only_fields = (
            'id',
            'commit_message',
            'last_prompt_build_log_id'
        )

        
    # Nested serializers for related fields
    voice_config = VoiceConfigSerializer(allow_null=True)  # One-to-One relationship
    # Use a structured serializer but keep flat JSON shape via to_representation
    chat_config = ChatConfigSerializer(source='chat_settings', required=False, allow_null=True)
    agent_template = AgentPreviewSerializer(read_only=True)  # Foreign Key relationship
    policies = AgentPolicySerializer(read_only=False)  # Include the full policy data and allow updates

    actions = serializers.SerializerMethodField()
    tags = serializers.SerializerMethodField()
    intents = serializers.SerializerMethodField()
    mobile_numbers = serializers.SerializerMethodField()
    
    # Convert timestamps to milliseconds for frontend compatibility
    created_at = serializers.SerializerMethodField()
    updated_at = serializers.SerializerMethodField()

    # Types only available in agent template
    agent_type = serializers.CharField(source='agent_template.agent_type', read_only=True)
    name = serializers.CharField(source='agent_template.name', read_only=True)
    description = serializers.CharField(source='agent_template.description', read_only=True)
    org_id = serializers.CharField(source='agent_template.org_id', read_only=True)
    # Version-level configs (moved from AgentTemplate)
    recording_config = serializers.JSONField(read_only=True)
    boosted_words = serializers.ListField(read_only=True)
    session_analysis_config = serializers.JSONField(read_only=True)
    
    # List of actions to be associated with the agent
    action_mappings = serializers.ListField(write_only=True, required=False)

    # Experimentation fields
    experiment_id = serializers.SerializerMethodField()
    
    # Approval info
    approval_info = serializers.SerializerMethodField()

    def get_is_draft(self, obj: Agent):
        return obj.is_draft
    
    def get_is_live(self, obj: Agent):
        return obj.is_live
    
    def get_mobile_numbers(self, obj: Agent):
        """
        Get all mobile numbers associated with this agent.
        """
        mobile_numbers = MobileNumbers.objects.filter(
            agent_template_id=obj.agent_template.id,
            active=True
        )
        
        return [{
            'id': number.id,
            'number': number.number,
            'provider': number.provider
        } for number in mobile_numbers]

    def get_experiment_id(self, obj: Agent) -> str | None:
        # Get the group from the context
        if self.context:
            group: ExperimentGroup | None = self.context.get('experiment_group')
            # Access the experiment via the group if it exists
            return group.experiment.id if group and group.experiment else None
        return None

    def get_created_at(self, obj: Agent):
        return int(obj.created_at.timestamp() * 1000)
    
    def get_updated_at(self, obj: Agent):
        return int(obj.updated_at.timestamp() * 1000)
    
    def get_agent_memory_status(self, obj: Agent):
        """Get the memory status of the agent based on the token count in the system prompt"""
        
        if not obj.system_prompt:
            return AgentMemoryStatus.HIGH

        tokens_count = len(GPT4_ENCODER.encode(obj.system_prompt))

        agent_memory_status = AgentMemoryStatus.FULL if tokens_count >= 20000 else AgentMemoryStatus.LOW if tokens_count >= 14000 else AgentMemoryStatus.HIGH

        return agent_memory_status
    
    def get_custom_fields(self, obj: Agent):
        """Resolve active custom fields from attachment system based on agent scope.

        Handles precedence: AGENT > TEMPLATE > TEAM > ORG

        NOTE: Potential N+1 query - consider prefetching if serializing multiple agents.
        Prefetch 'agent_template__team' to avoid additional queries.
        """
        from custom_fields.services import resolve_active_fields

        try:
            org_id = str(obj.agent_template.org_id) if obj.agent_template else None
            if not org_id:
                return []
            return resolve_active_fields(org_id=org_id, agent_id=str(obj.id))
        except Exception as e:
            Backend.error(f"Failed to resolve custom fields for agent {obj.id}: {e}")
            return []
    
    def to_representation(self, instance: Agent):
        # Track serialization timing
        repr_start = time.perf_counter()
        
        Backend.info(
            f"Serializing agent {instance.id} (type: {instance.agent_template.agent_type})",
            api="agent_serializer",
            response={
                "agent_id": str(instance.id),
                "agent_type": instance.agent_template.agent_type
            }
        )
        
        data = super().to_representation(instance)

        super_duration = round((time.perf_counter() - repr_start) * 1000, 2)
        
        Backend.info(
            f"Agent {instance.id}: super().to_representation took {super_duration}ms",
            api="agent_serializer",
            response={
                "agent_id": str(instance.id),
                "super_duration_ms": super_duration
            }
        )
        
        draft_version = instance.agent_template.draft_version() if instance.agent_template else None
        if draft_version:
            # Get the draft version's locking information if it exists
            draft_agent_id = draft_version.id
            try:
                draft = Agent.objects.get(id=draft_agent_id)
                if 'user_logs' in data:
                    data['user_logs'].update({
                        'last_locked_by_id': draft.last_locked_by_id,
                        'last_locked_by_name': draft.last_locked_by_name,
                        'last_locked_date': draft.last_locked_date.isoformat() if draft.last_locked_date else None
                    })

            except Agent.DoesNotExist:
                pass

            # Get whether the agent template has an experiment running or not
            running_experiments = Experiment.objects.filter(
                status=ExperimentStatus.RUNNING,
                agent_template=instance.agent_template
            )
                    
            # If there are any running experiments return True
            if running_experiments.exists():
                data['agent_template']['is_an_experiment_active'] = True
            else:
                data['agent_template']['is_an_experiment_active'] = False

        # Enrich identities with voice name information if agent has voice settings
        # Do this for VOICE templates and MULTI_MODAL when channel=='voice' so UI labels match.
        channel = (self.context and str(self.context.get('channel') or '').lower()) if self.context else None
        is_voice_read = is_voice_update_context(instance.agent_template.agent_type, channel)
        if is_voice_read and 'identity_config' in data:
            identities = data['identity_config'].get('identities', [])
            
            for i, identity in enumerate(identities):
                if 'voice_settings' in identity and 'voice_id' in identity['voice_settings']:
                    voice_id = identity['voice_settings']['voice_id']
                    
                    # Get voice name from the Voice model
                    try:
                        voice = Voice.objects.get(provider_voice_id=voice_id)
                        # Add voice name to the identity
                        data['identity_config']['identities'][i]['voice_settings']['voice_name'] = voice.name
                    except Voice.DoesNotExist:
                        # If voice is not found in database, use a default placeholder
                        data['identity_config']['identities'][i]['voice_settings']['voice_name'] = "Unknown Voice"
                        Backend.error(f"Unable to find associated voice with Voice ID: {voice_id}, traceback: {traceback.format_exc()}")
        
        # Prepare system_prompt: strip voice-only guidelines for chat responses
        try:
            prompt_val = instance.system_prompt
            if channel == SupportedChannel.CHAT and isinstance(prompt_val, str):
                if VOICE_RESPONSE_SEPARATOR in prompt_val:
                    prompt_val = prompt_val.split(VOICE_RESPONSE_SEPARATOR)[0].rstrip()
            data['system_prompt'] = prompt_val
        except Exception:
            pass

        # In chat context, do not include voice_config in the payload
        if channel == SupportedChannel.CHAT and 'voice_config' in data:
            data.pop('voice_config', None)

        # Resolve post-conversation code from shared library reference when attached
        if instance.post_conversation_code_version_id:
            ref = instance.post_conversation_code_version
            data['post_conversation_source'] = PostConversationSource.REF
            data['post_conversation_code_ref'] = {
                'id': ref.id,
                'version': None if ref.version is None else float(ref.version),
                'status': 'draft' if ref.version is None else 'published',
                'template_id': ref.template_id,
                'template_name': ref.template.name,
                'created_by_id': ref.created_by_id,
                'created_by_name': ref.created_by_name,
                'created_at': ref.created_at.isoformat(),
            }
            # Always serve resolved code to downstream consumers
            data['post_conversation_code'] = ref.code or ''
        else:
            data['post_conversation_source'] = PostConversationSource.INLINE
        # In voice context, do not include chat_config in the payload (symmetric to chat)
        if channel == SupportedChannel.VOICE and 'chat_config' in data:
            data.pop('chat_config', None)

        # ------------------------------------------------------------------
        # Merge shared executable block attachments into executable_code_blocks
        # ------------------------------------------------------------------
        try:
            inline_blocks = data.get('executable_code_blocks') or []
            # Build a map to allow attached blocks to override by name
            merged_by_name = {b.get('name'): b for b in inline_blocks if isinstance(b, dict) and b.get('name')}

            attachments = (
                AgentSharedCodeAttachment.objects
                .select_related('template', 'version', 'template__team')
                .filter(agent=instance)
            )

            refs_payload = []
            for att in attachments:
                tpl = att.template
                ver = att.version
                # Only consider executable_block templates
                if tpl.kind != SharedCodeKind.EXECUTABLE_BLOCK.value:
                    continue
                # Construct ExecutableCode-like payload
                merged_by_name[tpl.name] = {
                    'name': tpl.name,
                    'description': tpl.description or '',
                    'code': ver.code or '',
                    'input_schema': ver.input_schema or {},
                    'is_active': bool(tpl.is_active),
                }
                try:
                    refs_payload.append({
                        'id': str(att.id),
                        'template_id': tpl.id,
                        'template_name': tpl.name,
                        'version_id': ver.id,
                        'version': None if ver.version is None else float(ver.version),
                        'status': 'draft' if ver.version is None else 'published',
                        'created_by_id': ver.created_by_id,
                        'created_by_name': ver.created_by_name,
                        'created_at': ver.created_at.isoformat(),
                    })
                except Exception:
                    # Best-effort; do not block serialization for ancillary metadata
                    pass

            data['executable_code_blocks'] = list(merged_by_name.values())
            if refs_payload:
                data['executable_code_block_refs'] = refs_payload
        except Exception as e:
            Backend.error(f"Error merging executable code attachments: {e}")

        # Log final serialization stats
        total_duration = round((time.perf_counter() - repr_start) * 1000, 2)
        
        Backend.info(
            f"Agent {instance.id}: Full serialization completed in {total_duration}ms",
            api="agent_serializer",
            response={
                "agent_id": str(instance.id),
                "total_duration_ms": total_duration,
                "tags_count": len(data.get('tags', [])),
                "intents_count": len(data.get('intents', [])),
                "actions_count": len(data.get('actions', [])),
                "transferable_agents_count": len(data.get('all_possible_transferable_agents', []))
            }
        )

        return data
    
    def create(self, validated_data: dict):
        # Use the custom create method from the model
        return Agent.create(**validated_data)
    
    def get_actions(self, obj: Agent):
        action_agent_links = AgentAction.objects.filter(agent=obj).select_related('action')

        final_data = []
        for action in action_agent_links:
            point = LLMActionSerializer(action.action).data
            point['is_available_to_llm'] = action.is_available_to_llm
            final_data.append(point)

        return final_data

    def get_tags(self, obj: Agent):
        start = time.perf_counter()
        
        tags = TicketTag.objects.filter(org_id=obj.agent_template.org_id, intent__team_id=obj.agent_template.team_id)
        result = [TicketTagSerializer(tag).data for tag in tags]
        
        duration = round((time.perf_counter() - start) * 1000, 2)
        
        Backend.info(
            f"Agent {obj.id}: get_tags loaded {len(result)} tags in {duration}ms",
            api="get_tags",
            response={
                "agent_id": str(obj.id),
                "tags_count": len(result),
                "tags_duration_ms": duration
            }
        )
        
        return result
    
    def get_intents(self, obj: Agent):
        start = time.perf_counter()
        
        # Scope intents to the same team as the agent template
        intents = TicketIntent.objects.filter(org_id=obj.agent_template.org_id, team_id=obj.agent_template.team_id)
        result = [TicketIntentSerializer(intent).data for intent in intents]
        
        duration = round((time.perf_counter() - start) * 1000, 2)
        
        Backend.info(
            f"Agent {obj.id}: get_intents loaded {len(result)} intents in {duration}ms",
            api="get_intents",
            response={
                "agent_id": str(obj.id),
                "intents_count": len(result),
                "intents_duration_ms": duration
            }
        )
        
        return result
    
    def update(self, instance: Agent, validated_data: dict):        
        # Enforce mutual exclusivity: when a shared code reference is attached, block inline post-conversation edits
        if instance.post_conversation_code_version_id:
            if 'post_conversation_code' in validated_data and validated_data.get('post_conversation_code') != '':
                raise serializers.ValidationError(
                    'Cannot set post_conversation_code when a library reference is attached. Detach or clear inline code.'
                )
            staged = validated_data.get('staged_changes')
            if isinstance(staged, dict) and 'post_conversation_code' in staged and staged.get('post_conversation_code') != '':
                raise serializers.ValidationError(
                    'Cannot stage post_conversation_code when a library reference is attached. Detach first.'
                )

        # Ignore executable blocks that are provided by shared attachments on update
        # so FE auto-save payloads that include merged attached blocks don't error.
        try:
            attached_names = set(
                AgentSharedCodeAttachment.objects.filter(agent=instance).values_list('template__name', flat=True)
            )
            incoming_blocks = validated_data.get('executable_code_blocks')
            if incoming_blocks:
                filtered_blocks = [
                    b for b in incoming_blocks
                    if (b or {}).get('name') not in attached_names
                ]
                # If nothing left after filtering, drop the key to avoid downstream validation
                if len(filtered_blocks) == 0:
                    validated_data.pop('executable_code_blocks', None)
                else:
                    validated_data['executable_code_blocks'] = filtered_blocks
        except Exception:
            # If lookup fails, proceed without filtering
            pass

        # Check if we need to reset welcome messages
        if validated_data.get('initial_speaker') == 'AI_FIRST' and (validated_data.get('welcome_message_config') is None or validated_data.get('welcome_message_config') == {}):
            validated_data['welcome_message_config'] = default_welcome_message_config(instance.agent_template.agent_type)
            
        # Update rag_config.final_doc_count based on kb_configs length if present
        if 'rag_config' in validated_data:
            rag_config = validated_data['rag_config']
            kb_configs = rag_config.get('kb_configs', [])
            
            # Set final_doc_count based on kb_configs length
            if len(kb_configs) > 0:
                rag_config['final_doc_count'] = 5
            else:
                rag_config['final_doc_count'] = 0

        # Handle nested voice_config update
        voice_config_data = validated_data.pop('voice_config', None)
        # Only allow voice updates for VOICE templates or MULTI_MODAL in voice channel
        channel_value = (self.context and str(self.context.get('channel') or '').lower()) if self.context else None
        is_voice_update = is_voice_update_context(instance.agent_template.agent_type, channel_value)
        if voice_config_data and is_voice_update:
            voice_config_serializer = VoiceConfigSerializer(
                instance.voice_config,
                data=voice_config_data,
                partial=True
            )
            if voice_config_serializer.is_valid():
                voice_config_serializer.save()
            else:
                raise serializers.ValidationError({
                    'voice_config': f"{voice_config_serializer.errors} and message: {voice_config_serializer.error_messages}"
                })

        # Handle chat_config update (for MULTI_MODAL or CHAT channel updates)
        # Chat validation/update: if channel in context is 'chat' or template is CHAT
        is_chat_update = (
            (self.context and str(self.context.get('channel') or '').lower() == SupportedChannel.CHAT) or
            instance.agent_template.agent_type == AgentType.CHAT
        )
        chat_settings_data = validated_data.pop('chat_settings', None)
        if chat_settings_data is not None and is_chat_update:
            try:
                # Update via one-to-one relation (mirrors voice_config handling)
                chat_obj = instance.chat_settings
                chat_serializer = ChatConfigSerializer(chat_obj, data=chat_settings_data, partial=True)
                chat_serializer.is_valid(raise_exception=True)
                chat_serializer.save()
            except Exception as e:
                raise serializers.ValidationError({'chat_config': f'Invalid chat config: {str(e)}'})

        # Handle nested policies update
        policies_data = validated_data.pop('policies', None)
        if policies_data and instance.policies:
            policies_serializer = AgentPolicySerializer(
                instance.policies,
                data=policies_data,
                partial=True
            )
            if policies_serializer.is_valid():
                policies_serializer.save()
            else:
                raise serializers.ValidationError({
                    'policies': f"{policies_serializer.errors} and message: {policies_serializer.error_messages}"
                })

        #for reasoning agents, welcome message config is not allowed
        if instance.agent_template.agent_type == AgentType.REASONING and validated_data.get('welcome_message_config'):
            raise serializers.ValidationError("Welcome message config is not allowed for reasoning agents")
        
        #for non reasoning agents, output schema is not allowed
        if instance.agent_template.agent_type != AgentType.REASONING and validated_data.get('output_schema'):
            raise serializers.ValidationError("Output schema is not allowed for non reasoning agents")
        
        #do not enable transfer for reasoning agents 
        if instance.agent_template.agent_type == AgentType.REASONING and validated_data.get('human_transfer_config'):
            if validated_data.get('human_transfer_config').get('enabled'):
                raise serializers.ValidationError("Transfer is not allowed for reasoning agents")
            
        #do not enable closing tickets for reasoning agents
        if instance.agent_template.agent_type == AgentType.REASONING and validated_data.get('close_ticket_config'):
            if validated_data.get('close_ticket_config').get('enabled'):
                raise serializers.ValidationError("Closing tickets is not allowed for reasoning agents")

        if validated_data.get('executable_code_blocks'):
            for code_data in validated_data.get('executable_code_blocks'):
                # Validate name is snake_case (valid Python identifier)
                block_name = (code_data.get('name') or '').strip()
                if not re.match(r"^_?[a-z][a-z0-9]*(?:_[a-z0-9]+)*$", block_name):
                    raise serializers.ValidationError(
                        f"Code block name '{block_name}' must be snake_case (e.g., get_user_info)"
                    )

                # Validate input schema
                self._validate_json_schema(code_data.get('input_schema'))

                # The code must return a dict with a assistant_message and store_updates key
                assert "return" in code_data.get('code'), "Executable code must return a value"
                assert "assistant_message" in code_data.get('code'), "Executable code must return an assistant message"
                assert "store_updates" in code_data.get('code'), "Executable code must return a store updates"
                try:
                    ExecutableCode.model_validate(code_data)
                except Exception as e:
                    raise serializers.ValidationError(f"Error validating executable code: {str(e)}")

        action_mappings_data = validated_data.pop('action_mappings', None)

        # Update the main AgentVersion fields
        instance = super().update(instance, validated_data)

        print(f"Action mappings data: {action_mappings_data}")
        if action_mappings_data is not None:
            # Clear existing agent actions for this agent
            AgentAction.objects.filter(agent=instance).delete()

            for mapping in action_mappings_data:
                print(f"Mapping: {mapping}")
                AgentAction.objects.create(
                    agent=instance,
                    action=mapping['action'],
                    is_available_to_llm=mapping.get('is_available_to_llm', False)
                )

        # Validate client-side tool calls (shape + JSON schema)
        if validated_data.get('client_side_tool_calls'):
            for tool_data in validated_data.get('client_side_tool_calls'):
                # Validate input schema shape if provided
                self._validate_json_schema(tool_data.get('input_schema'))

                try:
                    ClientSideTool.model_validate(tool_data)
                except Exception as e:
                    raise serializers.ValidationError(f"Error validating client-side tool call: {str(e)}")
                
        #identities validation 
        # Handle voice settings based on channel/type
        is_chat_context = (
            (self.context and str(self.context.get('channel') or '').lower() == 'chat') or
            instance.agent_template.agent_type == AgentType.CHAT
        )
        if 'identity_config' in validated_data and is_chat_context:
            # Preserve any existing voice_settings when saving in chat context
            try:
                existing_identities = (instance.identity_config or {}).get('identities', [])
                new_identities = validated_data['identity_config'].get('identities', [])
                for i in range(min(len(existing_identities), len(new_identities))):
                    if 'voice_settings' not in new_identities[i] and 'voice_settings' in existing_identities[i]:
                        new_identities[i]['voice_settings'] = existing_identities[i]['voice_settings']
            except Exception:
                # Best-effort preservation; if structure unexpected, proceed without altering
                pass

        # Throw error if voice settings are not present for voice agents
        # Applies only to VOICE templates, or MULTI_MODAL when channel is 'voice'.
        if 'identity_config' in validated_data and is_voice_update:
            # In voice context, require voice_settings for every identity
            for identity in validated_data['identity_config']['identities']:
                if 'voice_settings' not in identity:
                    raise serializers.ValidationError("Voice settings are required for all identities in voice agents")

        # Ensure recording config exists on the agent (version-level)
        if not instance.recording_config:
            instance.recording_config = default_recording_config(instance.agent_template.agent_type)
            instance.save(update_fields=['recording_config'])

        # After all updates are done
        instance = super().update(instance, validated_data)

        # Also update the agent template's updated_at field
        instance.agent_template.save(update_fields=['updated_at'])
        
        return instance
    
    def validate_guardrails(self, guardrails: list[dict]):
        for guardrail in guardrails:
            Guardrail.model_validate(guardrail)
        return guardrails

    def validate_inactivity_config(self, inactivity_config: dict):
        # Validate with the Pydantic model
        InactivityConfig.model_validate(inactivity_config)
        
        # Check that each step's sample_messages is not empty when enabled
        if inactivity_config.get('enabled', True):
            steps = inactivity_config.get('steps', [])
            for i, step in enumerate(steps):
                sample_messages = step.get('sample_messages', [])
                if not sample_messages:
                    raise serializers.ValidationError(f"Step #{i+1} must have a message")
        
        return inactivity_config
    
    def validate_system_prompt_config(self, system_prompt_config: dict):
        """Validate and normalize the sectional system prompt config."""
        try:
            # Validate shape using Pydantic and return normalized dict
            return SystemPromptConfig.model_validate(system_prompt_config).model_dump()
        except Exception as e:
            raise serializers.ValidationError(f"Invalid system_prompt_config: {str(e)}")

    def validate_rag_config(self, rag_config: dict):
        RAGConfig.model_validate(rag_config)
        return rag_config

    def validate_mcp_config(self, mcp_config: dict):
        """Validate/normalize MCP config for this agent."""
        try:
            return MCPConfig.model_validate(mcp_config).model_dump()
        except Exception as e:
            raise serializers.ValidationError(f"Invalid MCP config: {str(e)}")
    
    def validate_is_public(self, is_public: bool):
        mobile_number = MobileNumbers.objects.filter(agent_id=self.instance.id).first()
        if mobile_number and not is_public:
            raise serializers.ValidationError("Cannot make a voice agent private if it has a mobile number attached to it")
        return is_public

    def validate_welcome_message_config(self, welcome_message_config: dict):
        # Get the initial_speaker value - either from the data being validated or from the instance
        initial_speaker = self.initial_data.get('initial_speaker', None)
        if initial_speaker is None and self.instance:
            raise serializers.ValidationError("An initial speaker is required.")
        
        # Check if welcome messages are empty when AI speaks first
        if initial_speaker == 'AI_FIRST':
            if welcome_message_config is not None and len(welcome_message_config.get('welcome_messages', [])) == 0:
                raise serializers.ValidationError("Welcome messages cannot be empty when AI speaks first. Please provide at least one welcome message.")

            # Validate each message
            for i, message in enumerate(welcome_message_config.get('welcome_messages', [])):
                WelcomeMessage.model_validate(message)
                
                # Check if text field is empty
                if not message.get('text', '').strip():
                    raise serializers.ValidationError(f"Welcome message #{i+1} must have non-empty text content")
            
        return welcome_message_config
    
    def validate_human_transfer_config(self, human_transfer_config: dict):
        HumanTransferConfig.model_validate(human_transfer_config)
        agent_type = self.instance.agent_template.agent_type if self.instance else None
        validated_human_transfer_config = AgentConfigValidator.validate_human_transfer_config(human_transfer_config, agent_type=agent_type)
        return validated_human_transfer_config
    
    def validate_close_ticket_config(self, close_ticket_config: dict):
        CloseTicketConfig.model_validate(close_ticket_config)
        AgentConfigValidator.validate_close_ticket_config(close_ticket_config)
        return close_ticket_config
    
    def _validate_json_schema(self, schema: dict):
        try:
            model = generate_pydantic_model(schema, "Schema")
        except Exception as e:
            Backend.error(f"Error generating schema: {str(e)}, traceback: {traceback.format_exc()}")
            raise serializers.ValidationError(f"Error generating schema: {str(e)}")
        return schema
    
    def validate_variable_store_schema(self, variable_store_schema: dict):
        if variable_store_schema:
            return self._validate_json_schema(variable_store_schema)
        return None
    
    def validate_llm_reasoning_schema(self, llm_reasoning_schema: dict):
        if llm_reasoning_schema:
            return self._validate_json_schema(llm_reasoning_schema)
        return None
    
    def validate_output_schema(self, output_schema: dict):
        if output_schema:
            return self._validate_json_schema(output_schema)
        return None
    
    def validate_initialization_schema(self, initialization_schema: dict):
        if initialization_schema:
            return self._validate_json_schema(initialization_schema)
        return None
    
    def validate_staged_changes(self, staged_changes: dict):
        """Validate staged_changes using the StagedChanges pydantic model"""
        if staged_changes:
            try:
                StagedChanges.model_validate(staged_changes)
            except Exception as e:
                raise serializers.ValidationError(f"Invalid staged_changes: {str(e)}")
        return staged_changes
    
    def validate_identity_config(self, identity_config: dict):
        """Validate identity config using the IdentityConfig pydantic model and voice IDs"""
        IdentityConfig.model_validate(identity_config)

        # Get identities array
        identities = identity_config.get('identities', [])
        
        # Validate each identity's name and voice ID
        for i, identity in enumerate(identities):
            # Validate agent name contains only alphabetical characters and spaces
            agent_name = identity.get('agent_name', '')
            if not agent_name.strip():
                raise serializers.ValidationError(f"Identity #{i+1} agent name cannot be empty")
            if not all(char.isalpha() or char.isspace() for char in agent_name):
                raise serializers.ValidationError(f"Identity #{i+1} agent name must contain only alphabetical characters and spaces")
            
            # Validate timezone
            timezone = identity.get('timezone', DEFAULT_TIMEZONE)
            try:
                pytz.timezone(timezone)
            except pytz.exceptions.UnknownTimeZoneError:
                raise serializers.ValidationError(f"Invalid timezone: {timezone}")

            # Validate voice settings if this is a voice context or a voice-only template
            channel = (self.context and str(self.context.get('channel') or '').lower()) if self.context else None
            from agents.types.base_types import SupportedChannel
            is_voice_context = (channel == SupportedChannel.VOICE) or (self.instance and self.instance.agent_template.agent_type == AgentType.VOICE)
            if is_voice_context:
                voice_settings = identity.get('voice_settings', {})
                voice_provider = voice_settings.get('voice_provider')
                voice_id = voice_settings.get('voice_id')
                voice_model = identity.get('voice_model')
                provider_value = None
                if voice_provider:
                    provider_value = voice_provider.value if hasattr(voice_provider, "value") else str(voice_provider)
                    provider_value = provider_value.lower()

                if isinstance(voice_model, str):
                    voice_model = voice_model.strip()
                    identity['voice_model'] = voice_model
                if voice_model == "":
                    voice_model = None
                    identity['voice_model'] = None
                
                if voice_provider and voice_id:
                    if provider_value == 'elevenlabs':
                        VoiceValidators.validate_elevenlabs_voice_id(voice_id)
                    elif provider_value == 'cartesia':
                        VoiceValidators.validate_cartesia_voice_id(voice_id)

                if voice_model:
                    if not voice_provider:
                        raise serializers.ValidationError(
                            f"Identity #{i+1} voice_provider is required when voice_model is set"
                        )

                    try:
                        provider_enum = VoiceProvider(provider_value)
                    except ValueError:
                        raise serializers.ValidationError(
                            f"Identity #{i+1} has invalid voice_provider '{voice_provider}' for voice_model validation"
                        )

                    if not is_tts_model_supported(provider_enum, voice_model):
                        allowed_models = ", ".join(get_supported_tts_models(provider_enum))
                        raise serializers.ValidationError(
                            f"Identity #{i+1} voice_model '{voice_model}' is invalid for "
                            f"provider '{provider_enum.value}'. Allowed models: [{allowed_models}]"
                        )

        return identity_config

    def validate_boosted_words(self, boosted_words: list[str]):
        """Validate that boosted words are strings and not too long"""
        if not isinstance(boosted_words, list):
            raise serializers.ValidationError("Boosted words must be a list")
        
        for word in boosted_words:
            if not isinstance(word, str):
                raise serializers.ValidationError("Each boosted word must be a string")
            if len(word) > 200:
                raise serializers.ValidationError(f"Boosted word '{word}' exceeds maximum length of 200 characters")
        
        return boosted_words

    def get_approval_info(self, obj: Agent):
        return obj.approval_info.model_dump()


# ---------------------------------------------------------------------------
# Shared Policy Serializers (Templates, Versions, Attachments)
# ---------------------------------------------------------------------------

class SharedPolicyVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = SharedPolicyVersion
        fields = (
            'id', 'version', 'blocks_snapshot', 'runtime_condition_expr', 'computed',
            'workspace', 'published_at',
            'created_at', 'updated_at',
        )


class SharedPolicyTemplateSerializer(serializers.ModelSerializer):
    versions = serializers.SerializerMethodField()
    blocks_draft = serializers.SerializerMethodField()
    # Expose team_id for read responses; writes are handled in views
    team_id = serializers.CharField(read_only=True, allow_null=True)
    attachments_count = serializers.SerializerMethodField()

    class Meta:
        model = SharedPolicyTemplate
        fields = (
            'id', 'org_id', 'team_id', 'name', 'git_name', 'description', 'blocks_draft', 'draft_runtime_condition_expr', 'created_by_id', 'created_at', 'updated_at', 'attachments_count', 'policy_type', 'versions'
        )

    draft_runtime_condition_expr = serializers.SerializerMethodField()

    def get_blocks_draft(self, obj):
        # Read draft content from version row (version=NULL) — the canonical source
        draft = obj.versions.filter(version__isnull=True).first()
        if draft:
            return draft.blocks_snapshot
        return obj.blocks_draft  # Fallback to deprecated column

    def get_draft_runtime_condition_expr(self, obj) -> str:
        draft = obj.versions.filter(version__isnull=True).first()
        if draft:
            return draft.runtime_condition_expr or ''
        return ''

    def get_versions(self, obj):
        # Filter to committed versions only (exclude drafts with version=NULL)
        qs = obj.versions.filter(version__isnull=False)
        return SharedPolicyVersionSerializer(qs, many=True).data

    def get_attachments_count(self, obj) -> int:
        try:
            return obj.agent_attachments.count()
        except Exception:
            return 0



class AgentSharedPolicyAttachmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = AgentSharedPolicyAttachment
        fields = (
            'id', 'agent', 'org_id', 'template', 'pinned_version', 'created_by_id', 'created_at'
        )


class ResolvedSharedPolicyVersionSerializer(serializers.Serializer):
    """Slim serializer for a resolved shared policy version returned with agent attachments.

    Intentionally excludes `computed` to avoid leaking system prompt details outside dev flows.
    Provides flattened `name` and `blocks` taken from `blocks_snapshot`.
    """
    id = serializers.CharField()
    version = serializers.IntegerField()
    name = serializers.SerializerMethodField()
    blocks = serializers.SerializerMethodField()

    def get_name(self, obj: SharedPolicyVersion):
        try:
            snapshot = getattr(obj, 'blocks_snapshot', {}) or {}
            return snapshot.get('name')
        except Exception:
            return None

    def get_blocks(self, obj: SharedPolicyVersion):
        try:
            snapshot = getattr(obj, 'blocks_snapshot', {}) or {}
            return snapshot.get('blocks', [])
        except Exception:
            return []


class AgentAttachmentResolvedSerializer(serializers.Serializer):
    """Serializer for agent attachments list with the resolved version embedded.

    This avoids per-view dict shaping and keeps output consistent.
    """
    template_id = serializers.CharField()
    template_name = serializers.CharField()
    pinned_version_id = serializers.CharField(allow_null=True)
    resolved_version = ResolvedSharedPolicyVersionSerializer()

class AgentTransferableToRelationshipSerializer(serializers.ModelSerializer):
    class Meta:
        model = AgentTransferableToRelationship
        fields = '__all__'
        
    created_at = serializers.SerializerMethodField()
    updated_at = serializers.SerializerMethodField()
    
    def get_created_at(self, obj):
        return int(obj.created_at.timestamp() * 1000) if obj.created_at else None
    
    def get_updated_at(self, obj):
        return int(obj.updated_at.timestamp() * 1000) if obj.updated_at else None

class ChatAgentSerializer(AgentSerializer):
    class Meta:
        model = Agent
        fields = '__all__'

    # For reads: Gets the reasoning actions from 'reasoning_actions' field in the AgentVersion model.
    reasoning_actions = AgentSerializer(many=True, read_only=True)
    # For writes: Accepts a list of reasoning agent ids (primary keys) and save them as a list of AgentVersion objects.
    reasoning_action_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Agent.objects.filter(agent_template__agent_type = AgentType.REASONING), #only filter over reasoning agents
        write_only=True,
        source='reasoning_actions'
    )

    transferable_to_agents = AgentTransferableToRelationshipSerializer(many=True, read_only=True)

    def _create_transferable_to_agents(self, agent: Agent, transferable_to_agents: list[dict] | None):
        if transferable_to_agents is None:
            return
        
        agent_type = agent.agent_template.agent_type
        transferable_to_agents_dict = {transferable_to_agent['to_agent']: transferable_to_agent for transferable_to_agent in transferable_to_agents}
        # Remove self-referential transfers
        if agent.id in transferable_to_agents_dict:
            del transferable_to_agents_dict[agent.id]
        
        # Get all transferable to agents
        to_agents = Agent.objects.filter(id__in=transferable_to_agents_dict.keys(), agent_template__org_id=agent.agent_template.org_id, agent_template__agent_type=agent_type)
        for to_agent in to_agents:
            AgentTransferableToRelationship.objects.create(
                from_agent=agent,
                to_agent=to_agent,
                transfer_instructions=transferable_to_agents_dict[to_agent.id].get('transfer_instructions')
            )

    def update(self, instance: Agent, validated_data: dict):
        reasoning_actions = validated_data.pop('reasoning_actions', [])
        instance.reasoning_actions.set(reasoning_actions)
        transferable_to_agents = validated_data.pop('transferable_to_agents', None)
        instance = super().update(instance, validated_data)

        # Handle transferable to agents separately
        if transferable_to_agents is not None:
            AgentTransferableToRelationship.objects.filter(
                from_agent=instance
            ).delete()
            self._create_transferable_to_agents(instance, transferable_to_agents)

        return instance
    
    def create(self, validated_data: dict):
        reasoning_actions = validated_data.pop('reasoning_actions', [])
        transferable_to_agents = validated_data.pop('transferable_to_agents', None)
        agent = super().create(validated_data)
        agent.reasoning_actions.set(reasoning_actions)
        self._create_transferable_to_agents(agent, transferable_to_agents)
        return agent

    def validate_reasoning_action_ids(self, reasoning_actions: list[Agent]):
        """
        Validate that the reasoning actions added to agent version belong to the same organization as the agent.
        """
        agent_template: AgentTemplate | None = self.instance.agent_template

        if not agent_template:
            raise serializers.ValidationError("Cannot validate reasoning actions without agent context")

        # Filter reasoning actions to ensure they belong to the same org
        invalid_reasoning_actions = [action for action in reasoning_actions if action.agent_template.org_id != agent_template.org_id]
        if invalid_reasoning_actions:
            raise serializers.ValidationError(
                f"Reasoning actions must belong to the same organization as the agent. "
                f"Invalid reasoning actions: {[action.id for action in invalid_reasoning_actions]}"
            )
        return reasoning_actions

class ChatAgentWithTransferableAgentsSerializer(ChatAgentSerializer):
    class Meta:
        model = Agent
        fields = '__all__'

    all_possible_transferable_agents = serializers.SerializerMethodField()

    def get_all_possible_transferable_agents(self, obj: Agent):
        direct_transferable_agents = set(obj.transferable_to_agents.all().values_list('to_agent', flat=True))
        all_transferable_agents = set(direct_transferable_agents)
        queue = list(direct_transferable_agents)
        
        # Do BFS to find all reachable agents
        while queue:
            current_agent_id = queue.pop(0)
            try:
                # Get next level of transferable agents
                next_transferable = AgentTransferableToRelationship.objects.filter(
                    from_agent_id=current_agent_id
                ).values_list('to_agent_id', flat=True)
                
                # Add any new transferable agents to queue and set
                for agent_id in next_transferable:
                    if agent_id not in all_transferable_agents and agent_id != obj.id:
                        queue.append(agent_id)
                        all_transferable_agents.add(agent_id)
            except Agent.DoesNotExist:
                continue
        
        agents = Agent.objects.filter(agent_template__org_id = obj.agent_template.org_id, agent_template__agent_type = obj.agent_template.agent_type, id__in=all_transferable_agents)
        return ChatAgentSerializer(agents, many=True, read_only=True).data

def _clean_and_validate_phone_number(phone_number: str) -> str:
    """
    Cleans and validates a phone number or SIP URI.

    Returns:
        The cleaned and validated phone number with + prefix, or SIP URI as-is
    
    Raises:
        serializers.ValidationError: If phone number is invalid
    """
    # Allow SIP URIs to pass through without phone number validation
    if phone_number.startswith("sip:"):
        return phone_number

    # Clean the phone number - keep only digits and +
    cleaned = "".join(c for c in phone_number if c in "0123456789+")

    if not cleaned.startswith("+"):
        raise serializers.ValidationError("Mobile number must start with + followed by country code")

    # Get digits after the + prefix
    digits = cleaned[1:]

    if not digits.isdigit():
        raise serializers.ValidationError("Mobile number must contain only digits after country code")

    if len(digits) < 8 or len(digits) > 15:
        raise serializers.ValidationError("Mobile number length must be between 8 and 15 digits including country code")

    return f"+{digits}"

class ExperimentGroupSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExperimentGroup
        fields = '__all__'
    
    def validate_traffic_percentage(self, value: float):
        if value < 0 or value > 100:
            raise serializers.ValidationError("Traffic percentage must be between 0 and 100")
        return value
        
class ExperimentSerializer(serializers.ModelSerializer):
    experiment_groups = ExperimentGroupSerializer(many=True, read_only=True)
    control_agent = serializers.SerializerMethodField()
    variants = serializers.SerializerMethodField()
    agent_template_id = serializers.CharField(source='agent_template.id')
    
    created_at = serializers.SerializerMethodField()
    updated_at = serializers.SerializerMethodField()
    
    class Meta:
        model = Experiment
        exclude = ['agent_template']
    
    def get_created_at(self, obj: Experiment):
        return int(obj.created_at.timestamp() * 1000)
    
    def get_updated_at(self, obj: Experiment):
        return int(obj.updated_at.timestamp() * 1000)
    
    def get_control_agent(self, obj: Experiment):
        control_group = obj.experiment_groups.filter(agent=obj.control).first()
        if not control_group:
            return None
        return {
            'agent_id': control_group.agent.id,
            'percentage': control_group.traffic_percentage
        }
    
    def get_variants(self, obj: Experiment):
        variant_groups = obj.experiment_groups.exclude(agent=obj.control)
        return [
            {
                'agent_id': group.agent.id,
                'percentage': group.traffic_percentage
            }
            for group in variant_groups
        ]
    
    def validate(self, data: dict):
        # For updates, check the experiment groups
        if self.instance:
            experiment_groups = self.instance.experiment_groups.all()
            
        # Validate name is required
        if not data.get('name'):
            raise serializers.ValidationError("Experiment name is required")
            
        # Check if any other experiment is running when setting status to RUNNING
        if data.get('status') == ExperimentStatus.RUNNING:
            running_experiments = Experiment.objects.filter(
                status=ExperimentStatus.RUNNING,
                agent_template=data.get('agent_template', self.instance.agent_template if self.instance else None)
            ).exclude(id=self.instance.id if self.instance else None)
            
            if running_experiments.exists():
                raise serializers.ValidationError("Only one experiment can be running at a time")
            
        # Validate control_agent structure
        control_agent = data.get('control_agent')
        if not control_agent:
            raise serializers.ValidationError("control_agent is required")
        if not isinstance(control_agent, dict):
            raise serializers.ValidationError("control_agent must be an object")
        if 'agent_id' not in control_agent:
            raise serializers.ValidationError("control_agent must contain agent_id")
        if 'percentage' not in control_agent:
            raise serializers.ValidationError("control_agent must contain percentage")
        if not isinstance(control_agent['percentage'], (int, float)) or control_agent['percentage'] < 0 or control_agent['percentage'] > 100:
            raise serializers.ValidationError("control_agent percentage must be a number between 0 and 100")
            
        # Validate variants structure
        variants = data.get('variants', [])
        if not isinstance(variants, list):
            raise serializers.ValidationError("variants must be a list")
        if not variants:
            raise serializers.ValidationError("At least one variant is required")
            
        total_percentage = control_agent['percentage']
        agent_ids = {control_agent['agent_id']}
        
        for i, variant in enumerate(variants):
            if not isinstance(variant, dict):
                raise serializers.ValidationError(f"Variant {i+1} must be an object")
            if 'agent_id' not in variant:
                raise serializers.ValidationError(f"Variant {i+1} must contain agent_id")
            if 'percentage' not in variant:
                raise serializers.ValidationError(f"Variant {i+1} must contain percentage")
            if not isinstance(variant['percentage'], (int, float)) or variant['percentage'] < 0 or variant['percentage'] > 100:
                raise serializers.ValidationError(f"Variant {i+1} percentage must be a number between 0 and 100")
                
            total_percentage += variant['percentage']
            if variant['agent_id'] in agent_ids:
                raise serializers.ValidationError(f"Duplicate agent_id found: {variant['agent_id']}")
            agent_ids.add(variant['agent_id'])
            
        if total_percentage != 100:
            raise serializers.ValidationError(f"Total percentage must equal 100 (currently {total_percentage})")
                
        return data
        
    def delete(self, instance: Experiment):
        # Check if experiment has attached phone number
        if hasattr(instance, 'mobile_number') and instance.mobile_number:
            raise serializers.ValidationError("Cannot delete experiment that has an attached phone number. Please reassign or remove the phone number first.")

        # Check if the experiment is running
        if instance.status == ExperimentStatus.RUNNING:
            raise serializers.ValidationError("Cannot delete an experiment that is currently running. Please set its status to Inactive first.")

        instance.delete()


class TestCaseAssignmentSerializer(serializers.ModelSerializer):
    """Serializer for TestCaseAssignment - provides per-agent overrides for test cases."""

    agent_template_id = serializers.CharField(source='agent_template.id', read_only=True)

    class Meta:
        model = TestCaseAssignment
        fields = (
            'id',
            'agent_template_id',
            'variable_store_overrides',
            'initialization_values',
            'real_tool_allow_list',
            'run_initialization_code',
        )
        read_only_fields = fields


class TestCaseAssignmentInputSerializer(serializers.Serializer):
    """Write serializer for per-agent test case assignments."""

    agent_template_id = serializers.CharField()
    variable_store_overrides = serializers.JSONField(required=False, default=dict)
    initialization_values = serializers.JSONField(required=False, default=dict)
    real_tool_allow_list = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        default=list,
    )
    run_initialization_code = serializers.BooleanField(required=False, default=False)

    def validate_variable_store_overrides(self, value):
        """Ensure overrides are a dict."""
        if not isinstance(value, dict):
            raise serializers.ValidationError("variable_store_overrides must be an object")
        return value

    def validate_initialization_values(self, value):
        """Ensure initialization_values are a dict."""
        if not isinstance(value, dict):
            raise serializers.ValidationError("initialization_values must be an object")
        return value


class TestCaseTemplateSerializer(serializers.ModelSerializer):
    """Serializer for TestCaseTemplate - the stable identity for a test case."""

    # Include assignments for reads
    assignments = TestCaseAssignmentSerializer(many=True, read_only=True)

    class Meta:
        model = TestCaseTemplate
        fields = (
            'id',
            'team',
            'org_id',
            'name',
            'git_name',
            'assignments',
            'created_by_id',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('id', 'team', 'org_id', 'git_name', 'assignments', 'created_at', 'updated_at')


class TestCaseSerializer(serializers.ModelSerializer):
    """Serializer for TestCase - a versioned test case (draft or committed)."""

    description = serializers.CharField(required=False, allow_blank=True, default="")

    # Expose template fields for convenience
    name = serializers.CharField(source='test_case_template.name', read_only=True)
    git_name = serializers.CharField(source='test_case_template.git_name', read_only=True)
    template_id = serializers.UUIDField(source='test_case_template.id', read_only=True)
    team_id = serializers.UUIDField(source='test_case_template.team_id', read_only=True)

    # Uses source to traverse through test_case_template - requires prefetch_related
    # in views: prefetch_related(Prefetch('test_case_template__assignments', ...))
    assignments = TestCaseAssignmentSerializer(
        source='test_case_template.assignments', many=True, read_only=True
    )

    # Version info
    is_draft = serializers.BooleanField(read_only=True)
    is_committed = serializers.BooleanField(read_only=True)

    class Meta:
        model = TestCase
        fields = (
            'id',
            'template_id',
            'name',
            'git_name',
            'team_id',
            'description',
            'sample_conversation',
            'when_to_fail',
            'max_steps',
            'simulations_per_run',
            'user_scenario_guide',
            'tags',
            'metadata',
            'workspace',
            'version',
            'is_draft',
            'is_committed',
            'content_hash',
            'published_at',
            'created_at',
            'updated_at',
            'assignments',
        )
        read_only_fields = (
            'id', 'template_id', 'name', 'git_name', 'team_id', 'workspace',
            'version', 'is_draft', 'is_committed', 'content_hash', 'published_at',
            'created_at', 'updated_at', 'assignments',
        )

    def validate_tags(self, value):
        if value is None:
            return []
        if not isinstance(value, list):
            raise serializers.ValidationError("tags must be a list of strings")
        cleaned = []
        for t in value:
            if not isinstance(t, str):
                raise serializers.ValidationError("tags must contain only strings")
            s = t.strip()
            if not s:
                continue
            if len(s) > 64:
                raise serializers.ValidationError("each tag must be <= 64 characters")
            cleaned.append(s)
        seen = set()
        deduped = [x for x in cleaned if not (x in seen or seen.add(x))]
        return deduped

    def validate_sample_conversation(self, sample_conversation: list[dict]):
        try:
            # normalise – we always persist the dict form
            return [OpenAIMessage.model_validate(msg).model_dump() for msg in sample_conversation]
        except Exception as exc:
            raise serializers.ValidationError(f"Invalid sample_conversation payload: {exc}")

    def validate_simulations_per_run(self, simulations_per_run: int):
        if simulations_per_run < 1:
            raise serializers.ValidationError("simulations_per_run must be at least 1")
        elif simulations_per_run > 20:
            # more than 20 simulations per run is not allowed for run time
            raise serializers.ValidationError("simulations_per_run must be 20 or less")
        return simulations_per_run

class TestResultSerializer(serializers.ModelSerializer):
    class Meta:
        model = TestResult
        fields = '__all__'

    test_case = TestCaseSerializer(read_only=True)
    description = serializers.SerializerMethodField()
    name = serializers.SerializerMethodField()
    agent_version = serializers.SerializerMethodField()
    agent_template = serializers.SerializerMethodField()

    def validate_simulation_results(self, simulation_results: list[dict]):
        try:
            return [SimulationResult.model_validate(result).model_dump() for result in simulation_results]
        except Exception as exc:
            raise serializers.ValidationError(f"Invalid simulation_results payload: {exc}")
    
    def get_description(self, obj: TestResult):
        return obj.test_case.description
    
    def get_name(self, obj: TestResult):
        return obj.test_case.name
    
    def get_agent_version(self, obj: TestResult):
        return obj.agent.version

    def get_agent_template(self, obj: TestResult):
        return obj.agent.agent_template.id
    
class CodeBlockAgentSerializer(serializers.Serializer):
    """Serializer for validating incoming agent data for code block execution"""
    id = serializers.CharField(required=True)
    executable_code_blocks = serializers.ListField(required=True)
    variable_store_schema = serializers.DictField(required=False, allow_null=True)

class AgentVersionListSerializer(serializers.ModelSerializer):
    id = serializers.CharField(read_only=True)
    is_live = serializers.BooleanField(read_only=True)
    version = serializers.IntegerField(allow_null=True, read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)
    last_locked_date = serializers.DateTimeField(read_only=True)
    last_locked_by_id = serializers.CharField(read_only=True)
    last_locked_by_name = serializers.CharField(read_only=True)
    last_edited_date = serializers.DateTimeField(read_only=True)
    last_edited_by_id = serializers.CharField(read_only=True)
    last_edited_by_name = serializers.CharField(read_only=True)
    last_published_date = serializers.DateTimeField(read_only=True)
    last_published_by_id = serializers.CharField(read_only=True)
    last_published_by_name = serializers.CharField(read_only=True)
    experiment = serializers.SerializerMethodField()
    agent_template = serializers.SerializerMethodField()
    has_policy_changes = serializers.SerializerMethodField()
    commit_message = serializers.CharField(read_only=True)

    class Meta:
        model = Agent
        fields = ['id', 'is_live', 'version', 'updated_at', 'experiment', 'agent_template', 'has_policy_changes', "last_locked_date", "last_locked_by_id", "last_locked_by_name", "last_edited_date", "last_edited_by_id", "last_edited_by_name", "last_published_date", "last_published_by_id", "last_published_by_name", 'commit_message']

    def get_agent_template(self, obj: Agent) -> dict:
        return {
            'id': obj.agent_template.id,
            'name': obj.agent_template.name,
            'live_agent_id': obj.agent_template.live_version.id if obj.agent_template.live_version else None
        }

    def get_experiment(self, obj: Agent) -> dict:
        # Get experiment info from context
        experiment_info = self.context.get('experiment_info', {})
        return experiment_info.get(obj.id, {
            'is_in_experiment': False,
            'traffic_percentage': 0.0
        })

    def get_has_policy_changes(self, obj: Agent) -> bool:
        """Get the has_policy_changes value from the agent's policies"""
        if obj.policies:
            return obj.policies.has_policy_changes
        return False

class TestSuiteRunSerializer(serializers.ModelSerializer):
    """Serializer for the TestSuiteRun model, including nested test cases and results."""

    # Nested relations / computed fields
    test_cases = TestCaseSerializer(many=True, read_only=True)
    test_results = serializers.SerializerMethodField()
    total_simulations = serializers.SerializerMethodField()
    pass_rate = serializers.SerializerMethodField()
    created_at = serializers.SerializerMethodField()
    updated_at = serializers.SerializerMethodField()
    # Include the agent version for UI display
    agent_version = serializers.SerializerMethodField()

    class Meta:
        model = TestSuiteRun
        fields = (
            "id",
            "agent",
            "status",
            "initiated_by_id",
            "initiated_by_name",
            "agent_version",
            "test_cases",
            "test_results",
            "total_simulations",
            "pass_rate",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "created_at",
            "updated_at",
            "total_simulations",
            "pass_rate",
        )

    def get_test_results(self, obj):
        results = obj.test_results.all()
        return TestResultSerializer(results, many=True).data

    def get_total_simulations(self, obj):
        return obj.total_simulations

    def get_pass_rate(self, obj):
        return obj.pass_rate

    def get_created_at(self, obj):
        return int(obj.created_at.timestamp() * 1000) if obj.created_at else None

    def get_updated_at(self, obj):
        return int(obj.updated_at.timestamp() * 1000) if obj.updated_at else None

    def get_agent_version(self, obj):
        version = obj.agent.version
        return str(version) if version is not None else None


class TestSuiteRunSummarySerializer(serializers.ModelSerializer):
    """Lightweight serializer – excludes heavy TestResult data."""

    test_cases = serializers.SerializerMethodField()
    total_simulations = serializers.SerializerMethodField()
    pass_rate = serializers.SerializerMethodField()
    created_at = serializers.SerializerMethodField()
    updated_at = serializers.SerializerMethodField()
    # Include the agent version for UI display
    agent_version = serializers.SerializerMethodField()

    class Meta:
        model = TestSuiteRun
        fields = (
            "id",
            "status",
            "initiated_by_id",
            "initiated_by_name",
            "agent_version",
            "test_cases",
            "total_simulations",
            "pass_rate",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "created_at",
            "updated_at",
            "total_simulations",
            "pass_rate",
        )

    def get_test_cases(self, obj):
        return obj.test_cases.count()

    def get_total_simulations(self, obj):
        return obj.total_simulations

    def get_pass_rate(self, obj):
        return obj.pass_rate

    def get_created_at(self, obj):
        return int(obj.created_at.timestamp() * 1000) if obj.created_at else None

    def get_updated_at(self, obj):
        return int(obj.updated_at.timestamp() * 1000) if obj.updated_at else None

    def get_agent_version(self, obj):
        version = obj.agent.version
        return str(version) if version is not None else None


class ChangeLogSerializer(serializers.ModelSerializer):
    """Serializer for AgentTemplateChangeLog entries."""

    created_at = serializers.SerializerMethodField()
    agent_version = serializers.SerializerMethodField()

    class Meta:
        model = AgentTemplateChangeLog
        fields = '__all__'

    def get_created_at(self, obj):
        return int(obj.created_at.timestamp() * 1000) if obj.created_at else None

    def get_agent_version(self, obj):
        if obj.agent_version:   
            return obj.agent_version.version


class SharedCodeTemplateSerializer(serializers.ModelSerializer):
    """Single serializer for SharedCodeTemplate (read + write).

    - Write-only fields: name, kind, description
    - Read-only fields: id, org_id, team_id, is_active, created_at, updated_at
    - Team/org/created_by are injected from context in create()
    """

    team_id = serializers.CharField(source='team.id', read_only=True)

    class Meta:
        model = SharedCodeTemplate
        fields = (
            'id', 'name', 'description',
            'org_id', 'team_id', 'kind', 'is_active',
            'created_at', 'updated_at',
        )
        read_only_fields = (
            'id', 'org_id', 'team_id', 'is_active', 'created_at', 'updated_at',
        )

    def validate_kind(self, value: str) -> str:
        # Normalize and validate against enum
        val = (value or '').strip().lower()
        try:
            _ = SharedCodeKind(val)
        except ValueError:
            valid = [k.value for k in SharedCodeKind]
            raise serializers.ValidationError(f"Invalid kind. Must be one of {valid}")
        return val

    def validate(self, attrs: dict) -> dict:
        """Cross-field validation.

        For executable code block and post-conversation templates, enforce snake_case names
        so they can be used directly as tool/function identifiers.
        """
        name = (attrs.get('name') or '').strip()
        # kind may be normalized by validate_kind, but also handle initial_data fallback
        kind_raw = attrs.get('kind') or (self.initial_data.get('kind') if getattr(self, 'initial_data', None) else None)
        kind_val = (kind_raw or '').strip().lower()
        if kind_val in SharedCodeKind:
            # Must start with a letter (or underscore + letter) to be a valid Python identifier.
            # Cannot start with a digit.
            if not re.match(r"^_?[a-z][a-z0-9]*(?:_[a-z0-9]+)*$", name):
                raise serializers.ValidationError({'name': 'Code block name must be snake_case (e.g., get_user_info)'})
        return attrs

    def create(self, validated_data: dict) -> SharedCodeTemplate:
        request = self.context.get('request')
        user_info = (self.context.get('user_info')
                     or getattr(request, 'user_org_info', None))
        resolved_team = getattr(request, 'resolved_team', None) if request else None

        if not user_info or user_info.get('error'):
            raise serializers.ValidationError('User not found')

        name = (validated_data.get('name') or '').strip()
        if not name or not validated_data.get('kind'):
            raise serializers.ValidationError('name and kind are required')

        return SharedCodeTemplate.objects.create(
            name=name,
            description=validated_data.get('description') or '',
            org_id=user_info['org_id'],
            team=resolved_team,
            kind=validated_data['kind'],
            created_by_id=user_info['user_id'],
            created_by_name=user_info.get('user_name') or '',
        )


class SharedCodeVersionSerializer(serializers.ModelSerializer):
    """Single serializer for SharedCodeVersion (read-only).

    - Uses a single `template_id` field for read via `source='template'`.
    - Ensures version is serialized as a number (float) for FE backward compat.
    - Drafts are created/updated via the view, not the serializer.
    """

    template_id = serializers.PrimaryKeyRelatedField(
        source='template', read_only=True
    )
    # Ensure numeric version in output; integers are valid floats
    version = serializers.FloatField(read_only=True)
    is_draft = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()

    class Meta:
        model = SharedCodeVersion
        fields = (
            'id', 'template_id', 'version', 'status', 'is_draft',
            'code', 'input_schema', 'commit_message',
            'created_at', 'created_by_id', 'created_by_name',
        )
        read_only_fields = (
            'id', 'template_id', 'version', 'is_draft',
            'created_at', 'created_by_id', 'created_by_name',
        )

    def get_is_draft(self, obj) -> bool:
        return obj.version is None

    def get_status(self, obj) -> str:
        return 'draft' if obj.version is None else 'published'
