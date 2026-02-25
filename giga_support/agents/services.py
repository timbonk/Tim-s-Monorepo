import ast
import asyncio
import hashlib
import json
import logging
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from traceback import format_exc
from typing import Any, Dict, List, Optional

import aiohttp
import httpx
import litellm
from actions.models import LLMActionVersion
from actions.utils import test_action_backend
from external.models import EmailRouting
from clients.jobs import jobs_client
from django.db import transaction
from agents.llm.agent_creation.main import get_agent_creation_response
from django.db.models import Count, Prefetch, Q
from logger import Backend
from rest_framework.exceptions import ValidationError
from services.github_service import trigger_git_export_if_enabled
from services.tickets_service import tickets_service
from shared.utils.secrets import redact_secrets_recursive
from shared.utils.threads import run_in_thread_with_error_handling

from agents.constants import EMPTY_CONTRADICTIONS, DefaultVoiceID
from agents.defaults import get_default_session_analysis_config
from agents.exceptions import UnauthorizedException
from agents.models import AgentPolicy, AgentType, AgentSharedPolicyAttachment, AgentSharedCodeAttachment, SystemPromptBuildLog
from agents.types.policy_types import (
    PolicyType,
    NON_POLICY_SYSTEM_PROMPT_CONFIG_FIELDS,
)
from agents.types.base_types import (
    AgentApprovals,
    AgentPolicyType,
    CHAT_CAPABLE_TYPES,
    ChangeLogEventType,
    ExecutableCode,
    ImportItemKind,
    MarkdownImportItem,
    PolicyUpdateRequest,
    RecordingConfig,
    SessionAnalysisConfig,
    SupportedChannel,
    VariableStoreSchema,
    VOICE_CAPABLE_TYPES,
)
from agents.types.policy_types import PolicyContradiction
from agents.types.query_types import AgentFilter, GetAllAgentTemplatesResponse
from shared.utils.git_utils import to_git_name
from agents.utils import update_user_tracking

from .models import (
    Agent,
    AgentAction,
    AgentTemplate,
    AgentTemplateChangeLog,
    AgentTransferableToRelationship,
    ContradictionStatus,
    Experiment,
    ExperimentGroup,
    ExperimentStatus,
    MobileNumbers,
    SystemPromptStatus,
    TestCase,
    TestCaseAssignment,
)
from .prompts.code_security import (
    CODE_SECURITY_RESPONSE_SCHEMA,
    CODE_SECURITY_SYSTEM_PROMPT,
    CODE_SECURITY_USER_PROMPT,
)
from .prompts.code_verification import (
    CODE_VERIFICATION_RESPONSE_SCHEMA,
    CODE_VERIFICATION_SYSTEM_PROMPT,
    build_executable_code_prompt,
    build_general_code_prompt,
)
from .serializers import (
    AgentConfigValidator,
    AgentPolicySerializer,
    AgentPreviewSerializer,
    AgentSerializer,
    AgentVersionListSerializer,
    ChatAgentWithTransferableAgentsSerializer,
)
# MemoryService imported locally to avoid circular import

# Create a global thread pool for reuse
_llm_verification_pool = ThreadPoolExecutor(max_workers=20)

# Cache for validated code blocks with 30-minute TTL
_code_validation_cache = {}
_cache_ttl = timedelta(minutes=30)

def _get_code_hash(
    code: str, 
    code_name: str, 
    validation_type: str,
    is_executable_block: bool = False,
    global_vars_schema: Dict[str, Any] = None,
    code_type: str = 'executable',
    agent_id: str = '',
    input_schema: Dict[str, Any] = None
) -> str:
    """Generate a hash for code validation caching."""
    # Create a string representation of all relevant parameters
    cache_key_parts = [
        code,
        code_name,
        validation_type
    ]
    # Validation_type distinguishes between structure and security validation
    # Add additional parameters for structure validation
    if validation_type == 'structure':
        cache_key_parts.extend([
            str(is_executable_block),
            str(global_vars_schema or {}),
            str(code_type),
            str(agent_id),
            str(input_schema or {})
        ])
    
    # Create hash from all parts
    cache_string = '|'.join(cache_key_parts)
    return hashlib.sha256(cache_string.encode('utf-8')).hexdigest()

def _is_code_block_cached(code_hash: str) -> tuple[bool, str | None]:
    """Check if a code block has been cached. Returns (is_cached, error_message)."""
    if code_hash in _code_validation_cache:
        cache_entry = _code_validation_cache[code_hash]
        if datetime.now() - cache_entry['timestamp'] < _cache_ttl:
            cache_entry['timestamp'] = datetime.now()
            Backend.info(f"Using cached validation for code hash: {code_hash[:8]}...")
            return (True, cache_entry.get('error'))  # (is_cached, error_message)
        else:
            del _code_validation_cache[code_hash]
    return (False, None)  # Not cached

def _cache_code_block(code_hash: str, error_message: str = None):
    """Cache a code block validation result. Stores error message if validation failed."""
    _code_validation_cache[code_hash] = {
        'timestamp': datetime.now(),
        'error': error_message  # None for success, error message for failure
    }
    if error_message:
        Backend.info(f"Cached failed validation for code hash: {code_hash[:8]}...")
    else:
        Backend.info(f"Cached successful validation for code hash: {code_hash[:8]}...")

def _verify_code_structure_with_llm(agent: Agent, code: str, code_name: str, is_executable_block: bool = False, global_vars_schema: dict | None = None, code_type: str = "general", input_schema: dict | None = None) -> str | None:
        """Verify code structure and logic using LLM. Returns error message or None."""
        try:
            # Get actions from agent
            actions = []
            for agent_action in agent.agent_actions.select_related('action__template').all():
                tpl = agent_action.action.template
                actions.append({
                    'name': tpl.name,
                    'description': tpl.description,
                })

            # Construct code with full context for LLM verification
            complete_code = _construct_code_for_llm_verification(
                code=code,
                code_name=code_name,
                code_type=code_type if code_type in ['initialization', 'post_conversation'] else 'executable',
                initialization_schema=agent.initialization_schema if code_type == 'initialization' else None,
                executable_code_blocks=agent.executable_code_blocks if code_type in ['initialization', 'post_conversation'] else None,
                variable_store_schema=agent.variable_store_schema,
                actions=actions,
                input_schema=input_schema
            )

            # Build the appropriate user prompt based on code type
            if is_executable_block:
                user_prompt = build_executable_code_prompt(complete_code, code_name, global_vars_schema, input_schema)
            else:
                user_prompt = build_general_code_prompt(complete_code, code_name, code_type)

            # Make the LLM call directly (we're already in a thread pool)
            response = litellm.completion(
                model="gpt-4.1",
                messages=[
                    {"role": "system", "content": CODE_VERIFICATION_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt}
                ],
                max_tokens=300,
                temperature=0.0,
                top_p=1.0,
                seed=42,
                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": "code_verification_response",
                        "strict": True,
                        "schema": CODE_VERIFICATION_RESPONSE_SCHEMA
                    }
                }
            )
            
            llm_response = response['choices'][0]['message']['content'].strip()
            
            # Parse the JSON response
            try:
                verification_result = json.loads(llm_response)
                
                if verification_result.get('valid', True):
                    return None  # Code is valid
                else:
                    error_message = verification_result.get('error', 'Unknown error')
                    Backend.warning(
                        f"LLM validation failed for {code_name}: {verification_result}",
                        response={
                            "code_name": code_name,
                            "validation_type": "structure",
                            "code": code,
                            "error": error_message
                        }
                    )
                    return f"{code_name}: {error_message}"
                    
            except json.JSONDecodeError:
                # If JSON parsing fails, log but don't block deployment
                Backend.error(f"Failed to parse LLM JSON response for {code_name}: {llm_response}")
                return None
            
        except Exception as e:
            # If LLM verification fails, log but don't block deployment
            Backend.error(f"LLM verification failed for {code_name}: {str(e)}")
            return None

def _verify_code_security_with_llm(code: str, code_name: str) -> str | None:
    """Verify code security using LLM. Returns error message or None."""
    try:
        # Build the security user prompt
        user_prompt = CODE_SECURITY_USER_PROMPT.format(code=code)

        # Make the LLM call directly (we're already in a thread pool)
        response = litellm.completion(
            model="gpt-4.1",
            messages=[
                {"role": "system", "content": CODE_SECURITY_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt}
            ],
            max_tokens=1500,
            temperature=0.0,
            top_p=1.0,
            seed=42,
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "code_security_response",
                    "strict": True,
                    "schema": CODE_SECURITY_RESPONSE_SCHEMA
                }
            }
        )
        
        llm_response = response['choices'][0]['message']['content'].strip()
        
        # Parse the JSON response
        try:
            security_result = json.loads(llm_response)
            
            if security_result.get('is_safe', True):
                return None  # Code is safe
            else:
                # Format security risks into concise error message
                risks = security_result.get('risks', [])
                if risks:
                    # Log once with all risks detected
                    Backend.warning(
                        f"Security risks detected in {code_name}. Full LLM response: {security_result}",
                        response={
                            "code_name": code_name,
                            "validation_type": "security",
                            "code": code,
                            "risks": risks,
                            "llm_response": security_result
                        }
                    )
                    
                    # Only show HIGH severity risks for blocking deployment
                    high_risks = [r for r in risks if r.get('severity') == 'HIGH']
                    if high_risks:
                        error_message = f"{code_name}: Security validation failed - high risk detected"
                        return error_message
                    else:
                        # For MEDIUM and LOW risks, log but don't block deployment
                        Backend.warning(
                            f"Non-blocking security risks detected in {code_name}: {risks}",
                            response={
                                "code_name": code_name,
                                "validation_type": "security",
                                "code": code,
                                "risks": risks
                            }
                        )
                        return None
                else:
                    # Log once when no specific risks are identified
                    Backend.warning(
                        f"Security validation failed for {code_name} - no specific risks identified. Full LLM response: {security_result}",
                        response={
                            "code_name": code_name,
                            "validation_type": "security",
                            "code": code,
                            "llm_response": security_result
                        }
                    )
                    error_message = f"{code_name}: Security validation failed"
                    return error_message
                    
        except json.JSONDecodeError:
            # If JSON parsing fails, log but don't block execution
            Backend.error(f"Failed to parse security LLM JSON response for {code_name}: {llm_response}")
            return None
            
    except Exception as e:
        # If security verification fails, log but don't block execution
        Backend.error(f"Security verification failed for {code_name}: {str(e)}")
        return None

class AgentService:
    @staticmethod
    def _merge_shared_scenarios(agent: Agent, payload: dict, runtime_merge: bool = False) -> dict:
        """Augment payload with shared policy context.

        - runtime_merge=True: merge computed ScenarioSections into SPC for runtime
        - runtime_merge=False: include UI-only helpers (attachments + SPC preview) without mutating policies/SPC
        """
        try:
            shared_scenarios_spc: list[dict] = []
            attachments_payload: list[dict] = []

            for att in AgentSharedPolicyAttachment.objects.filter(
                agent=agent, org_id=agent.agent_template.org_id
            ).select_related('template', 'pinned_version'):
                if getattr(att.template, 'policy_type', None) != PolicyType.SCENARIO:
                    continue
                ver = att.pinned_version if att.pinned_version_id else att.template.versions.committed().order_by('-version').first()
                if not ver:
                    Backend.error(f"No version found for shared policy attachment: {att.id}")
                    continue
                # Build attachment payload for client-side merge (no computed)
                try:
                    snapshot = ver.blocks_snapshot or {}
                    attachments_payload.append({
                        'template_id': str(att.template.id),
                        'template_name': att.template.name,
                        'pinned_version_id': str(att.pinned_version.id) if att.pinned_version_id else None,
                        'resolved_version': {
                            'id': str(ver.id),
                            'version': ver.version,
                            'name': snapshot.get('name'),
                            'blocks': snapshot.get('blocks', []),
                        },
                    })
                except Exception:
                    pass
                # Add ScenarioSection to SPC for runtime
                computed = ver.computed or {}
                scenario_section = computed.get('scenario_section')
                if scenario_section:
                    scenario_section = {**scenario_section, 'name': att.template.name}
                    shared_scenarios_spc.append(scenario_section)

            if runtime_merge:
                # Merge for runtime only (e.g., no-auth endpoints): SPC scenarios only
                spc = payload.get('system_prompt_config') or {}
                if spc.get('enabled'):
                    local_spc_scenarios = list(spc.get('scenarios') or [])
                    spc['scenarios'] = [*local_spc_scenarios, *shared_scenarios_spc]
                    payload['system_prompt_config'] = spc
            else:
                # UI-only helpers: only include on non-runtime responses
                payload['shared_policy_attachments'] = attachments_payload
                payload['shared_spc_scenarios_preview'] = shared_scenarios_spc
        except Exception as e:
            Backend.error(f"Failed to augment with shared scenarios: {e}")
        return payload
        
    @staticmethod
    def get_all_templates(org_id: str, filter_params: Optional[AgentFilter] = None) -> GetAllAgentTemplatesResponse:
        """
        Retrieve all agent templates for a given organization with pagination, search, and sorting.
        
        Args:
            org_id: Organization ID
            filter_params: Filter parameters including pagination, search, and sorting
                If None, returns all templates without pagination
            
        Returns:
            Dictionary containing templates and pagination information
        """
        
        # Start with the base query (exclude internal templates from general listings)
        templates_query = AgentTemplate.objects.filter(org_id=org_id, is_internal=False)
        
        # If no filter params, return all templates without pagination
        if filter_params is None:
            templates = list(templates_query.order_by('-updated_at'))
            template_serializer = AgentPreviewSerializer(templates, many=True)
            
            return {
                "agent_templates": template_serializer.data,
                "pagination": {
                    "total": len(templates),
                    "page": 1,
                    "items_per_page": len(templates),
                    "total_pages": 1,
                    "has_next": False,
                    "has_previous": False
                }
            }
        # Apply team filter if provided
        if getattr(filter_params, 'team_id', None):
            templates_query = templates_query.filter(team_id=filter_params.team_id)
        
        # Apply search filter if provided
        if filter_params.keywords:
            query = Q()
            for keyword in filter_params.keywords:
                query |= Q(name__icontains=keyword)
            templates_query = templates_query.filter(query)
        
        # Apply sorting if provided
        sort_field = filter_params.sort_by  # Field to sort by (e.g., 'updated_at')
        sort_order = filter_params.sort_order  # Direction ('asc' or 'desc')

        # Apply sort order
        if sort_order == 'desc':
            sort_field = f'-{sort_field}'

        try:
            templates_query = templates_query.order_by(sort_field)
        except Exception as e:
            # Fallback to default sorting if there's an error
            Backend.error(f"Error applying sort: {str(e)}, traceback: {traceback.format_exc()}")
            templates_query = templates_query.order_by('-updated_at')
        
        # Get total count for pagination AFTER filtering
        total = templates_query.count()
        
        # Calculate pagination values
        total_pages = -(-total // filter_params.items_per_page)  # Ceiling division
        start = (filter_params.page - 1) * filter_params.items_per_page
        end = start + filter_params.items_per_page
                
        templates = list(templates_query[start:end])
        
        # Serialize the templates
        template_serializer = AgentPreviewSerializer(templates, many=True)
        
        # Create pagination info
        pagination = {
            "total": total,
            "page": filter_params.page,
            "items_per_page": filter_params.items_per_page,
            "total_pages": total_pages,
            "has_next": filter_params.page < total_pages,
            "has_previous": filter_params.page > 1
        }
                
        return {
            "agent_templates": template_serializer.data,
            "pagination": pagination
        }

    @staticmethod
    def get_all_agents_for_template(org_id: str, agent_template_id: str, page: int = 1, items_per_page: int = 10, include_document_counts: bool = False, ticket_medium: str = None) -> dict:
        """
        Retrieve all agents for a given agent template and org_id with pagination.
        
        Args:
            org_id: Organization ID
            agent_template_id: Agent template ID
            page: Page number (1-indexed)
            items_per_page: Number of items per page
            include_document_counts: If True, fetch document counts from Elasticsearch for each agent
            ticket_medium: Optional - chat or voice for index (agent_template_id doesn't work since it can return multi-modal)
        
        Returns:
            Dict with 'agents' (list) and 'pagination' (dict)
        """
        # Get total count for pagination
        total_count = Agent.objects.filter(
            agent_template__org_id=org_id,
            agent_template_id=agent_template_id,
        ).count()
        
        # Calculate total pages
        total_pages = -(-total_count // items_per_page)  # Ceiling division
        
        # Get paginated agents
        # Custom ordering: First return draft (version=NULL), then other versions in descending order
        draft_agent = Agent.objects.filter(
            agent_template__org_id=org_id,
            agent_template_id=agent_template_id,
            version__isnull=True,
        ).first()
        
        # Get other versions with pagination
        other_agents = Agent.objects.filter(
            agent_template__org_id=org_id,
            agent_template_id=agent_template_id,
            version__isnull=False,
        ).order_by('-version')
        
        # Apply pagination to other agents
        start_idx = (page - 1) * items_per_page
        end_idx = start_idx + items_per_page
        
        # Always include the draft agent
        if page == 1 and draft_agent:
            other_agents = other_agents[start_idx:end_idx-1]
            agents = [draft_agent] + list(other_agents)
        else:
            # Adjust pagination to account for draft agent occupying a slot on page 1
            if draft_agent:
                start_idx = max(0, start_idx - 1)
                end_idx = start_idx + items_per_page
            other_agents = other_agents[start_idx:end_idx]
            agents = list(other_agents)
        
        # Get all running experiments for this template
        running_experiments = Experiment.objects.filter(
            agent_template_id=agent_template_id,
            agent_template__org_id=org_id,
            status=ExperimentStatus.RUNNING
        )
        
        # Create a map of agent IDs to their experiment info
        agent_experiment_map = {}
        
        # If there is a running experiment, get experiment info
        if running_experiments.exists():
            # Get just the first running experiment since we can only have one
            experiment = running_experiments.first()
            experiment_groups = ExperimentGroup.objects.filter(experiment=experiment)
            for group in experiment_groups:
                agent_experiment_map[group.agent.id] = {
                    'is_in_experiment': True,
                    'traffic_percentage': group.traffic_percentage
                }
        else:
            # If no running experiment, check if any agent is live
            agent_template = AgentTemplate.objects.get(id=agent_template_id, org_id=org_id)
            if agent_template.live_version:
                agent_experiment_map[agent_template.live_version.id] = {
                    'is_in_experiment': False,
                    'traffic_percentage': 100.0
                }
        
        serializer = AgentVersionListSerializer(agents, many=True, context={'experiment_info': agent_experiment_map})
        
        # Fetch document counts if requested (efficiently with batch queries)
        document_counts = {}
        if include_document_counts and agents:
            agent_ids = [agent.id for agent in agents]
            document_counts = tickets_service._get_ticket_counts_by_agent(org_id, agent_ids, ticket_medium)
        
        # Add document counts to agent data
        agent_data = serializer.data
        if document_counts:
            for agent in agent_data:
                agent['ticket_count'] = document_counts.get(agent['id'], 0)
        
        # Create pagination info
        pagination = {
            'total': total_count,
            'total_unfiltered': total_count,
            'page': page,
            'items_per_page': items_per_page,
            'total_pages': total_pages,
            'has_next': page < total_pages,
            'has_previous': page > 1
        }
        
        return {
            'agents': agent_data,
            'pagination': pagination
        }
    

    @staticmethod
    def get_agent(org_id: str, agent_id: str = None, mobile_number: str = None, is_dev_mode: bool = False, channel: str | None = None) -> dict:
        """
        Retrieve a specific agent by ID and org_id.
        """

        Backend.info(f"get_agent: Fetching agent {agent_id} for org {org_id}", api="get_agent")

        # Either agent id or mobile number must be provided
        if not agent_id and not mobile_number:
            raise ValueError("Either agent_id or mobile_number must be provided")
        
        # Only one of agent id or mobile number must be provided
        if agent_id and mobile_number:
            raise ValueError("Only one of agent_id or mobile_number must be provided")
        
        agent: Agent | None = None
        fetch_start = time.perf_counter()

        if agent_id:
            agent = Agent.objects.select_related('voice_config').get(id=agent_id, agent_template__org_id=org_id)
        else:
            # Update to use agent ID and template ID if agent ID not provided
            number = MobileNumbers.objects.get(number=mobile_number, active=True)

            # If agent ID exists, get that specific agent version
            if number.agent_id:
                agent = Agent.objects.select_related('voice_config').get(id=number.agent_id, agent_template__org_id=org_id)
                agent_template: AgentTemplate = agent.agent_template

            # Otherwise use the live version of the agent template
            else:
                agent_template: AgentTemplate = AgentTemplate.objects.get(id=number.agent_template_id, org_id=org_id)
                agent: Agent | None = agent_template.live_version

            if not agent:
                raise ValueError("No live agent found for mobile number")

        fetch_duration = round((time.perf_counter() - fetch_start) * 1000, 2)
        
        # Log agent details
        Backend.info(
            f"get_agent: Fetched agent {agent.id} (type: {agent.agent_template.agent_type}, template: {agent.agent_template.name}) in {fetch_duration}ms",
            api="get_agent",
            response={
                "agent_id": str(agent.id),
                "agent_template_id": str(agent.agent_template.id),
                "agent_type": agent.agent_template.agent_type,
                "agent_name": agent.agent_template.name,
                "org_id": org_id,
                "version": agent.version,
                "is_draft": agent.is_draft,
                "fetch_duration_ms": fetch_duration
            }
        )

        # Get the serialized data (pass channel for chat/voice shaping in serializer)
        serialization_start = time.perf_counter()
        
        response_data = AgentService.get_serializer(agent, context={'channel': channel} if channel else None).data

        # Augment policies and SPC with shared attachments
        response_data = AgentService._merge_shared_scenarios(agent, response_data, runtime_merge=False)
        
        serialization_duration = round((time.perf_counter() - serialization_start) * 1000, 2)
        
        Backend.info(
            f"get_agent: Serialized agent {agent.id} in {serialization_duration}ms",
            api="get_agent",
            response={
                "agent_id": str(agent.id),
                "serialization_duration_ms": serialization_duration
            }
        )
        # Serializer handles selecting and shaping system_prompt
        if not is_dev_mode:
            dev_mode_only_flat_fields = ['system_prompt', 'guardrails']
            for field in dev_mode_only_flat_fields:
                response_data.pop(field, None)

            # Handle nested policies.overrides fields
            if 'overrides' in response_data['policies']:
                response_data['policies'].pop('overrides', None)

        # Reset completed status after the user views it
        if agent.policies:
            current_status = agent.policies.system_prompt_status

            # Handle status transitions
            if current_status == SystemPromptStatus.COMPLETED:
                Backend.info('Changing status from COMPLETED to COMPLETED_SEEN')
                policy_serializer = AgentPolicySerializer(
                    agent.policies,
                    data={'system_prompt_status': SystemPromptStatus.COMPLETED_SEEN},
                    partial=True
                )
                if policy_serializer.is_valid():
                    policy_serializer.save()
                    # Update the response data to reflect the new status
                    response_data['policies']['system_prompt_status'] = SystemPromptStatus.COMPLETED_SEEN

            # Don't change COMPLETED_SEEN to NONE on the first view
            # Only change it after the frontend has had time to process it
            elif current_status == SystemPromptStatus.COMPLETED_SEEN:
                # Check if this is the first time we're seeing COMPLETED_SEEN
                # If so, don't change it yet
                # You could implement this with a counter or timestamp
                
                Backend.info('Changing status from COMPLETED_SEEN to NONE')
                policy_serializer = AgentPolicySerializer(
                    agent.policies,
                    data={'system_prompt_status': SystemPromptStatus.NONE},
                    partial=True
                )
                if policy_serializer.is_valid():
                    policy_serializer.save()
                    # Update the response data to reflect the new status
                    response_data['policies']['system_prompt_status'] = SystemPromptStatus.NONE

        # Add experiment information
        experiment_info = {
            'is_in_experiment': False,
            'traffic_percentage': 0.0
        }

        # Check if agent is part of any running experiments
        experiment_groups = ExperimentGroup.objects.filter(
            agent=agent,
            experiment__status=ExperimentStatus.RUNNING
        ).select_related('experiment')

        if experiment_groups.exists():
            experiment_group = experiment_groups.first()
            experiment_info = {
                'is_in_experiment': True,
                'experiment_id': experiment_group.experiment.id,
                'experiment_name': experiment_group.experiment.name,
                'traffic_percentage': experiment_group.traffic_percentage
            }
        else:
            # Check if there are any other agents in this template that are part of running experiments
            other_agents_in_experiments = ExperimentGroup.objects.filter(
                experiment__status=ExperimentStatus.RUNNING,
                experiment__agent_template=agent.agent_template
            ).exclude(agent=agent).exists()

            if not other_agents_in_experiments:
                # If no other agents in experiments, check if this is the live agent
                Backend.info(f"Checking if agent {agent.id} is live: {agent.agent_template.live_version == agent}")
                if agent.agent_template.live_version == agent:
                    experiment_info['traffic_percentage'] = 100.0
                    Backend.info(f"Setting traffic percentage to 100% for agent {agent.id}")

        response_data['experiment'] = experiment_info
        
        return response_data

    @staticmethod
    def get_latest_agent(org_id: str, agent_template_id: str) -> dict:
        """
        Retrieve the latest agent for a given org_id and agent_template_id.
        """
        agent_template: AgentTemplate = AgentTemplate.objects.get(org_id=org_id, id=agent_template_id)
        agent: Optional[Agent] = agent_template.latest_version()
        if not agent:
            raise ValueError(f"No committed version found for agent template {agent_template_id}")

        return AgentSerializer(agent).data

    @staticmethod
    def get_agent_no_auth(
        agent_id: str = None,
        agent_template_id: str = None,
        mobile_number: str = None,
        email_address: str = None,
        experiment_id: str = None,
        org_id: str = None,
        channel: str | None = None,
    ) -> dict:
        """
        Retrieve a specific agent by ID and org_id.
        """
        relevant_experiment_group: ExperimentGroup | None = None
        final_agent: Agent | None = None

        # Count how many identifiers are provided
        provided_count = sum(1 for identifier in [agent_id, mobile_number, email_address, agent_template_id] if identifier)

        if provided_count != 1:
            print(f"Provided values: {agent_id}, {mobile_number}, {email_address}, {agent_template_id}")
            raise ValueError("Exactly one of agent_id, mobile_number, email_address, or agent_template_id must be provided")
        
        # Use of agent_id will be deprecated; If agent id and NO experiment id, just return the agent
        if agent_id and not experiment_id:
            final_agent = Agent.objects.get(id=agent_id)

        if agent_template_id and not experiment_id:
            agent_template = AgentTemplate.objects.get(id=agent_template_id)
            
            # Check for running experiments first
            running_experiments = Experiment.objects.filter(
                agent_template=agent_template,
                status=ExperimentStatus.RUNNING
            )

            if running_experiments.exists():
                experiment = running_experiments.first()
                final_agent = experiment.select_agent()
                relevant_experiment_group = ExperimentGroup.objects.get(experiment=experiment, agent=final_agent)
                Backend.info(f"Selected agent {final_agent.id} from running experiment {experiment.id} for template {agent_template_id}")
            else:
                final_agent = agent_template.live_version
                if not final_agent:
                    Backend.info(f"No live version found for template {agent_template_id}")
                    raise ValueError(f"No agent found for agent template {agent_template_id}")

        # Use of agent_id will be deprecated; If agent id and experiment id, return agent from the experiment
        elif agent_id and experiment_id:
            agent = Agent.objects.get(id=agent_id)
            experiment = agent.agent_template.experiments.filter(id=experiment_id).first()

            if experiment and experiment.status == ExperimentStatus.RUNNING:
                final_agent = experiment.select_agent()
                relevant_experiment_group = ExperimentGroup.objects.get(experiment=experiment, agent=final_agent)

            # Experiment not found. Fail open and return the agent by id
            else:
                final_agent = agent
                Backend.info(f"Experiment not found for agent {agent_id} and experiment {experiment_id}")

        elif agent_template_id and experiment_id:
            agent_template: AgentTemplate = AgentTemplate.objects.get(id=agent_template_id)
            experiment = agent_template.experiments.filter(id=experiment_id).first()

            if experiment and experiment.status == ExperimentStatus.RUNNING:
                final_agent = experiment.select_agent()
                relevant_experiment_group = ExperimentGroup.objects.get(experiment=experiment, agent=final_agent)

            # Experiment not found. Fail open and return the agent by id
            else:
                final_agent = agent_template.live_version
                Backend.info(f"Experiment not found for agent template {agent_template_id} and experiment {experiment_id}")

            if not final_agent:
                raise ValueError(f"No agent found for agent template {agent_template_id}")

        # Handle case where mobile number is provided
        elif mobile_number:
            try:
                # Fetch the mobile number record. Raise error if agent not found
                number = MobileNumbers.objects.select_related('experiment').get(number=mobile_number, active=True)

                if number.agent_id:
                    final_agent: Agent = Agent.objects.get(id=number.agent_id)
                else:
                    agent_template = AgentTemplate.objects.get(id=number.agent_template_id)
                    agent: Agent = agent_template.live_version
                                
                    # Check for running experiments first
                    running_experiments = Experiment.objects.filter(
                        agent_template=agent_template,
                        status=ExperimentStatus.RUNNING
                    )
                    
                    if running_experiments.exists():
                        experiment = running_experiments.first()
                        final_agent = experiment.select_agent()
                        relevant_experiment_group = ExperimentGroup.objects.get(experiment=experiment, agent=final_agent)
                        Backend.info(f"Selected agent {final_agent.id} from running experiment {experiment.id} for number {mobile_number}")
                    else:
                        final_agent = agent
                        if not final_agent:
                            raise ValueError(f"No live version configured for mobile number {mobile_number}")
                        Backend.info(f"No running experiment found for number {mobile_number}. Using agent {final_agent.id}")
                

            except MobileNumbers.DoesNotExist:
                raise ValueError(f"Active mobile number {mobile_number} not found.")
            except Agent.DoesNotExist:
                 # This case might occur if the agent linked to the number was deleted
                 raise ValueError(f"Agent associated with mobile number {mobile_number} not found.")

        # Handle case where email address is provided
        elif email_address:
            try:
                # Parse domain from email for multi-tenant isolation
                normalized_email = email_address.strip().lower()
                if '@' not in normalized_email:
                    raise ValueError(f"Invalid email address format: {email_address}")
                email_domain = normalized_email.split('@')[1]
                
                # Query by domain name + email, filtering to active verified domains only.
                # Only verified domains can receive inbound emails from Resend, and only one
                # org can have a verified domain - this ensures correct multi-tenant isolation.
                route = EmailRouting.objects.select_related('agent_template', 'agent', 'domain').get(
                    domain__name=email_domain,
                    domain__deleted_at__isnull=True,
                    domain__status='verified',
                    email=normalized_email
                )

                if route.agent_id:
                    final_agent = route.agent
                else:
                    agent_template = route.agent_template
                    agent = agent_template.live_version

                    # Check for running experiments first
                    running_experiments = Experiment.objects.filter(
                        agent_template=agent_template,
                        status=ExperimentStatus.RUNNING
                    )

                    if running_experiments.exists():
                        experiment = running_experiments.first()
                        final_agent = experiment.select_agent()
                        relevant_experiment_group = ExperimentGroup.objects.get(experiment=experiment, agent=final_agent)
                        Backend.info(f"Selected agent {final_agent.id} from running experiment {experiment.id} for email {email_address}")
                    else:
                        final_agent = agent
                        if not final_agent:
                            raise ValueError(f"No live version configured for email {email_address}")
                        Backend.info(f"No running experiment found for email {email_address}. Using agent {final_agent.id}")

            except EmailRouting.DoesNotExist:
                raise ValueError(f"Email route for {email_address} not found.")
            except Agent.DoesNotExist:
                raise ValueError(f"Agent associated with email {email_address} not found.")

            # Agent must be a MULTI_MODAL agent for email routing
            if final_agent.agent_template.agent_type != AgentType.MULTI_MODAL:
                raise ValueError("Agent is not a MULTI_MODAL agent")

        #we have the final agent by now
        if org_id and final_agent.agent_template.org_id != org_id:
            Backend.error(f"Invalid agent {final_agent.id} for org {org_id}")
            raise UnauthorizedException("Invalid agent")

        serializer_context = {'experiment_group': relevant_experiment_group, 'channel': channel}
        serializer = AgentService.get_serializer(final_agent, context=serializer_context)

        final_data = serializer.data

        # Augment policies and SPC with shared attachments (same as get_agent)
        final_data = AgentService._merge_shared_scenarios(final_agent, final_data, runtime_merge=True)

        # Shape payload by channel so downstream runtimes get expected types
        try:
            if channel and str(channel).lower() == "chat":
                # Chat consumers shouldn't see voice_config; set agent_type to CHAT
                if 'voice_config' in final_data:
                    final_data.pop('voice_config', None)
                final_data['agent_type'] = 'CHAT'
                # Back-compat: expose client_side_tools for chat runtimes
                try:
                    cst = final_data.get('client_side_tool_calls') or []
                    # Only add if not already present
                    if 'client_side_tools' not in final_data:
                        final_data['client_side_tools'] = cst
                except Exception:
                    pass
            else:
                # Voice (explicit or default) – voice runtime expects agent_type=VOICE
                # Voice consumers shouldn't see chat_config
                if 'chat_config' in final_data:
                    final_data.pop('chat_config', None)
                # Always set to VOICE for non-chat channel to normalize MULTI_MODAL
                final_data['agent_type'] = 'VOICE'
        except Exception as e:
            Backend.error(f"Error shaping agent payload for channel {channel}: {str(e)}")

        #this is needed for voice transfers
        if mobile_number:
            final_data['outbound_trunk_sid'] = number.outbound_trunk_sid
            final_data['inbound_trunk_sid'] = number.inbound_trunk_sid

        # Always include experiment_id if it exists
        if relevant_experiment_group:
            final_data['experiment_id'] = relevant_experiment_group.experiment.id

        # Add team_id at top level for easier access by agents service
        if final_data.get('agent_template', {}).get('team'):
            final_data['team_id'] = final_data['agent_template']['team']

        return final_data


    @staticmethod
    @transaction.atomic
    def create_agent_template(
        name: str,
        org_id: str,
        user_id: str,
        agent_type: str,
        last_edited_by_name: str,
        description: str = "",
        initial_policies: str | None = None,
        team_id: str = None,
        is_internal: bool = False,
    ) -> tuple[dict, dict]: 
        """
        Create a new agent with all its relationships.
        Uses transaction.atomic to ensure data consistency.
        """
        # 1. First check if template already exists
        # - For internal templates: do not block creation based on user-visible names
        # - For non-internal templates (user-created): enforce uniqueness among non-internal templates
        if not is_internal:
            if AgentTemplate.objects.filter(name=name, org_id=org_id, is_internal=False).exists():
                raise ValueError(f"An agent with name '{name}' already exists in this organization")

        git_name = to_git_name(name)
        if not git_name:
            raise ValueError("Agent name must include at least one alphanumeric character")
        if AgentTemplate.objects.filter(org_id=org_id, team_id=team_id, git_name=git_name).exists():
            raise ValueError(f"An agent with git_name '{git_name}' already exists in this team")
        
        # 2. Create the agent template
        agent_template = AgentTemplate.objects.create(
            name=name,
            git_name=git_name,
            org_id=org_id,
            user_id=user_id,
            agent_type=agent_type,
            description=description,
            team_id=team_id,
            is_internal=is_internal,
        )

        # Get the default workspace for the team
        from workspace.models import Workspace
        workspace = Workspace.objects.filter(team_id=team_id, is_default=True).first()
        if not workspace:
            raise ValueError(f"No default workspace found for team {team_id}")

        # 3. Create the initial agent version with required fields
        draft_agent = Agent.objects.create(
            agent_template=agent_template,
            workspace=workspace,
            version=None,  # Create the draft version first
            last_edited_by_id=user_id,
            last_edited_by_name=last_edited_by_name,
            last_edited_date=datetime.now(),
            last_locked_by_id=user_id,
            last_locked_by_name=last_edited_by_name,
            last_locked_date=datetime.now()
        )

        # 4. Save the agent template
        agent_template.save()

        if initial_policies:
            try:
                creation_response = get_agent_creation_response(initial_policies)
                
                # 5. Save the initial policies in one of the scenario documents 
                draft_agent_policies = draft_agent.policies
                draft_agent_policies.new_imports = [
                    MarkdownImportItem(
                        name=policy.name,
                        kind=policy.kind,
                        markdown=policy.markdown
                    ).model_dump(mode="json")
                    for policy in creation_response.policies
                ]
                draft_agent_policies.save()
                
                # 6. Save generated variables to variable_store_schema
                if creation_response.variables:
                    variable_properties = {}
                    for var in creation_response.variables:
                        variable_properties[var.name] = {
                            "type": var.type,
                            "description": var.description
                        }
                    draft_agent.variable_store_schema = {
                        "type": "object",
                        "properties": variable_properties,
                        "required": []  # Variables are optional by default
                    }
                    Backend.info(f"Saved {len(creation_response.variables)} variables to agent")
                
                # 7. Save generated code blocks to executable_code_blocks
                if creation_response.code_blocks:
                    executable_blocks = []
                    for cb in creation_response.code_blocks:
                        # Generate placeholder code template
                        placeholder_code = f'''# {cb.name}
# {cb.description}

# Initialize or process your global variables based on the logic required
store_updates = dict()  # Type: dict (flat, 1-level deep)
assistant_message: str = ""  # Type: str (usually a status or response message)

# Add your custom code here

# Return a dictionary in the following format (required)
return {{
    "store_updates": store_updates,  # Partial or full global variables (flat JSON schema - 1 level deep)
    "assistant_message": assistant_message  # Full API response or custom code response (string)
}}
'''
                        # Build proper JSON schema for input_schema
                        input_schema = {"type": "object", "properties": {}, "required": []}
                        if cb.parameters:
                            # If parameters has "properties", merge with base schema
                            if "properties" in cb.parameters:
                                input_schema["properties"] = cb.parameters.get("properties", {})
                                input_schema["required"] = cb.parameters.get("required", [])
                            else:
                                # Convert flat parameters dict to JSON schema properties
                                input_schema["properties"] = cb.parameters
                        
                        executable_blocks.append({
                            "name": cb.name,
                            "description": cb.description,
                            "code": placeholder_code,
                            "input_schema": input_schema,
                            "is_active": False  # Inactive until user implements
                        })
                    draft_agent.executable_code_blocks = executable_blocks
                    Backend.info(f"Saved {len(creation_response.code_blocks)} code blocks to agent")
                
                draft_agent.save()
                
            except Exception as e:
                Backend.error(f"Failed to process initial policies: {str(e)}")
                # Continue with agent creation even if policy processing fails
        # 6. Serialize the agent template and agent
        return AgentService.get_serializer(draft_agent).data


    @staticmethod
    def validate_agent_for_deployment(agent: Agent, skip_llm_security_checks: bool = False) -> None:
        """Comprehensive validation of agent before deployment.

        Args:
            agent: The agent to validate
            skip_llm_security_checks: If True, skip LLM-based security validation.
                                     Used when sandbox executor is enabled since code
                                     runs in an isolated environment.
        """
        errors = []
        
        # Collect all code blocks to validate
        code_blocks_to_validate = []
        
        if agent.initialization_code:
            code_blocks_to_validate.append({
                'code': agent.initialization_code,
                'name': 'Initialization Code',
                'is_executable_block': False,
                'global_vars_schema': None,
                'code_type': 'initialization'
            })
        
        if agent.post_conversation_code:
            code_blocks_to_validate.append({
                'code': agent.post_conversation_code,
                'name': 'Post Conversation Code',
                'is_executable_block': False,
                'global_vars_schema': None,
                'code_type': 'post_conversation'
            })
        
        if agent.executable_code_blocks:
            for i, code_block in enumerate(agent.executable_code_blocks):
                # Only validate active code blocks
                if not code_block.get('is_active', True):
                    continue
                    
                name = code_block.get('name', f'Code Block #{i+1}')
                code = code_block.get('code', '')
                if code:
                    code_blocks_to_validate.append({
                        'code': code,
                        'name': f"{name} Code",
                        'is_executable_block': True,
                        'global_vars_schema': agent.variable_store_schema,
                        'code_type': 'executable',
                        'input_schema': code_block.get('input_schema', {})
                    })
        
        # Step 1: Validate all AST first (fast, synchronous)
        for code_block in code_blocks_to_validate:
            if not code_block['code'] or not code_block['code'].strip():
                errors.append(f"{code_block['name']}: Code cannot be empty")
                continue
            try:
                ast.parse(code_block['code'], filename=code_block['name'], mode="exec")
            except SyntaxError as e:
                errors.append(f"{code_block['name']}: SyntaxError: {str(e)}")
        # If AST validation failed, don't proceed with LLM validation
        if errors:
            raise ValidationError({
                "message": "Agent validation failed",
                "errors": errors
            })

        # Log if security checks are being skipped
        if skip_llm_security_checks:
            Backend.info(f"Skipping LLM security checks for agent {agent.id} - sandbox executor enabled")

        # Step 2: Submit LLM validation tasks in parallel
        # - Structure validation: always runs
        # - Security validation: skipped when skip_llm_security_checks=True (sandbox enabled)
        all_futures = []

        # Submit validation tasks for each code block
        for code_block in code_blocks_to_validate:
            # Check structure validation cache
            structure_hash = _get_code_hash(
                code_block['code'],
                code_block['name'],
                'structure',
                is_executable_block=code_block['is_executable_block'],
                global_vars_schema=code_block['global_vars_schema'],
                code_type=code_block['code_type'],
                agent_id=agent.id,
                input_schema=code_block.get('input_schema', {})
            )
            
            # Only submit structure validation if not already cached
            is_cached, cached_error = _is_code_block_cached(structure_hash)
            if is_cached:
                # Code is cached - use cached result
                if cached_error:
                    errors.append((cached_error, 'structure'))
                Backend.info(f"Using cached structure validation for {code_block['name']}")
            else:
                # Code is not cached - run LLM validation
                structure_future = _llm_verification_pool.submit(
                    _verify_code_structure_with_llm,
                    agent,
                    code_block['code'],
                    code_block['name'],
                    code_block['is_executable_block'],
                    code_block['global_vars_schema'],
                    code_block['code_type'],
                    code_block.get('input_schema', {})
                )
                all_futures.append((structure_future, code_block['name'], 'structure', structure_hash))

            # Only run security validation if not skipped (sandbox executor disabled)
            if not skip_llm_security_checks:
                # Check security validation cache
                security_hash = _get_code_hash(
                    code_block['code'],
                    code_block['name'],
                    'security',
                    is_executable_block=code_block['is_executable_block'],
                    global_vars_schema=code_block['global_vars_schema'],
                    code_type=code_block['code_type'],
                    agent_id=agent.id
                )

                # Only submit security validation if not already cached
                is_cached, cached_error = _is_code_block_cached(security_hash)
                if is_cached:
                    # Code is cached - use cached result
                    if cached_error:
                        errors.append((cached_error, 'security'))
                    Backend.info(f"Using cached security validation for {code_block['name']}")
                else:
                    # Code is not cached - run LLM validation
                    security_future = _llm_verification_pool.submit(
                        _verify_code_security_with_llm,
                        code_block['code'],
                        code_block['name']
                    )
                    all_futures.append((security_future, code_block['name'], 'security', security_hash))
        
        # Wait for all validation tasks to complete
        for future, name, validation_type, code_hash in all_futures:
            try:
                error_message = future.result(timeout=30)
                if error_message:
                    errors.append((error_message, validation_type))
                    # Cache failed validation
                    _cache_code_block(code_hash, error_message)
                else:
                    # Cache successful validation
                    _cache_code_block(code_hash)
            except Exception as e:
                Backend.error(f"{validation_type.capitalize()} validation failed for {name}: {str(e)}")
        
        # Handle validation results
        if errors:
            # Separate security errors from structure errors using validation type
            security_errors = [error[0] for error in errors if error[1] == 'security']
            structure_errors = [error[0] for error in errors if error[1] == 'structure']

            if structure_errors:
                # Structure errors should be logged but not block deployment
                Backend.warning(f"Agent validation completed with {len(structure_errors)} structure errors (non-blocking): {structure_errors}")
                # Don't raise ValidationError for structure errors - just log them
            
            if security_errors:
                # Security errors should block deployment
                Backend.warning(f"Agent validation failed with {len(security_errors)} security errors: {security_errors}")
                raise ValidationError({
                    "message": "Agent validation failed - security issues detected",
                    "errors": security_errors
                })
            
            
    @staticmethod
    @transaction.atomic
    def create_agent_from_version(
        org_id: str, 
        agent_id: str, 
        last_edited_by_id: str = None, 
        last_edited_by_name: str = None,
    ) -> dict:
        """
        Create a new version of an agent by copying all necessary relationships and data.
        Uses the same template as the base agent but creates a new agent with updated version number.
        
        Args:
            org_id: Organization ID
            agent_id: ID of the agent to create version from
            last_edited_by_id: ID of the user creating the version
            last_edited_by_name: Name of the user creating the version

        Returns:
            Dictionary containing the serialized new agent data
        """
        # Get agent template id from agent id and org id
        agent: Agent = Agent.objects.get(id=agent_id, agent_template__org_id=org_id)
        agent_template: AgentTemplate = agent.agent_template

        # Get base agent if version specified, otherwise use latest
        base_agent = Agent.objects.get(
            id=agent_id,
            agent_template__org_id=org_id
        )

        # Backward compat: if base agent has no workspace, fall back to team default
        workspace = base_agent.workspace
        if not workspace:
            from workspace.models import Workspace
            workspace, _ = Workspace.objects.get_or_create_default(agent_template.team)

        # Get next version number for this workspace
        new_version_number = agent_template.next_available_version(workspace)

        # Create new agent with copied data but new version number
        new_agent = Agent.objects.create(
            agent_template=base_agent.agent_template,
            workspace=workspace,
            version=new_version_number,
            system_prompt=base_agent.system_prompt,
            system_prompt_config=base_agent.system_prompt_config,
            last_prompt_build_log_id=base_agent.last_prompt_build_log_id,
            human_transfer_config=base_agent.human_transfer_config,
            close_ticket_config=base_agent.close_ticket_config,
            output_schema=base_agent.output_schema,
            llm_reasoning_schema=base_agent.llm_reasoning_schema,
            initialization_code=base_agent.initialization_code,
            preprocessing_code=base_agent.preprocessing_code,
            postprocessing_code=base_agent.postprocessing_code,
            post_conversation_code=base_agent.post_conversation_code,
            post_conversation_code_version=base_agent.post_conversation_code_version,
            rag_config=base_agent.rag_config,
            # Ensure MCP configuration is preserved on version clone
            mcp_config=base_agent.mcp_config,
            # Hallucination detection config (shared by voice and chat)
            hallucination_detection_config=base_agent.hallucination_detection_config,
            variable_store_schema=base_agent.variable_store_schema,
            initialization_schema=base_agent.initialization_schema,
            welcome_message_config=base_agent.welcome_message_config,
            guardrails=base_agent.guardrails,
            metadata=base_agent.metadata,
            identity_config=base_agent.identity_config,
            llm_model=base_agent.llm_model,
            min_delay_after_user=base_agent.min_delay_after_user,
            min_delay_after_agent=base_agent.min_delay_after_agent,
            inactivity_config=base_agent.inactivity_config,
            initial_speaker=base_agent.initial_speaker,
            executable_code_blocks=base_agent.executable_code_blocks,
            client_side_tool_calls=base_agent.client_side_tool_calls,
            repeat_session_config=base_agent.repeat_session_config,
            # Version-level configs (moved from AgentTemplate)
            recording_config=base_agent.recording_config,
            session_analysis_config=base_agent.session_analysis_config,
            boosted_words=base_agent.boosted_words,
            is_public=base_agent.is_public,
            computer_use=base_agent.computer_use,
            max_tool_calls=base_agent.max_tool_calls,
            use_sandbox_executor=base_agent.use_sandbox_executor,
            agent_approvals=base_agent.agent_approvals,  # Copy approval votes from base agent
            user_logs={
                'last_locked_by_id': last_edited_by_id,
                'last_locked_by_name': last_edited_by_name,
                'last_locked_date': datetime.now(),
                'last_edited_by_id': last_edited_by_id,
                'last_edited_by_name': last_edited_by_name,
                'last_edited_date': datetime.now()
            }
        )

        # Copy memory config (preserves same agent_template_id for versioning)
        from accounts.services import MemoryService  # local import to avoid circular deps
        MemoryService.duplicate_memory_config(
            org_id=org_id,
            source_agent_id=base_agent.id,
            target_agent_id=new_agent.id,
        )

        # Copy policies
        if base_agent.policies:
            # Update the existing policy instead of creating a new one
            new_agent.policies.system_prompt_status = base_agent.policies.system_prompt_status
            new_agent.policies.scenarios = base_agent.policies.scenarios
            new_agent.policies.supporting_docs = base_agent.policies.supporting_docs
            new_agent.policies.rules = base_agent.policies.rules
            new_agent.policies.brand = base_agent.policies.brand
            new_agent.policies.overrides = base_agent.policies.overrides
            new_agent.policies.contradictions = base_agent.policies.contradictions
            new_agent.policies.has_policy_changes = base_agent.policies.has_policy_changes
            new_agent.policies.save()
            new_agent.save()

        # Copy voice config if exists
        if base_agent.voice_config:
            # Update the existing voice config. Config is created in by AgentManager in models.py for voice agents
            # Note: voice_id and voice_provider are now stored in identity_config, not in voice_config
            new_agent.voice_config.language = base_agent.voice_config.language
            new_agent.voice_config.min_silence_duration = base_agent.voice_config.min_silence_duration
            new_agent.voice_config.min_speech_duration_seconds = base_agent.voice_config.min_speech_duration_seconds
            new_agent.voice_config.sensitivity_threshold = base_agent.voice_config.sensitivity_threshold
            new_agent.voice_config.should_transfer_using_sip_refer = base_agent.voice_config.should_transfer_using_sip_refer
            new_agent.voice_config.allow_keypad_input_tool = base_agent.voice_config.allow_keypad_input_tool
            new_agent.voice_config.allow_send_sms_tool = base_agent.voice_config.allow_send_sms_tool
            
            # Copy warm_transfer_config and dtmf_config
            new_agent.voice_config.warm_transfer_config = base_agent.voice_config.warm_transfer_config
            new_agent.voice_config.dtmf_config = base_agent.voice_config.dtmf_config
            
            new_agent.voice_config.background_sound_config = base_agent.voice_config.background_sound_config
            new_agent.voice_config.transcription_config = base_agent.voice_config.transcription_config

            # Copy voicemail_config
            new_agent.voice_config.voicemail_config = base_agent.voice_config.voicemail_config

            # Copy sms_config
            new_agent.voice_config.sms_config = base_agent.voice_config.sms_config

            # Copy dwr_config
            new_agent.voice_config.dwr_config = base_agent.voice_config.dwr_config
            # Copy call_duration_config (if present on source)
            new_agent.voice_config.call_duration_config = base_agent.voice_config.call_duration_config

            new_agent.voice_config.dynamic_speed = base_agent.voice_config.dynamic_speed
            new_agent.voice_config.dynamic_language = base_agent.voice_config.dynamic_language
            new_agent.voice_config.smart_eou = base_agent.voice_config.smart_eou
            new_agent.voice_config.enable_hedged_llm_requests = base_agent.voice_config.enable_hedged_llm_requests
            new_agent.voice_config.save()

        if (base_agent.agent_template.agent_type in [AgentType.CHAT, AgentType.MULTI_MODAL]) and base_agent.chat_settings:
            new_agent.chat_settings.realtime_variable_sync = bool(base_agent.chat_settings.realtime_variable_sync)
            new_agent.chat_settings.stale_session_timeout_minutes = base_agent.chat_settings.stale_session_timeout_minutes
            new_agent.chat_settings.save()

        # Copy actions with their is_available_to_llm flags
        for agent_action in base_agent.agent_actions.all():
            AgentAction.objects.create(
                agent=new_agent,
                action=agent_action.action,
                is_available_to_llm=agent_action.is_available_to_llm
            )
        
        # Copy transferable to agents
        for transferable_to_agent in base_agent.transferable_to_agents.all():
            AgentTransferableToRelationship.objects.create(
                from_agent=new_agent,
                to_agent=transferable_to_agent.to_agent,
                transfer_instructions=transferable_to_agent.transfer_instructions
            )

        # Copy reasoning actions
        new_agent.reasoning_actions.set(base_agent.reasoning_actions.all())

        # Refresh from db to get all related fields
        new_agent.refresh_from_db()
        
        # Copy shared policy attachments (if any)
        try:
            for att in AgentSharedPolicyAttachment.objects.filter(agent=base_agent, org_id=base_agent.agent_template.org_id):
                AgentSharedPolicyAttachment.objects.get_or_create(
                    agent=new_agent,
                    org_id=new_agent.agent_template.org_id,
                    template=att.template,
                    defaults={
                        'pinned_version': att.pinned_version,
                        'created_by_id': att.created_by_id,
                    },
                )
        except Exception as e:
            Backend.error(f"Failed to copy shared policy attachments: {str(e)}")

        # Copy shared executable code attachments (if any)
        try:
            for att in AgentSharedCodeAttachment.objects.filter(agent=base_agent, org_id=base_agent.agent_template.org_id):
                # Ensure single attachment per template on the new agent
                AgentSharedCodeAttachment.objects.get_or_create(
                    agent=new_agent,
                    org_id=new_agent.agent_template.org_id,
                    template=att.template,
                    defaults={
                        'version': att.version,
                        'created_by_id': att.created_by_id,
                    },
                )
        except Exception as e:
            Backend.error(f"Failed to copy shared executable code attachments: {str(e)}")
        
        return AgentService.get_serializer(new_agent).data

    @staticmethod
    def get_full_policy_content(
        policy: AgentPolicyType
    ) -> str:
        """
        Extracts the full content of all policy sections.
        Returns a string with all policy content formatted as markdown.
        """
        policy_content = ""

        if policy.overrides and policy.overrides.markdown:
            policy_content += f"{policy.overrides.markdown}\n\n"

        # Add scenarios
        for i, scenario in enumerate(policy.scenarios):
            if scenario.markdown:
                policy_content += f"{scenario.markdown}\n\n"

        for i, document in enumerate(policy.supporting_docs):
            if document.markdown:
                policy_content += f"{document.markdown}\n\n"

        # Add rules, and brand sections if they exist
        if policy.rules and policy.rules.markdown:
            policy_content += f"{policy.rules.markdown}\n\n"

        if policy.brand and policy.brand.markdown:
            policy_content += f"{policy.brand.markdown}"

        return policy_content

    @staticmethod
    @transaction.atomic
    def update_agent(
        agent_id: str,
        org_id: str,
        last_edited_by_id: str,
        last_edited_by_name: str,
        data: Dict[str, Any],
        org_name: str,
        channel: str | None = None,
    ) -> dict:
        """
        Update an agent and its relationships.
        Uses transaction.atomic to ensure data consistency when updating an agent and its relationships (reasoning actions, LLM actions, voice config). If any part of the update fails, all changes will be rolled back.
        """

        try:
            is_auto_save = data.pop('is_auto_save', False)

            # Prevent direct updates to the system_prompt from the frontend. The system_prompt
            # should only be modified by the jobs service via `update_policy`.
            data.pop('system_prompt', None)

            agent = Agent.objects.get(
                id=agent_id, 
                agent_template__org_id=org_id
            )

            last_locked_by_id = agent.user_logs.get('last_locked_by_id')
            last_locked_by_name = agent.user_logs.get('last_locked_by_name')
            if agent.agent_template.live_version is not None and agent.is_draft and last_locked_by_id and last_locked_by_id != last_edited_by_id:
                raise ValidationError(
                    detail=f"This draft agent is currently locked and may have been edited by {last_locked_by_name}",
                    code=423  # 423 Locked
                )

            # Allow updates on canonical draft only
            if not agent.is_draft:
                raise ValueError("Only draft agents can be updated")

            # Check if there's a pending policy update
            if agent.policies.system_prompt_status in [SystemPromptStatus.PROCESSING]:
                Backend.warning(f"Cannot update policies for agent {agent_id} as there is a pending policy update with status: {agent.policies.system_prompt_status}")
                raise ValueError("Cannot update policies while a policy update is in progress. Please wait for the current update to complete.")
            
            data['user_logs'] = update_user_tracking(agent.user_logs, last_edited_by_id, last_edited_by_name)
            
            # Handle boosted_words at agent version level
            boosted_words = data.pop('boosted_words', None)
            if boosted_words is not None:
                agent.boosted_words = boosted_words
                agent.save(update_fields=['boosted_words'])

            # Handle recording_config at agent version level
            recording_config = data.pop('recording_config', None)
            if recording_config is not None:
                # Validate recording config using Pydantic model
                try:
                    validated_config = RecordingConfig.model_validate(recording_config)
                    agent.recording_config = validated_config.model_dump()
                    agent.save(update_fields=['recording_config'])
                except Exception as e:
                    raise ValueError(f"Invalid recording config: {str(e)}, traceback: {traceback.format_exc()}")
            
            # Handle session_analysis_config at agent version level
            session_analysis_config = data.pop('session_analysis_config', None)
            if session_analysis_config is not None:
                # Get default config and merge with frontend data (frontend sends partial updates)
                default_config = get_default_session_analysis_config()
                
                # Convert default config to SessionAnalysisConfig object for type safety
                default_session_config = SessionAnalysisConfig(**default_config)
                
                # Merge frontend updates with defaults, replacing empty strings with defaults
                merged_config = {
                    'sentiment_categories': {},
                    'resolution_statuses': {}
                }
                
                # Handle sentiment categories
                for category, default_value in default_session_config.sentiment_categories.items():
                    frontend_value = session_analysis_config.get('sentiment_categories', {}).get(category, default_value)
                    # Use default if frontend sent empty string
                    merged_config['sentiment_categories'][category] = frontend_value if frontend_value else default_value
                
                # Handle resolution statuses  
                for status, default_value in default_session_config.resolution_statuses.items():
                    frontend_value = session_analysis_config.get('resolution_statuses', {}).get(status, default_value)
                    # Use default if frontend sent empty string
                    merged_config['resolution_statuses'][status] = frontend_value if frontend_value else default_value
                
                # Validate the complete merged config
                try:
                    validated_config = SessionAnalysisConfig.model_validate(merged_config)
                    agent.session_analysis_config = validated_config.model_dump()
                    agent.save(update_fields=['session_analysis_config'])
                except Exception as e:
                    raise ValueError(f"Invalid session analysis config: {str(e)}, traceback: {traceback.format_exc()}")
            
            # Handle policies for agent template (which may or may not come from the frontend)
            policies = data.pop('policies', {})
            if policies.get('system_prompt_status') == SystemPromptStatus.PROCESSING:
                Backend.warning(
                    f"Rejected update_agent call for agent {agent_id} - frontend sent stale PROCESSING status. "
                    f"Call was made by {last_edited_by_name} ({last_edited_by_id}) with is_auto_save={is_auto_save}"
                )
                raise ValueError("Cannot update agent with stale processing status. Please wait for the current update to complete.")
            
            if 'overrides' not in policies:
                policies['overrides'] = agent.policies.overrides

            # Put policies back into data
            data['policies'] = policies
            
            # Handle reasoning actions separately - serializer just needs the IDs
            reasoning_actions = data.pop('reasoning_actions', None)
            new_reasoning_actions = []
            if reasoning_actions is not None:
                reasoning_action_ids = [action.get('id') for action in reasoning_actions]
                reasoning_action_objects = Agent.objects.filter(id__in=reasoning_action_ids, agent_template__org_id=org_id)
                new_reasoning_actions = [reasoning_action.id for reasoning_action in reasoning_action_objects]

            data['reasoning_action_ids'] = new_reasoning_actions

            # Validate close ticket configuration
            if 'close_ticket_config' in data:
                AgentConfigValidator.validate_close_ticket_config(data.get('close_ticket_config', {}))

            # Validate human transfer configuration
            if 'human_transfer_config' in data:
                AgentConfigValidator.validate_human_transfer_config(data.get('human_transfer_config', {}))

            # Remove fields that need special handling or shouldn't be updated directly
            # TODO: Move version and workspace fields to non-editable at the DB level once the system stabilizes.
            # Currently stripped at the API layer to avoid scope creep into the shared VersionedEntityMixin.
            attributes_we_should_not_update = [
                'id',
                'agent_template',
                'created_at',
                'updated_at',
                'version',
                'workspace',
            ]
            for attribute in attributes_we_should_not_update:
                data.pop(attribute, None)

            # Process the LLM actions that should be associated with this agent
            # Convert the incoming action data into a list of {action, is_available_to_llm} mappings
            action_mappings: list[dict] = []
            actions: list[dict] = data.pop('actions', [])
            for action in actions:
                #it will throw an error if the action is not found in the org
                llm_action = LLMActionVersion.objects.get(id=action["id"], org_id=org_id)
                if llm_action:
                    action_mappings.append({
                        "action": llm_action,
                        "is_available_to_llm": action.get("is_available_to_llm", True)
                    })

            data['action_mappings'] = action_mappings
            prior_policy_error = agent.policies.system_prompt_status == SystemPromptStatus.ERROR
            if 'policies' in data and (agent.policies.to_pydantic() != AgentPolicyType(**data['policies']) or prior_policy_error):
                data['policies']['has_policy_changes'] = True
                data['policies'].pop('staged_policy', None)

            # if transfer reasons changed - that means policy has changed as well 
            if 'human_transfer_config' in data:
                if data['human_transfer_config'] != agent.human_transfer_config:
                    data['policies']['has_policy_changes'] = True
            
            # Validate agent before policy processing (only for non-auto-save operations)
            # is_auto_save is False when "rebuild" and "go live" buttons are clicked
            if is_auto_save is False:
                # Determine the effective sandbox executor value AFTER this update is applied.
                # This prevents a security bypass where an attacker could submit malicious code
                # along with use_sandbox_executor=False. Without this check, we'd read the OLD
                # True value, skip security checks, then save the agent with sandbox disabled.
                effective_sandbox_enabled = data.get('use_sandbox_executor', agent.use_sandbox_executor)
                AgentService.validate_agent_for_deployment(
                    agent,
                    skip_llm_security_checks=effective_sandbox_enabled
                )
            
            # If policies are updated, we need to generate new policies---------------------------------------------------------
            live_agent = agent.agent_template.live_version
            old_policy = agent.policies.to_pydantic()
            if live_agent:
                old_policy = live_agent.policies.to_pydantic()

            if agent.policies.staged_policy:
                try:
                    old_policy = AgentPolicyType(**agent.policies.staged_policy)
                except Exception:
                    Backend.error(
                        f"Staged policy is invalid. staged_policy={agent.policies.staged_policy!r}"
                    )

            should_queue_policy_update = False
            policy_update_request = None
            if data['policies']['has_policy_changes'] and is_auto_save is False:
                # System prompt will be updated, set has policy changes to False so agent no longer needs to be staged
                data['policies']['has_policy_changes'] = False

                # Set status to PROCESSING in the data
                data['policies']['system_prompt_status'] = SystemPromptStatus.PROCESSING
                data['policies']['contradiction_status'] = ContradictionStatus.PROCESSING

                # Prepare the policy update job, but queue after successful validation/save
                # Always build policy for the template's canonical type. For MULTI_MODAL, use VOICE
                # so voice guidelines are present; we'll strip voice-only parts on chat reads.
                try:
                    if agent.agent_template.agent_type == AgentType.MULTI_MODAL:
                        effective_agent_type = AgentType.VOICE
                    else:
                        effective_agent_type = agent.agent_template.agent_type
                except Exception:
                    effective_agent_type = agent.agent_template.agent_type

                policy_update_request = PolicyUpdateRequest(
                    old_policy=old_policy,
                    new_policy=AgentPolicyType(**data['policies']),
                    current_system_prompt=agent.system_prompt,
                    agent_id=agent_id,
                    org_id=org_id,
                    org_name=org_name,
                    agent_type=effective_agent_type,
                    transfer_reasons=data.get('human_transfer_config', {}).get('transfer_reasons', None),
                    actions=actions,
                    executable_code_blocks=data.get('executable_code_blocks', []),
                    sectional_config_enabled=agent.system_prompt_config.get('enabled', False),
                    variable_store_schema=data.get('variable_store_schema', {})
                )
                should_queue_policy_update = True

            serializer_context = {'channel': channel} if channel else None
            agent_serializer = AgentService.get_serializer(agent, data=data, partial=True, context=serializer_context)

            if not agent_serializer.is_valid():
                # Get all error messages in a readable format
                error_messages = []
                for field, errors in agent_serializer.errors.items():
                    if isinstance(errors, list):
                        error_messages.extend([f"{field}: {error}" for error in errors])
                    else:
                        error_messages.append(f"{field}: {errors}")
                raise ValueError(", ".join(error_messages))

            # Save the agent with all updates
            _ = agent_serializer.save()

            # Only now, after a successful save, queue the policy update job (if needed)
            if should_queue_policy_update and policy_update_request is not None:
                def on_policy_update_error(error, policy_update_request: PolicyUpdateRequest):
                    Backend.error(f"Policy update failed for agent {policy_update_request.agent_id}: {str(error)}")
                    try:
                        AgentService.update_system_prompt_status(
                            agent.id,
                            org_id,
                            SystemPromptStatus.ERROR,
                        )
                    except Exception as e:
                        Backend.error(f"Failed to update status after error: {str(e)}")

                run_in_thread_with_error_handling(
                    target_func=jobs_client.update_policy,
                    callback_on_error=on_policy_update_error,
                    policy_update_request=policy_update_request,
                )
            
            # Return the serialized data (augment via shared helper for UI parity)
            transformed_data = {**agent_serializer.data, "id": str(agent.id)}
            transformed_data = AgentService._merge_shared_scenarios(agent, transformed_data, runtime_merge=False)
            return transformed_data
            
        except ValidationError as e:
            # Pass through ValidationError directly
            raise e
        except ValueError as e:
            # Pass through ValueError directly
            raise e
        except Exception as e:
            Backend.error(f"Error in update_agent: {str(e)}, traceback: {traceback.format_exc()}")
            raise ValueError(str(e))

    @staticmethod
    @transaction.atomic
    def update_policy(
        agent_id: str,
        org_id: str,
        system_prompt: str,
        contradictions: PolicyContradiction = None,
        system_prompt_config: dict | None = None
    ) -> bool:
        """
        Used by Jobs backend to update agent policies.

        To avoid Postgres dead-locks with the `/agents/update` endpoint we must
        acquire row locks in the same order everywhere:

        1. `AgentTemplate` (parent)
        2. `Agent`          (child)

        The `/agents/update` view already follows that order, so here we lock the
        template first before we lock / update the agent row.
        """
        try:
            template = (
                AgentTemplate.objects
                .select_for_update()
                .get(agents__id=agent_id, org_id=org_id)
            )
            agent = (
                Agent.objects
                .select_for_update()
                .get(id=agent_id, agent_template_id=template.id)
            )
            
            Backend.info(f"Updating policy for agent: {agent_id} with system prompt: {system_prompt}")
            print(f"Found Contradictions: {contradictions}")
            
            # First update the system prompt
            update_payload = {
                'system_prompt': system_prompt,
            }
            if system_prompt_config is not None:
                # Merge new sectional config from jobs with existing config on the agent
                existing_cfg = agent.system_prompt_config or {}
                new_cfg = system_prompt_config or {}
                merged_cfg: dict = {}

                if isinstance(new_cfg, dict):
                    merged_cfg.update(new_cfg)
                # Overlay agent-owned fields from existing config.
                if isinstance(existing_cfg, dict):
                    for k in NON_POLICY_SYSTEM_PROMPT_CONFIG_FIELDS:
                        if k in existing_cfg:
                            merged_cfg[k] = existing_cfg[k]

                update_payload['system_prompt_config'] = merged_cfg
            agent_serializer = AgentService.get_serializer(agent, data=update_payload, partial=True)

            final_contradictions = contradictions if contradictions is not None else EMPTY_CONTRADICTIONS
            
            system_prompt_changed = agent.system_prompt != system_prompt
            if agent_serializer.is_valid():
                # Save the agent with updated system prompt
                agent_serializer.save()
                
                # Then update the policy status using the policy serializer
                agent.refresh_from_db()
                
                # Log the current status before updating
                Backend.info(f"Current policy status before update: {agent.policies.system_prompt_status}")
                
                policy_serializer = AgentPolicySerializer(
                    agent.policies,
                    data={
                        'system_prompt_status': SystemPromptStatus.COMPLETED,
                        'contradictions': final_contradictions.model_dump(mode="json"),
                        'staged_policy': agent.policies.to_pydantic().model_dump(mode="json")
                    },
                    partial=True
                )
                
                if policy_serializer.is_valid():
                    policy_serializer.save()
                    
                    # Verify the status was updated correctly
                    agent.refresh_from_db()
                    Backend.info(f"Status after update: {agent.policies.system_prompt_status}")
                    
                    # Create build log if the system prompt changed
                    if system_prompt_changed:
                        last_prompt_build_log = SystemPromptBuildLog.objects.create(
                            agent=agent,
                            system_prompt=system_prompt,
                            system_prompt_config=agent.system_prompt_config,
                            policies_snapshot=AgentService.get_full_policy_content(agent.policies.to_pydantic())
                        )
                        agent.last_prompt_build_log_id = last_prompt_build_log.id
                        agent.save(update_fields=['last_prompt_build_log_id'])
                    return True
                else:
                    Backend.error(f"Failed to update policy status: {policy_serializer.errors}")
                    raise ValueError(f"Failed to update policy status: {policy_serializer.errors}")
            else:
                Backend.error(f"Failed to update system prompt: {agent_serializer.errors} \n {format_exc()}")
                
                # Set status to ERROR on validation failure
                policy_serializer = AgentPolicySerializer(
                    agent.policies,
                    data={
                        'system_prompt_status': SystemPromptStatus.ERROR,
                        'contradictions': final_contradictions.model_dump(mode="json")
                    },
                    partial=True
                )
                if policy_serializer.is_valid():
                    policy_serializer.save()
                
                raise ValueError(f"Failed to update system prompt: {agent_serializer.errors}")
                
        except Agent.DoesNotExist:
            error_msg = f"Agent with id {agent_id} not found in organization {org_id}"
            Backend.error(error_msg)
            raise ValueError(error_msg)
        except Exception as e:
            Backend.error(f"Error updating policy for agent {agent_id}: {str(e)}, traceback: {traceback.format_exc()}")
            
            # Try to set status to ERROR on any exception
            try:
                agent = Agent.objects.get(id=agent_id, agent_template__org_id=org_id)
                policy_serializer = AgentPolicySerializer(
                    agent.policies,
                    data={'system_prompt_status': SystemPromptStatus.ERROR},
                    partial=True
                )
                if policy_serializer.is_valid():
                    policy_serializer.save()
            except Exception as inner_e:
                Backend.error(f"Failed to update system_prompt_status to ERROR: {str(inner_e)} \n {format_exc()}")
                
            raise ValueError(f"Error updating policy: {str(e)}")
        
    @staticmethod
    def update_system_prompt_status(agent_id: str, org_id: str, status: SystemPromptStatus) -> bool:
        """
        Endpoint for jobs service to update the policy status after processing
        """
        try:
            agent = Agent.objects.get(id=agent_id, agent_template__org_id=org_id)
            policies: AgentPolicy = agent.policies
            
            # Log the current status
            current_status = policies.system_prompt_status
            Backend.info(f"Current status before update: {current_status}")
            
            agent_policies_serializer = AgentPolicySerializer(
                policies,
                data={'system_prompt_status': status},
                partial=True
            )

            if not agent_policies_serializer.is_valid():
                raise ValueError(agent_policies_serializer.errors)

            agent_policies_serializer.save()
            return True
            
        except Agent.DoesNotExist:
            Backend.error(f"Agent {agent_id} not found in org {org_id}")
            raise ValueError(f"Agent {agent_id} not found in org {org_id}")

    @staticmethod
    def update_contradiction_status(
        agent_id: str, 
        org_id: str, 
        status: ContradictionStatus,
        contradictions=None
    ) -> bool:
        """
        Endpoint for jobs service to update the contradiction status and contradictions after processing
        """
        try:
            agent = Agent.objects.get(id=agent_id, agent_template__org_id=org_id)
            policies: AgentPolicy = agent.policies
            
            # Log the current status
            current_status = policies.contradiction_status
            Backend.info(f"Current contradiction status before update: {current_status}")
            
            # Prepare update data
            update_data = {'contradiction_status': status}
            if contradictions is not None:
                update_data['contradictions'] = contradictions

            agent_policies_serializer = AgentPolicySerializer(
                policies,
                data=update_data,
                partial=True
            )

            if not agent_policies_serializer.is_valid():
                raise ValueError(agent_policies_serializer.errors)

            agent_policies_serializer.save()
            Backend.info(f"Contradiction status updated to: {status}")
            return True
            
        except Agent.DoesNotExist:
            Backend.error(f"Agent with id {agent_id} not found")
            raise ValueError(f"Agent {agent_id} not found in org {org_id}")

    @staticmethod
    @transaction.atomic
    def delete_agent(org_id: str, agent_id: Optional[str] = None, agent_template_id: Optional[str] = None, team_id: Optional[str] = None) -> None:
        """
        Delete an agent and clean up related resources.
        Uses transaction.atomic to ensure data consistency.
        """
        # Either agent id or agent template id must be provided
        if not agent_id and not agent_template_id:
            raise ValueError("Either agent_id or agent_template_id must be provided")
        
        # Only one of agent id or agent template id must be provided
        if agent_id and agent_template_id:
            raise ValueError("Only one of agent_id or agent_template_id must be provided")
        
        if agent_id:
            # get agent template id from agent id and org id
            agent_template: AgentTemplate = Agent.objects.get(id=agent_id, org_id=org_id).agent_template
            if team_id and str(agent_template.team_id) != str(team_id):
                raise ValueError("Agent template does not belong to the specified team")
        else:
            # get agent template id from agent template id and org id
            filters = { 'id': agent_template_id, 'org_id': org_id }
            if team_id:
                filters['team_id'] = team_id
            agent_template: AgentTemplate = AgentTemplate.objects.get(**filters)

        # Block deletion of internal templates via standard UI
        if getattr(agent_template, "is_internal", False):
            raise ValueError("Internal templates cannot be deleted via standard UI")

        # Delete the agent template and all cascading objects
        agent_template.delete()

    @staticmethod
    def get_latest_version(preview_id: str, org_id: str) -> dict:
        """
        Retrieve the latest version of an agent preview.
        """
        latest = Agent.objects.filter(
            agent_template_id=preview_id,
            agent_template__org_id=org_id
        ).order_by('-version').first()
        
        if not latest:
            raise Agent.DoesNotExist("No versions found for this agent preview")
            
        return AgentSerializer(latest).data

    @staticmethod
    def get_serializer(agent: Agent, data=None, partial=True, context=None):
        """
        Returns the appropriate serializer instance based on the agent type.
        
        Args:
            agent: The agent instance to be serialized
            data: Optional data to be used for deserialization (default: None)
            partial: Whether to allow partial updates (default: True)
            context: Additional context for the serializer (default: None)
        Returns:
            An instance of the appropriate serializer class
        """
        if agent.agent_template.agent_type == AgentType.REASONING:
            # Reasoning agents use the base serializer as they cannot have other reasoning agents as actions
            return AgentSerializer(agent, data=data, partial=partial, context=context) if data is not None else AgentSerializer(agent, context=context)
        else:
            # Chat and Voice agents use the ChatAgentSerializer as they can have reasoning agents as actions
            return ChatAgentWithTransferableAgentsSerializer(agent, data=data, partial=partial, context=context) if data is not None else ChatAgentWithTransferableAgentsSerializer(agent, context=context)

    @staticmethod
    def get_agent_config_for_test(
        agent_id: str,
        test_case_ids: list[str],
        test_suite_run_id: str,
        override_llm_model: str | dict | None = None,
        channel: str | None = None,
    ) -> dict:
        """
        Generate the litmus test request configuration for an agent with the specified test cases.
        
        Args:
            agent_id: ID of the agent to test
            test_case_ids: List of test case IDs to run
            override_llm_model: Optional override for the LLM model
        
        Returns:
            A properly formatted RunTestsRequest dict for the litmus test runner
        """
        try:
            # Get the agent
            agent = Agent.objects.get(id=agent_id)

            def _coerce_variable_store_in_messages(messages: list[dict]) -> list[dict]:
                """Coerce legacy message variable_store JSON strings to dicts.

                Only operate on dict messages and only parse when variable_store is a string.
                Returns list[dict] to match downstream expectations.
                """
                out: list[dict] = []
                for msg in messages or []:
                    if not isinstance(msg, dict):
                        continue
                    m = msg.copy()
                    vs = m.get("variable_store")
                    if isinstance(vs, str):
                        try:
                            parsed = json.loads(vs)
                            m["variable_store"] = parsed if isinstance(parsed, dict) else {}
                        except json.JSONDecodeError:
                            m["variable_store"] = {}
                    out.append(m)
                return out

            # Fetch all test cases with their assignments in a single query to avoid N+1
            test_case_objs = TestCase.objects.filter(id__in=test_case_ids).select_related(
                'test_case_template'
            ).prefetch_related(
                Prefetch(
                    'test_case_template__assignments',
                    queryset=TestCaseAssignment.objects.filter(agent_template=agent.agent_template)
                )
            )

            # Preserve caller-provided order by creating a lookup dict
            test_case_dict = {str(tc.id): tc for tc in test_case_objs}

            test_cases = []
            for test_id in test_case_ids:
                test_case = test_case_dict.get(str(test_id))
                if not test_case:
                    # This indicates a validation bug or race condition - should never happen
                    error_msg = f"Test case {test_id} not found after validation - data integrity issue"
                    Backend.error(error_msg)
                    raise ValueError(error_msg)

                # Get override fields from the assignment for this agent's template.
                # The Prefetch above filters assignments to only those matching agent.agent_template,
                # so we expect exactly one result (enforced by unique_together constraint).
                assignments = test_case.test_case_template.assignments.all()
                if not assignments:
                    error_msg = f"Test case {test_id} has no assignment for agent template {agent.agent_template_id}"
                    Backend.error(error_msg)
                    raise ValueError(error_msg)
                assignment = assignments[0]

                test_cases.append({
                    "id": str(test_case.id),
                    "description": test_case.description,
                    "sample_conversation": _coerce_variable_store_in_messages(test_case.sample_conversation),
                    "when_to_fail": test_case.when_to_fail,
                    "max_steps": test_case.max_steps,
                    "simulations_per_run": test_case.simulations_per_run,
                    "user_scenario_guide": test_case.user_scenario_guide,
                    "metadata": test_case.metadata,
                    "assignment": {
                        "variable_store_overrides": assignment.variable_store_overrides,
                        "initialization_values": assignment.initialization_values,
                        "real_tool_allow_list": assignment.real_tool_allow_list,
                        "run_initialization_code": assignment.run_initialization_code,
                    },
                })
            
            # Serialize the agent using the appropriate serializer (pass channel for chat/voice shaping)
            serializer_context = {'channel': channel} if channel else None
            agent_config = AgentService.get_serializer(agent, context=serializer_context).data
            agent_config = AgentService._merge_shared_scenarios(agent, agent_config, runtime_merge=True)

            # If the caller supplied a model override, apply it
            # Convert string to ModelConfig format if needed
            if override_llm_model is not None:
                if isinstance(override_llm_model, str):
                    # Legacy string format - convert to ModelConfig
                    agent_config["llm_model"] = {
                        "model": override_llm_model,
                        "reasoning_effort": None,
                        "verbosity": None
                    }
                elif isinstance(override_llm_model, dict):
                    # Already in ModelConfig format
                    agent_config["llm_model"] = override_llm_model
            
            # Shape payload by channel to ensure Litmus runs with correct toolset
            # Apply channel override only for MULTI_MODAL; preserve type for CHAT/VOICE templates.
            tpl_type = agent.agent_template.agent_type
            if tpl_type == AgentType.MULTI_MODAL and channel is not None:
                agent_config['agent_type'] = (
                    AgentType.CHAT.value if channel == SupportedChannel.CHAT.value else AgentType.VOICE.value
                )

            # Build the full request - contains extra data but we can ignore it in the litmus test runner
            request = {
                "agent_config": agent_config,
                "test_cases": test_cases,
                "agent_template_id": agent.agent_template.id,
                "agent_id": agent.id,
                "test_suite_run_id": test_suite_run_id
            }
            
            return request
            
        except Agent.DoesNotExist:
            raise ValueError(f"Agent with id {agent_id} not found")
        except TestCase.DoesNotExist:
            raise ValueError("Test case not found")
        except Exception as e:
            error_msg = f"Error preparing test configuration: {str(e)}"
            Backend.error(f"{error_msg}\n{format_exc()}")
            raise ValueError(error_msg)

    @staticmethod
    def request_approval(org_id: str, agent_id: str, last_published_by_id: str = None, last_published_by_name: str = None) -> dict:
        """
        Request approval for an agent to go live.
        Sets the approval status to pending and returns the agent.
        """
        agent = Agent.objects.get(id=agent_id, agent_template__org_id=org_id)
        agent_template: AgentTemplate = agent.agent_template
        
        # Check if agent is already live
        if agent_template.live_version and agent_template.live_version.id == agent.id:
            raise ValueError("Agent is already live")
        
        # Check if agent is part of an active experiment
        active_experiments = Experiment.objects.filter(
            agent_template=agent.agent_template,
            status=ExperimentStatus.RUNNING
        )
        if active_experiments.exists():
            raise ValueError("Cannot approve an agent is there is an active experiment")

        # Get the approval info for this agent
        approval_info = agent.approval_info
        
        # Check if any department requires approval (threshold > 0)
        requires_approval = False
        for dept_approval in approval_info.departments:
            if dept_approval.approval_threshold_count > 0:
                requires_approval = True
                break
        
        if requires_approval:
            # Set approval request fields directly on the agent
            agent.approval_requested_by_id = last_published_by_id
            agent.approval_requested_by_name = last_published_by_name
            agent.approval_requested_date = datetime.now()
            agent.save()
            
            Backend.info(f"Approval requested for agent {agent_id} by {last_published_by_name}")

        return AgentService.get_serializer(agent).data

    @staticmethod
    def make_agent_live(
        org_id: str,
        agent_id: str,
        last_published_by_id: str = None,
        last_published_by_name: str = None,
        original_approval_info: AgentApprovals = None,
        commit_message: str | None = None,
    ) -> dict:
        """
        Make an agent live. If approval is required, the agent must already be approved.
        """
        agent = Agent.objects.get(id=agent_id, agent_template__org_id=org_id)
        agent_template: AgentTemplate = agent.agent_template

        # Only agents in the default (production) workspace can be made live
        if not agent.workspace or not agent.workspace.is_default:
            raise ValueError("Only agents in the default workspace can be made live")

        # Check if agent is already live
        if agent_template.live_version and agent_template.live_version.id == agent.id:
            raise ValueError("Agent is already live")

        # Use original approval info if provided (for new versions), otherwise use agent's own approval info
        approval_info = original_approval_info if original_approval_info is not None else agent.approval_info
        
        # Check if any department requires approval (threshold > 0)
        requires_approval = False
        for dept_approval in approval_info.departments:
            if dept_approval.approval_threshold_count > 0:
                requires_approval = True
                break
        
        if requires_approval:
            # Check if the agent is already approved
            if not approval_info.is_approved():
                # Build a detailed error message showing approval status for each department
                approval_status = []
                for dept_approval in approval_info.departments:
                    if dept_approval.approval_threshold_count > 0:
                        status = f"{dept_approval.department}: {dept_approval.current_approval_count}/{dept_approval.approval_threshold_count}"
                        approval_status.append(status)
                
                if approval_status:
                    raise ValueError(f"Agent requires approval from all departments before it can go live. Current status: {', '.join(approval_status)}")
                else:
                    raise ValueError("Agent requires approval before it can go live.")

        # Reset system_prompt_status to NONE when making an agent live
        if agent.policies:
            policy_serializer = AgentPolicySerializer(
                agent.policies,
                data={'system_prompt_status': SystemPromptStatus.NONE},
                partial=True
            )
            if policy_serializer.is_valid():
                policy_serializer.save()
            else:
                raise ValueError(f"Failed to update policy status: {policy_serializer.errors}")

        # Set the agent as the live version
        agent_template.live_version = agent
        agent_template.save()

        # Reset the draft agent's approval info to match the template (clear all votes)
        draft_agent = agent_template.draft_version(workspace=agent.workspace)
        if draft_agent and draft_agent.id != agent.id:
            draft_agent.agent_approvals = []  # Clear all approval votes
            draft_agent.approval_requested_by_id = None  # Clear approval request tracking
            draft_agent.approval_requested_by_name = None
            draft_agent.approval_requested_date = None
            draft_agent.save()

        # Update updated_at on agent
        agent.updated_at = datetime.now()
        agent.user_logs = update_user_tracking(agent.user_logs, last_published_by_id, last_published_by_name, True)
        agent.save()

        # Log changelog entry
        try:
            template = agent_template

            changelog_body = "New version published"
            if commit_message and commit_message.strip():
                changelog_body = f"Changes in the new version: {commit_message.strip()}"

            AgentService._log_change(
                template=template,
                user_id=last_published_by_id or "system",
                user_name=last_published_by_name or "System update",
                event_type=ChangeLogEventType.VERSION_PUBLISHED,
                title=f"Version {agent.version} published",
                body=changelog_body,
                agent=agent,
            )
        except Exception:
            pass

        # Auto-push to git if enabled for this team
        if agent_template.team:
            trigger_git_export_if_enabled(
                team=agent_template.team,
                commit_message=commit_message or f"Publish agent {agent_template.name} v{agent.version}",
            )

        return AgentService.get_serializer(agent).data

    @staticmethod
    def create_new_version(
        org_id: str,
        agent_id: str,
        is_make_live: bool,
        last_edited_by_id: str = None,
        last_edited_by_name: str = None,
        commit_message: str | None = None,
    ) -> dict:
        """
        Create an agent from a version and make it live.
        """
        original_agent = Agent.objects.get(id=agent_id, agent_template__org_id=org_id)
        agent_template = original_agent.agent_template

        if not original_agent.is_draft:
            raise ValueError("Only the draft agent can be used to create a new version")

        draft_approval_info = original_agent.approval_info

        # Create a new agent from the version
        new_agent_data: dict = AgentService.create_agent_from_version(
            org_id=org_id,
            agent_id=agent_id,
            last_edited_by_id=last_edited_by_id,
            last_edited_by_name=last_edited_by_name
        )
        new_agent_id: str = new_agent_data['id']

        # Store commit message if provided
        if commit_message and commit_message.strip():
            new_agent_obj = Agent.objects.get(id=new_agent_id, agent_template__org_id=org_id)
            new_agent_obj.commit_message = commit_message.strip()
            new_agent_obj.save(update_fields=["commit_message"])
            new_agent_data['commit_message'] = commit_message.strip()

        if is_make_live is False:
            return new_agent_data

        # Make the new agent live, but use the draft agent's approval info
        live_agent_data: dict = AgentService.make_agent_live(
            org_id,
            new_agent_id,
            last_published_by_id=last_edited_by_id,
            last_published_by_name=last_edited_by_name,
            commit_message=commit_message,
            original_approval_info=draft_approval_info
        )

        return live_agent_data


    @staticmethod
    @transaction.atomic
    def copy_agent_to_draft(org_id: str, agent_id: str, last_edited_by_id: str = None, last_edited_by_name: str = None) -> dict:
        """
        Replace the current draft version with the current agent version.
        """
        agent: Agent = Agent.objects.get(id=agent_id, agent_template__org_id=org_id)
        agent_template: AgentTemplate = agent.agent_template

        # Check if agent is already a canonical draft (exclude sandboxes)
        if agent.is_draft:
            raise ValueError("Agent is already the canonical draft")

        # Delete the current draft version
        draft = agent_template.draft_version(workspace=agent.workspace)
        if draft:
            draft.delete()

        # Copy the agent from it's ID
        agent_copy_data: dict = AgentService.create_agent_from_version(
            org_id=org_id, 
            agent_id=agent_id,
            last_edited_by_id=last_edited_by_id,
            last_edited_by_name=last_edited_by_name
        )
        agent_copy: Agent = Agent.objects.get(id=agent_copy_data['id'])

        # Update the new agent's version to None (draft)
        agent_copy.version = None
        
        # Update user tracking fields
        agent_copy.user_logs = update_user_tracking(
            agent_copy.user_logs,
            last_edited_by_id,
            last_edited_by_name,
            is_publish=False
        )

        # Save the new agent
        agent_copy.save()

        # Refresh agent_template from database to get updated state
        agent_template.refresh_from_db()

        # Sanity check. Ensure there is only one canonical draft version per workspace
        if agent_template.agents.filter(version__isnull=True, workspace=agent.workspace).count() != 1:
            raise ValueError("There should be exactly one draft version per workspace!")

        return AgentService.get_serializer(agent_copy).data

    @staticmethod
    def run_executable_code_block(
        initialization_schema: dict,
        initialization_code: str,
        post_conversation_code: str,
        executable_code_blocks: List[ExecutableCode],
        variable_store_schema: VariableStoreSchema,
        actions: List[Dict],
        code_block_name: str,
        test_input: dict,
        team_id: str = None,
    ) -> dict:
        """
        Runs an executable code block from the agent.

        Args:
            initialization_schema
            initialization_code
            post_conversation_code
            executable_code_blocks: List of executable code blocks
            variable_store_schema: Schema for the variable store
            actions: List of available actions that can be called
            code_block_name: Name of the code block to run
            test_input: Dictionary of test input values
            team_id: Optional team ID for secret resolution

        Returns:
            Dictionary containing execution results, logs, and any errors
            Status codes in the response:
            - "success": Code executed successfully
            - "error": Code execution failed (semantic error, syntax error, etc.)
        """
        # Find the matching executable code block
        matching_block = None
        for block in executable_code_blocks:
            if block.get('name') == code_block_name:
                matching_block = block
                break
                
        if not matching_block:
            if code_block_name == 'initialization_code':
                matching_block = {
                    'code': initialization_code,
                    'input_schema': initialization_schema
                }
            elif code_block_name == 'post_conversation_code':
                matching_block = {
                    'code': post_conversation_code,
                    'input_schema': variable_store_schema
                }
            else:
                return {
                    "status": "error",
                    "error": f"No matching code block found for name: {code_block_name}",
                    "logs": [],
                    "result": None
                }

        # === SECURITY VALIDATION ONLY ===
        # For test execution, we only need to check for security risks
        # Syntax and logic errors will be caught during execution anyway
        code_to_test = matching_block.get('code', '')
        if code_to_test and code_to_test.strip():
            # Check security validation cache
            security_hash = _get_code_hash(
                code_to_test,
                f"{code_block_name} Code",
                'security',
                is_executable_block=True,
                global_vars_schema=variable_store_schema,
                code_type='executable',
                agent_id='test_execution',  # Use a special ID for test execution
                input_schema=matching_block.get('input_schema', {})
            )
            
            is_cached, cached_error = _is_code_block_cached(security_hash)
            if is_cached:
                # Use cached result
                if cached_error:
                    return {
                        "status": "error",
                        "error": f"Security validation failed: {cached_error}",
                        "logs": [],
                        "result": None
                    }
                Backend.info(f"Using cached security validation for {code_block_name}")
            else:
                # Run LLM validation and cache result
                security_error = _verify_code_security_with_llm(code_to_test, f"{code_block_name} Code")
                if security_error:
                    # Cache failed validation
                    _cache_code_block(security_hash, security_error)
                    return {
                        "status": "error",
                        "error": f"Security validation failed: {security_error}",
                        "logs": [],
                        "result": None
                    }
                else:
                    # Cache successful validation
                    _cache_code_block(security_hash)

        # Create a custom print function to capture logs
        logs = []
        def custom_print(*args, **kwargs):
            logs.append(" ".join(str(arg) for arg in args))

        # Create action functions from the actions list
        # Each action becomes an async function that makes HTTP requests
        action_functions = {}
        for action in actions:
            action_name = action['name']
            
            def create_action_function(action_data):
                async def action_function(**kwargs):
                    input_values = {
                        **kwargs,
                    }
                    # Run the synchronous function in a separate thread to avoid blocking the event loop
                    response_data, _ = await asyncio.to_thread(test_action_backend, action_data, input_values)
                    return response_data
                return action_function
            
            # Pass action_name as function_name to fix closure issue
            action_functions[action_name] = create_action_function(action)
            
        # Resolve team secrets if team_id is provided
        secrets = {}
        if team_id:
            try:
                from credentials.resolver import SecretResolver
                secrets = SecretResolver.resolve_all_secrets(team_id)
                Backend.info(f"Resolved {len(secrets)} secrets for test execution")
            except Exception as e:
                Backend.error(f"Failed to resolve secrets for test execution: {e}")
                # Continue without secrets - don't fail the test

        # Create the namespace for execution
        # This includes all functions and variables that will be available in the code block
        namespace = {
            'print': custom_print,
            "json": json,
            'test_input': test_input,
            'variable_store_schema': variable_store_schema or {},
            'asyncio': asyncio,
            'aiohttp': aiohttp,
            'httpx': httpx,
            'logger': logging.getLogger('code_execution'),  # Add logger for code blocks
            'secrets': secrets,  # Team secrets dictionary
        }
        
        # Add action functions to namespace for all code types except post_conversation
        if code_block_name != 'post_conversation_code':
            namespace.update(action_functions)

        try:
            # Get the code block and indent it
            code = matching_block.get('code', '')
            indented_code = '\n'.join('    ' + line for line in code.split('\n'))
            
            # Create function parameters from test_input
            params = ', '.join(f"{k}={repr(v)}" for k, v in test_input.items())
            
            # Wrap the code block in an async function with test_input as parameters to test the code in an isolated environment
            wrapped_code = f"""
async def execute_code_block({params}):
{indented_code}

result = asyncio.run(execute_code_block(**test_input))
"""
            # For initialization code, we need to pass test_input as initialization_values
            if code_block_name == 'initialization_code':
                # Add all other executable code blocks as functions
                other_code_blocks = ""
                code_block_names = []
                
                for block in executable_code_blocks:
                    block_name = block.get('name')
                    # Only include active code blocks
                    if block_name and block_name != 'initialization_code' and block_name != 'post_conversation_code' and block.get('code') and block.get('is_active', True):
                        block_code = block.get('code', '')
                        block_indented_code = '\n'.join('    ' + line for line in block_code.split('\n'))
                        code_block_names.append(block_name)
                        
                        # Extract the parameters from the code block's input schema
                        input_schema = block.get('input_schema', {})
                        schema_properties = input_schema.get('properties', {})
                        param_list = list(schema_properties.keys())
                        
                        # Add parameter extraction with safe defaults
                        param_extraction = "\n".join(f"    {param} = kwargs.get('{param}')" for param in param_list)
                        
                        # Modify the code block to use explicit parameters
                        other_code_blocks += f"""
async def {block_name}(*args, **kwargs):
    # Extract parameters from kwargs
{param_extraction}
{block_indented_code}
"""
                
                # Create code to make all block functions available in global namespace
                make_functions_available = ""
                if code_block_names:
                    make_functions_available = "\n    # Make all code blocks available in global scope\n"
                    for name in code_block_names:
                        make_functions_available += f"    globals()['{name}'] = {name}\n"
                
                # Set the wrapped code for initialization_code
                wrapped_code = f"""
{other_code_blocks}

async def execute_code_block(initialization_values): 
{make_functions_available}
{indented_code}

result = asyncio.run(execute_code_block(initialization_values=test_input))
"""
            elif code_block_name == 'post_conversation_code':
                # Post conversation code does NOT have access to other code blocks
                wrapped_code = f"""
async def execute_code_block(store_updates): 
{indented_code}

result = asyncio.run(execute_code_block(store_updates=test_input))
"""
                
            print(f"Running wrapped code: {wrapped_code}")
            # Execute the wrapped code
            exec(wrapped_code, namespace)
            
            # Get the result from the namespace
            result = namespace.get('result')

            # Redact secrets from response
            redacted_result = redact_secrets_recursive(result, secrets)
            redacted_logs = redact_secrets_recursive(logs, secrets)

            return {
                "status": "success",
                "result": redacted_result,
                "logs": redacted_logs,
                "error": None
            }

        except Exception as e:
            # Print the full traceback locally for debugging
            traceback.print_exc()
            
            # Get the error message
            error_msg = str(e)
            # Redact secrets before logging to prevent secret leakage
            redacted_log_error = redact_secrets_recursive(error_msg, secrets)
            redacted_log_traceback = redact_secrets_recursive(traceback.format_exc(), secrets)
            Backend.error(f"Error running code block: {redacted_log_error}, traceback: {redacted_log_traceback}")
            
            # For NameError, SyntaxError, etc., show just the error and line number
            if isinstance(e, (NameError, SyntaxError, TypeError, ValueError)):
                # Get the line number from the traceback
                tb = traceback.format_exc()
                for line in tb.split('\n'):
                    # When using exec(), Python creates a temporary file named '<string>' to store the code
                    # The line will contain both '<string>' and 'in execute_code_block' because:
                    # 1. '<string>' indicates it's from our exec() call
                    # 2. 'in execute_code_block' confirms it's from our wrapped function
                    # This combination ensures we only get line numbers from our code, not from imported modules
                    if '<string>' in line and 'in execute_code_block' in line and 'line' in line:
                        try:
                            # Extract the line number from the traceback
                            # Format is typically: "  File "<string>", line X, in execute_code_block"
                            line_num = int(line.split('line')[1].split(',')[0].strip())
                            # Subtract 2 from the line number because our wrapper adds 2 lines:
                            # 1. The async function definition
                            # 2. The asyncio.run() call
                            adjusted_line = line_num - 2
                            error_msg = f"{error_msg} (line {adjusted_line})"
                        except (ValueError, IndexError):
                            # If we can't parse the line number, just use the error message
                            pass
                        break
            
            # Redact secrets from error response
            redacted_error = redact_secrets_recursive(error_msg, secrets)
            redacted_logs = redact_secrets_recursive(logs, secrets)

            return {
                "status": "error",
                "error": redacted_error,
                "logs": redacted_logs,
                "result": None
            }

    @staticmethod
    def handle_policy_file_upload(
        org_id: str,
        agent_id: str,
        files: List[Any],
        name: str,
        kind: ImportItemKind
    ) -> bool:
        """
        Handle policy file uploads. If a markdown file (.md, .markdown) is uploaded (first file checked),
        its content is returned as a string. Otherwise, or if no files are uploaded or an error occurs,
        the content from a default markdown policy file is returned.
        
        Args:
            org_id: Organization ID
            agent_id: ID of the agent to upload policy to
            files: List of uploaded files
            scenario_name: Name of the scenario
            
        Returns:
            Whether the file was uploaded successfully
        """

        try:
            markdown_content = None
            
            # Try to get content from the first uploaded file if it's markdown
            if files and len(files) > 0:
                first_file = files[0]
                try:
                    file_name = getattr(first_file, 'name', '')
                    if file_name and file_name.lower().endswith(('.md', '.markdown')):
                        if hasattr(first_file, 'read'):
                            if hasattr(first_file, 'seek'):
                                first_file.seek(0)
                            file_content = first_file.read()
                            if isinstance(file_content, bytes):
                                markdown_content = file_content.decode('utf-8')
                            else:
                                markdown_content = file_content
                except Exception as e:
                    Backend.error(f"Error reading markdown file: {str(e)}, traceback: {traceback.format_exc()}")
            
            # If no valid markdown content from uploaded file, use default policy
            if markdown_content is None:
                return False

            # add it to new imports 
            draft_agent: Agent = Agent.objects.get(id=agent_id, agent_template__org_id=org_id)

            # Ensure it is a draft version (version is None)
            if draft_agent.version is not None:
                raise ValueError("Only draft agents can accept policy uploads")

            current_new_imports = draft_agent.policies.new_imports
            current_new_imports.append({
                "name": name,
                "markdown": markdown_content,
                "kind": kind
            })
            draft_agent.policies.new_imports = current_new_imports
            draft_agent.policies.save(update_fields=['new_imports'])

            print(f"New imports: {draft_agent.policies.new_imports}")

            return True

        except Exception as e:
            Backend.error(f"Error handling policy file upload: {str(e)}, traceback: {traceback.format_exc()}")
            return False

    @staticmethod
    @transaction.atomic
    def duplicate_agent(
        org_id: str,
        user_id: str,
        agent_id: str,
        agent_type: str,
        name: str,
        last_edited_by_name: str
    ) -> dict:
        """
        Duplicate an agent by creating a new agent template with the same configuration but different name and agent type.
        
        Args:
            org_id: Organization ID
            user_id: User ID
            agent_id: ID of the agent to duplicate
            agent_type: New agent type (can be different from original)
            name: New name for the duplicated agent
            
        Returns:
            Dictionary containing the serialized new agent data
        """

        # First check if template already exists with the new name
        if AgentTemplate.objects.filter(name=name, org_id=org_id, is_internal=False).exists():
            raise ValueError(f"An agent with name '{name}' already exists in this organization")

        # Get the source agent
        source_agent = Agent.objects.get(id=agent_id, agent_template__org_id=org_id)

        git_name = to_git_name(name)
        if not git_name:
            raise ValueError("Agent name must include at least one alphanumeric character")
        if AgentTemplate.objects.filter(org_id=org_id, team_id=source_agent.agent_template.team_id, git_name=git_name).exists():
            raise ValueError(f"An agent with git_name '{git_name}' already exists in this team")
        
        # Create the new agent template
        # Note: boosted_words, recording_config, and session_analysis_config are now stored at
        # the agent version level and will be copied automatically with other agent fields
        new_agent_template = AgentTemplate.objects.create(
            name=name,
            git_name=git_name,
            org_id=org_id,
            user_id=user_id,
            agent_type=agent_type,
            description=source_agent.agent_template.description,
            team_id=source_agent.agent_template.team_id
        )

        # Get all fields from the source agent that we want to copy
        # Exclude fields that should not be copied or need special handling
        exclude_fields = {
            'id',  # New ID will be generated
            'agent_template',  # New template reference
            'created_at',  # New timestamp
            'updated_at',  # New timestamp
            'version',  # Always None for new draft
            'content_hash',  # Will be recomputed
            'published_at',  # New draft hasn't been published
            'workspace',  # Will be set explicitly
            'policies',  # Handled separately
            'voice_config',  # Handled separately
            'agent_actions',  # Handled separately
            'transferable_to_agents',  # Handled separately
            'reasoning_actions',  # Handled separately
            'user_logs',  # Initialize new user logs
        }

        # Create a dict of all fields to copy
        agent_data = {
            field.name: getattr(source_agent, field.name)
            for field in Agent._meta.fields
            if field.name not in exclude_fields
        }

        # Backward compat: if source agent has no workspace, fall back to team default
        workspace = source_agent.workspace
        if not workspace:
            from workspace.models import Workspace
            workspace, _ = Workspace.objects.get_or_create_default(new_agent_template.team)

        # Create the new agent with the copied data
        new_agent = Agent.objects.create(
            agent_template=new_agent_template,
            version=None,  # Create as draft version
            workspace=workspace,
            user_logs={
                'last_locked_by_id': user_id,
                'last_locked_by_name': last_edited_by_name,
                'last_locked_date': datetime.now(),
                'last_edited_by_id': user_id,
                'last_edited_by_name': last_edited_by_name,
                'last_edited_date': datetime.now()
            },
            **agent_data
        )

        # Copy memory config (uses new template ID for duplication)
        from accounts.services import MemoryService  # local import to avoid circular deps
        MemoryService.duplicate_memory_config(
            org_id=org_id,
            source_agent_id=source_agent.id,
            target_agent_id=new_agent.id,
            target_agent_template_id=new_agent_template.id,
        )

        # Copy policies
        if source_agent.policies:
            # Update the existing policy instead of creating a new one
            new_agent.policies.system_prompt_status = source_agent.policies.system_prompt_status
            new_agent.policies.scenarios = source_agent.policies.scenarios
            new_agent.policies.supporting_docs = source_agent.policies.supporting_docs
            new_agent.policies.rules = source_agent.policies.rules
            new_agent.policies.brand = source_agent.policies.brand
            new_agent.policies.overrides = source_agent.policies.overrides
            new_agent.policies.contradictions = source_agent.policies.contradictions
            new_agent.policies.has_policy_changes = source_agent.policies.has_policy_changes
            new_agent.policies.save()
            new_agent.save()

        # Copy voice config if source and target are both voice-capable types
        if source_agent.agent_template.agent_type in VOICE_CAPABLE_TYPES and agent_type in VOICE_CAPABLE_TYPES:
            if source_agent.voice_config:
                # Update the existing voice config instead of creating a new one
                new_agent.voice_config.language = source_agent.voice_config.language
                new_agent.voice_config.min_silence_duration = source_agent.voice_config.min_silence_duration
                new_agent.voice_config.min_speech_duration_seconds = source_agent.voice_config.min_speech_duration_seconds
                new_agent.voice_config.sensitivity_threshold = source_agent.voice_config.sensitivity_threshold
                new_agent.voice_config.should_transfer_using_sip_refer = source_agent.voice_config.should_transfer_using_sip_refer
                new_agent.voice_config.allow_keypad_input_tool = source_agent.voice_config.allow_keypad_input_tool
                new_agent.voice_config.allow_send_sms_tool = source_agent.voice_config.allow_send_sms_tool
                new_agent.voice_config.warm_transfer_config = source_agent.voice_config.warm_transfer_config
                new_agent.voice_config.dtmf_config = source_agent.voice_config.dtmf_config
                new_agent.voice_config.background_sound_config = source_agent.voice_config.background_sound_config
                new_agent.voice_config.transcription_config = source_agent.voice_config.transcription_config
                new_agent.voice_config.smart_eou = source_agent.voice_config.smart_eou
                new_agent.voice_config.voicemail_config = source_agent.voice_config.voicemail_config
                new_agent.voice_config.sms_config = source_agent.voice_config.sms_config
                new_agent.voice_config.dwr_config = source_agent.voice_config.dwr_config
                new_agent.voice_config.call_duration_config = source_agent.voice_config.call_duration_config
                new_agent.voice_config.dynamic_speed = source_agent.voice_config.dynamic_speed
                new_agent.voice_config.dynamic_language = source_agent.voice_config.dynamic_language
                new_agent.voice_config.enable_hedged_llm_requests = source_agent.voice_config.enable_hedged_llm_requests
                new_agent.voice_config.save()
        # If converting from chat to a voice-capable type, ensure proper voice identity structure
        elif source_agent.agent_template.agent_type == AgentType.CHAT and agent_type in VOICE_CAPABLE_TYPES:
            # Start with a proper voice identity config so serializer enrichment works
            try:
                from agents.defaults import get_default_identity_config
                voice_identity = get_default_identity_config(agent_type)
            except Exception:
                # Fallback: minimal structure with one identity and voice_settings
                voice_identity = {
                    "strategy": "RANDOM",
                    "identities": [
                        {
                            "agent_name": "Marissa",
                            "voice_settings": {
                                "voice_id": DefaultVoiceID.MARISSA,
                                "voice_provider": "ELEVENLABS",
                                "voice_speed": 0.8,
                            },
                        }
                    ],
                    "probabilities": {0: 1.0},
                }

            # Also keep a top-level voice_id for compatibility with existing clients/tests
            voice_identity["voice_id"] = DefaultVoiceID.MARISSA

            new_agent.identity_config = voice_identity
            new_agent.save(update_fields=["identity_config"])

        # Copy chat config if both source and new agent are chat-capable types
        if source_agent.agent_template.agent_type in CHAT_CAPABLE_TYPES and agent_type in CHAT_CAPABLE_TYPES:
            source_chat_cfg = getattr(source_agent, 'chat_settings', None)
            new_chat_cfg = getattr(new_agent, 'chat_settings', None)
            if source_chat_cfg and new_chat_cfg:
                new_chat_cfg.realtime_variable_sync = bool(source_chat_cfg.realtime_variable_sync)
                new_chat_cfg.stale_session_timeout_minutes = source_chat_cfg.stale_session_timeout_minutes
                new_chat_cfg.save(update_fields=["realtime_variable_sync", "stale_session_timeout_minutes"])

        # Copy actions with their is_available_to_llm flags
        for agent_action in source_agent.agent_actions.all():
            AgentAction.objects.create(
                agent=new_agent,
                action=agent_action.action,
                is_available_to_llm=agent_action.is_available_to_llm
            )
        
        # Copy transferable to agents
        for transferable_to_agent in source_agent.transferable_to_agents.all():
            AgentTransferableToRelationship.objects.create(
                from_agent=new_agent,
                to_agent=transferable_to_agent.to_agent,
                transfer_instructions=transferable_to_agent.transfer_instructions
            )

        # Copy reasoning actions
        new_agent.reasoning_actions.set(source_agent.reasoning_actions.all())

        # Refresh from db to get all related fields
        new_agent.refresh_from_db()
        
        # Copy shared policy attachments (if any)
        try:
            for att in AgentSharedPolicyAttachment.objects.filter(agent=source_agent, org_id=source_agent.agent_template.org_id):
                AgentSharedPolicyAttachment.objects.get_or_create(
                    agent=new_agent,
                    org_id=new_agent.agent_template.org_id,
                    template=att.template,
                    defaults={
                        'pinned_version': att.pinned_version,
                        'created_by_id': att.created_by_id,
                    },
                )
        except Exception as e:
            Backend.error(f"Failed to copy shared policy attachments on duplicate: {str(e)}")

        # Copy shared executable code attachments (if any) on duplicate
        try:
            for att in AgentSharedCodeAttachment.objects.filter(agent=source_agent, org_id=source_agent.agent_template.org_id):
                AgentSharedCodeAttachment.objects.get_or_create(
                    agent=new_agent,
                    org_id=new_agent.agent_template.org_id,
                    template=att.template,
                    defaults={
                        'version': att.version,
                        'created_by_id': att.created_by_id,
                    },
                )
        except Exception as e:
            Backend.error(f"Failed to copy shared executable code attachments on duplicate: {str(e)}")

        return AgentService.get_serializer(new_agent).data

    @staticmethod
    @transaction.atomic
    def unlock_agent(org_id: str, agent_id: str, last_locked_by_id: str, last_locked_by_name: str) -> dict:
        """
        Update only the locking information for an agent.
        
        Args:
            org_id: Organization ID
            agent_id: ID of the agent to update
            last_locked_by_id: ID of the user locking the agent
            last_locked_by_name: Name of the user locking the agent
            
        Returns:
            Dictionary with success status
        """
        try:
            agent = Agent.objects.get(id=agent_id, agent_template__org_id=org_id)
            
            # Update the user logs with new locking information
            agent.user_logs = {
                **agent.user_logs,
                'last_locked_by_id': last_locked_by_id,
                'last_locked_by_name': last_locked_by_name,
                'last_locked_date': datetime.now()
            }
            
            agent.save()
            
            return {'success': True}
            
        except Agent.DoesNotExist:
            raise ValueError(f"Agent with id {agent_id} not found in organization {org_id}")
        except Exception as e:
            Backend.error(f"Error updating agent lock info: {str(e)}, traceback: {traceback.format_exc()}")
            raise ValueError(str(e))

    @staticmethod
    def add_approval(org_id: str, agent_id: str, user_id: str, user_name: str, department: str = "operations") -> dict:
        """
        Add an approval for an agent from a user for a specific department.
        """
        agent = Agent.objects.get(id=agent_id, agent_template__org_id=org_id)

        # Check if agent is already live
        if agent.agent_template.live_version and agent.agent_template.live_version.id == agent.id:
            raise ValueError("Cannot approve an agent that is already live")

        # Check if agent is part of an active experiment
        active_experiments = Experiment.objects.filter(
            agent_template=agent.agent_template,
            status=ExperimentStatus.RUNNING
        )
        if active_experiments.exists():
            raise ValueError("Cannot approve an agent is there is an active experiment")

        # Check if user already approved this department
        existing_approval = next(
            (vote for vote in agent.agent_approvals 
             if vote.get('user_id') == user_id and vote.get('department') == department),
            None
        )
        if existing_approval:
            raise ValueError("User has already approved this agent for this department")

        # Add the approval vote
        new_approval = {
            'user_id': user_id,
            'user_name': user_name,
            'department': department,
            'date': datetime.now().isoformat()
        }
        
        agent.agent_approvals.append(new_approval)
        agent.save()

        Backend.info(f"Approval added for agent {agent_id} by {user_name} for department {department}")

        return AgentService.get_serializer(agent).data

    @staticmethod
    def remove_approval(org_id: str, agent_id: str, user_id: str, department: str = "operations") -> dict:
        """
        Remove an approval for an agent from a user for a specific department.
        """
        agent = Agent.objects.get(id=agent_id, agent_template__org_id=org_id)

        # Check if agent is already live
        if agent.agent_template.live_version and agent.agent_template.live_version.id == agent.id:
            raise ValueError("Cannot remove approval from an agent that is already live")

        # Check if agent is part of an active experiment
        active_experiments = Experiment.objects.filter(
            agent_template=agent.agent_template,
            status=ExperimentStatus.RUNNING
        )
        if active_experiments.exists():
            raise ValueError("Cannot approve an agent is there is an active experiment")

        # Find and remove the approval vote
        approval_to_remove = None
        for i, vote in enumerate(agent.agent_approvals):
            if vote.get('user_id') == user_id and vote.get('department') == department:
                approval_to_remove = agent.agent_approvals.pop(i)
                break
        
        if not approval_to_remove:
            raise ValueError("User has not approved this agent for this department")

        agent.save()

        Backend.info(f"Approval removed for agent {agent_id} by user {user_id} for department {department}")

        return AgentService.get_serializer(agent).data

    @staticmethod
    def reset_approvals(org_id: str, agent_id: str) -> dict:
        """
        Reset the agent's approval info to match the agent template's default.
        This clears all approvals and resets to the template's approval configuration.
        """
        agent = Agent.objects.get(id=agent_id, agent_template__org_id=org_id)

        # Check if agent is already live
        if agent.agent_template.live_version and agent.agent_template.live_version.id == agent.id:
            raise ValueError("Cannot reset approvals for an agent that is already live")

        # Check if agent is part of an active experiment
        active_experiments = Experiment.objects.filter(
            agent_template=agent.agent_template,
            status=ExperimentStatus.RUNNING
        )
        if active_experiments.exists():
            raise ValueError("Cannot approve an agent is there is an active experiment")

        # Clear all approval votes (simple list)
        agent.agent_approvals = []
        # Clear approval request tracking
        agent.approval_requested_by_id = None
        agent.approval_requested_by_name = None
        agent.approval_requested_date = None
        agent.save()

        Backend.info(f"Approvals reset for agent {agent_id} to template defaults")

        return AgentService.get_serializer(agent).data

    @staticmethod
    def _log_change(
        template: AgentTemplate,
        user_id: str,
        user_name: str,
        event_type: ChangeLogEventType,
        title: str,
        body: str | None = None,
        agent: Agent | None = None,
        metadata: dict | None = None,
    ) -> None:
        """Create a changelog entry. Swallows exceptions so it never blocks the main action."""
        try:
            AgentTemplateChangeLog.objects.create(
                agent_template=template,
                agent_version=agent,
                event_type=event_type,
                title=title,
                body=body or "",
                metadata=metadata or {},
                created_by_id=user_id,
                created_by_name=user_name,
            )
        except Exception as exc:
            Backend.warning(f"Failed to write changelog entry: {exc}")

def _construct_code_for_llm_verification(
    code: str,
    code_name: str,
    code_type: str,
    initialization_schema: dict = None,
    executable_code_blocks: List[ExecutableCode] = None,
    variable_store_schema: VariableStoreSchema = None,
    actions: List[Dict] = None,
    input_schema: dict = None
) -> str:
    """
    Construct code with full context specifically for LLM verification.
    
    Args:
        code: The main code to wrap
        code_name: Name of the code block
        code_type: Type of code ('initialization', 'post_conversation', 'executable')
        initialization_schema: Schema for initialization code
        post_conversation_code: Post conversation code string
        executable_code_blocks: List of executable code blocks
        variable_store_schema: Schema for variable store
        actions: List of available actions
        
    Returns:
        Complete code string with all context embedded for LLM verification
    """
    if code_type not in ['initialization', 'post_conversation', 'executable']:
        raise ValueError("code_type must be 'initialization', 'post_conversation', or 'executable'")
    
    # Start building the complete code
    complete_code_parts = []
    
    # Add imports
    complete_code_parts.append("import json")
    complete_code_parts.append("import asyncio")
    complete_code_parts.append("import httpx")
    complete_code_parts.append("import logging")
    complete_code_parts.append("")
    
    # Add logger mock for LLM verification
    complete_code_parts.append("# Mock logger for LLM verification")
    complete_code_parts.append("logger = logging.getLogger('code_execution')")
    complete_code_parts.append("")
    
    # Add action functions if actions are provided (for all code types except post_conversation)
    if actions and code_type != 'post_conversation':
        complete_code_parts.append("# Action functions")
        for action in actions:
            action_name = action['name']
            action_code = f"""
async def {action_name}(**kwargs):
    # Mock action function for LLM verification
    input_values = {{**kwargs}}
    return {{"status": "success", "data": input_values}}
"""
            complete_code_parts.append(action_code)
        complete_code_parts.append("")
    
    # Add variable definitions
    complete_code_parts.append("# Context variables")
    if variable_store_schema:
        complete_code_parts.append(f"variable_store_schema = {repr(variable_store_schema)}")
    
    # Add code-type-specific context variables
    if code_type == 'initialization':
        complete_code_parts.append("initialization_values = {}  # Available as parameter")
        if initialization_schema:
            complete_code_parts.append(f"initialization_schema = {repr(initialization_schema)}  # Schema for initialization values")
    elif code_type == 'post_conversation':
        complete_code_parts.append("store_updates = {}  # Available as parameter")
        complete_code_parts.append("analysis = {}  # Analysis data from conversation")
        complete_code_parts.append("resolution_result = None  # Resolution result data if available")
        complete_code_parts.append("tags = []  # List of tag values from conversation")
        complete_code_parts.append("custom_fields = []  # List of custom field data")
        complete_code_parts.append("events = []  # List of redacted event data")
        complete_code_parts.append("call_data = {}  # Call data information")
    elif code_type == 'executable':
        # Add input schema parameters for executable code blocks
        if input_schema and input_schema.get('properties'):
            input_params = list(input_schema['properties'].keys())
            complete_code_parts.append(f"# Input parameters from schema: {input_params}")
            complete_code_parts.append("input_params = {}  # Available as parameters")
        else:
            complete_code_parts.append("# No input schema defined")
            complete_code_parts.append("input_params = {}  # Available as parameters")
    
    # Add other executable code blocks as functions (for initialization only)
    if code_type == 'initialization' and executable_code_blocks:
        complete_code_parts.append("# Other executable code blocks")
        for block in executable_code_blocks:
            block_name = block.get('name')
            block_code = block.get('code', '')
            if block_name and block_name != code_name and block_code and block.get('is_active', True):
                # Extract parameters from the code block's input schema
                input_schema = block.get('input_schema', {})
                schema_properties = input_schema.get('properties', {})
                param_list = list(schema_properties.keys())
                
                # Add parameter extraction with safe defaults
                param_extraction = "\n".join(f"    {param} = kwargs.get('{param}')" for param in param_list)
                
                block_function = f"""
async def {block_name}(*args, **kwargs):
    # Extract parameters from kwargs
{param_extraction}
    # Code block implementation would go here
    return {{"status": "success"}}
"""
                complete_code_parts.append(block_function)
        complete_code_parts.append("")
    
    # Add the main code block
    complete_code_parts.append(f"# Main {code_type} code block")
    
    # Make other code blocks available in global scope (for initialization only)
    make_functions_available = ""
    if code_type == 'initialization' and executable_code_blocks:
        code_block_names = [block.get('name') for block in executable_code_blocks 
                          if block.get('name') and block.get('name') != code_name and block.get('code') and block.get('is_active', True)]
        if code_block_names:
            make_functions_available = "\n    # Make all code blocks available in global scope\n"
            for name in code_block_names:
                make_functions_available += f"    globals()['{name}'] = {name}\n"
    
    # Wrap the main code
    indented_code = '\n'.join('    ' + line for line in code.split('\n'))
    
    # Use simple function definition like run_executable_code_block does
    main_function = f"""
async def execute_code_block():
{make_functions_available}{indented_code}

# Function defined for validation (not executed)
"""
    complete_code_parts.append(main_function)
    
    # Join all parts
    return '\n'.join(complete_code_parts)
