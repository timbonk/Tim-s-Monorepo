import traceback
import json
from django.db import IntegrityError
from django.http import JsonResponse
from rest_framework.decorators import api_view, permission_classes
from agents.exceptions import UnauthorizedException
from agents.models import Agent, AgentTemplate
from agents.models import SharedCodeVersion, SharedCodeKind, PublishStatus, AgentSharedCodeAttachment
from agents.services import AgentService
from agents.types import AgentType
from agents.types.query_types import AgentFilter
from auth.utils import auth, get_user_org_info
from accounts.permissions import require_service_auth
from clients.elastic import elastic_client
from logger import Backend
import time
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from agents.serializers import CodeBlockAgentSerializer
from agents.reducto_utils import get_markdown
from agents.types.base_types import ImportItemKind
from agents.types.base_types import SupportedChannel
from .utils import parse_validation_error
from accounts.services import TeamService
from accounts.permissions import HasValidTeamAccess
from agents.models import MobileNumbers
from agents.models.chat import ChatConfig
from external.models import EmailRouting

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def attach_post_conversation_ref(request):
    """Attach a published shared code version as the source of post-conversation code.

    Body: { agent_id: str, version_id: str }
    """
    user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if user_info.get('error'):
        return JsonResponse({"error": "User not found"}, status=400)
    if not user_info.get('is_write_access', False):
        Backend.error("Invalid role for attach_post_conversation_ref")
        return JsonResponse({"error": "Invalid"}, status=400)

    data = request.data if hasattr(request, 'data') else json.loads(request.body)
    agent_id = data.get('agent_id')
    version_id = data.get('version_id')
    if not agent_id or not version_id:
        return JsonResponse({"error": "agent_id and version_id are required"}, status=400)

    try:
        # Validate version
        version = (
            SharedCodeVersion.objects.select_related('template', 'template__team')
            .get(id=version_id, template__org_id=user_info['org_id'])
        )
    except SharedCodeVersion.DoesNotExist:
        return JsonResponse({"error": "Version not found"}, status=404)

    # Team scoping check for template
    resolved_team = getattr(request, 'resolved_team', None)
    if version.template.team and resolved_team and str(version.template.team.id) != str(resolved_team.id):
        return JsonResponse({"error": "Access denied for requested team"}, status=403)

    # Must be committed (version IS NOT NULL) and correct kind
    if version.version is None:
        return JsonResponse({"error": "Only published versions can be attached"}, status=400)
    if version.template.kind != SharedCodeKind.POST_CONVERSATION.value:
        return JsonResponse({"error": "Version is not a post_conversation code block"}, status=400)

    try:
        agent = (
            Agent.objects.select_related('agent_template', 'agent_template__team')
            .get(id=agent_id, agent_template__org_id=user_info['org_id'])
        )
    except Agent.DoesNotExist:
        return JsonResponse({"error": "Agent not found"}, status=404)

    # Team scoping for agent
    if agent.agent_template.team and resolved_team and str(agent.agent_template.team.id) != str(resolved_team.id):
        return JsonResponse({"error": "Access denied for requested team"}, status=403)

    # Attach and clear staged inline diff
    try:
        # Clear staged inline post-conversation diff if present
        staged = agent.staged_changes or {}
        if isinstance(staged, dict) and 'post_conversation_code' in staged:
            staged.pop('post_conversation_code', None)
            agent.staged_changes = staged
        # Optionally clear inline code to avoid confusion
        agent.post_conversation_code = ''
        agent.post_conversation_code_version = version
        agent.save(update_fields=['staged_changes', 'post_conversation_code', 'post_conversation_code_version'])
        # Return fresh serialized agent
        agent_data = AgentService.get_serializer(agent).data
        return JsonResponse(agent_data, status=200)
    except Exception as e:
        Backend.error(f"Error attaching post conversation ref: {e}")
        return JsonResponse({"error": str(e)}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def detach_post_conversation_ref(request):
    """Detach the shared code reference and copy resolved code back inline.

    Body: { agent_id: str }
    """
    user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if user_info.get('error'):
        return JsonResponse({"error": "User not found"}, status=400)
    if not user_info.get('is_write_access', False):
        Backend.error("Invalid role for detach_post_conversation_ref")
        return JsonResponse({"error": "Invalid"}, status=400)

    data = request.data if hasattr(request, 'data') else json.loads(request.body)
    agent_id = data.get('agent_id')
    if not agent_id:
        return JsonResponse({"error": "agent_id is required"}, status=400)

    try:
        agent = (
            Agent.objects.select_related('agent_template', 'post_conversation_code_version', 'agent_template__team')
            .get(id=agent_id, agent_template__org_id=user_info['org_id'])
        )
    except Agent.DoesNotExist:
        return JsonResponse({"error": "Agent not found"}, status=404)

    resolved_team = getattr(request, 'resolved_team', None)
    if agent.agent_template.team and resolved_team and str(agent.agent_template.team.id) != str(resolved_team.id):
        return JsonResponse({"error": "Access denied for requested team"}, status=403)

    if not agent.post_conversation_code_version_id:
        return JsonResponse({"error": "No post-conversation reference attached"}, status=400)

    try:
        # Copy resolved code inline, remove reference, clear staged diff
        ref = agent.post_conversation_code_version
        agent.post_conversation_code = ref.code or ''
        staged = agent.staged_changes or {}
        if isinstance(staged, dict) and 'post_conversation_code' in staged:
            staged.pop('post_conversation_code', None)
            agent.staged_changes = staged
        agent.post_conversation_code_version = None
        agent.save(update_fields=['post_conversation_code', 'staged_changes', 'post_conversation_code_version'])
        agent_data = AgentService.get_serializer(agent).data
        return JsonResponse(agent_data, status=200)
    except Exception as e:
        Backend.error(f"Error detaching post conversation ref: {e}")
        return JsonResponse({"error": str(e)}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def pull_latest_post_conversation(request):
    """Update the attached reference to the latest published version on the same template.

    Body: { agent_id: str }
    """
    user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if user_info.get('error'):
        return JsonResponse({"error": "User not found"}, status=400)
    if not user_info.get('is_write_access', False):
        Backend.error("Invalid role for pull_latest_post_conversation")
        return JsonResponse({"error": "Invalid"}, status=400)

    data = request.data if hasattr(request, 'data') else json.loads(request.body)
    agent_id = data.get('agent_id')
    if not agent_id:
        return JsonResponse({"error": "agent_id is required"}, status=400)

    try:
        agent = (
            Agent.objects.select_related('agent_template', 'post_conversation_code_version__template', 'post_conversation_code_version__workspace', 'agent_template__team')
            .get(id=agent_id, agent_template__org_id=user_info['org_id'])
        )
    except Agent.DoesNotExist:
        return JsonResponse({"error": "Agent not found"}, status=404)

    resolved_team = getattr(request, 'resolved_team', None)
    if agent.agent_template.team and resolved_team and str(agent.agent_template.team.id) != str(resolved_team.id):
        return JsonResponse({"error": "Access denied for requested team"}, status=403)

    if not agent.post_conversation_code_version_id:
        return JsonResponse({"error": "No post-conversation reference attached"}, status=400)

    try:
        current_ref = agent.post_conversation_code_version
        template = current_ref.template
        latest = SharedCodeVersion.objects.latest_version(template, current_ref.workspace)
        if not latest:
            return JsonResponse({"error": "No published versions available"}, status=400)
        if latest.id == current_ref.id:
            # No change; return current agent
            agent_data = AgentService.get_serializer(agent).data
            agent_data['post_conversation_pull_latest'] = False
            return JsonResponse(agent_data, status=200)

        agent.post_conversation_code_version = latest
        agent.save(update_fields=['post_conversation_code_version'])
        agent_data = AgentService.get_serializer(agent).data
        agent_data['post_conversation_pull_latest'] = True
        agent_data['post_conversation_prev_version_id'] = current_ref.id
        agent_data['post_conversation_new_version_id'] = latest.id
        return JsonResponse(agent_data, status=200)
    except Exception as e:
        Backend.error(f"Error pulling latest post conversation ref: {e}")
        return JsonResponse({"error": str(e)}, status=500)


# ---------------------------------------------------------------------------
# Executable code block shared refs (attach/detach/pull latest)
# ---------------------------------------------------------------------------

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def attach_executable_block_ref(request):
    """Attach a published shared code version (kind=executable_block) to an agent.

    Body: { agent_id: str, version_id: str }
    """
    user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if user_info.get('error'):
        return JsonResponse({"error": "User not found"}, status=400)
    if not user_info.get('is_write_access', False):
        Backend.error("Invalid role for attach_executable_block_ref")
        return JsonResponse({"error": "Invalid"}, status=400)

    data = request.data if hasattr(request, 'data') else json.loads(request.body)
    agent_id = data.get('agent_id')
    version_id = data.get('version_id')
    if not agent_id or not version_id:
        return JsonResponse({"error": "agent_id and version_id are required"}, status=400)

    try:
        version = (
            SharedCodeVersion.objects.select_related('template', 'template__team')
            .get(id=version_id, template__org_id=user_info['org_id'])
        )
    except SharedCodeVersion.DoesNotExist:
        return JsonResponse({"error": "Version not found"}, status=404)

    resolved_team = getattr(request, 'resolved_team', None)
    if version.template.team and resolved_team and str(version.template.team.id) != str(resolved_team.id):
        return JsonResponse({"error": "Access denied for requested team"}, status=403)

    if version.version is None:
        return JsonResponse({"error": "Only published versions can be attached"}, status=400)
    if version.template.kind != SharedCodeKind.EXECUTABLE_BLOCK.value:
        return JsonResponse({"error": "Version is not an executable block"}, status=400)

    try:
        agent = (
            Agent.objects.select_related('agent_template', 'agent_template__team')
            .get(id=agent_id, agent_template__org_id=user_info['org_id'])
        )
    except Agent.DoesNotExist:
        return JsonResponse({"error": "Agent not found"}, status=404)

    if agent.agent_template.team and resolved_team and str(agent.agent_template.team.id) != str(resolved_team.id):
        return JsonResponse({"error": "Access denied for requested team"}, status=403)

    # Tool name is the template name (enforced snake_case at template creation)
    template_name = version.template.name

    # If already attached for this template, update the pinned version (Change Attached Code)
    existing_for_template = (
        AgentSharedCodeAttachment.objects
        .filter(agent=agent, template=version.template)
        .select_related('template', 'version')
        .first()
    )

    # Prevent name collisions with inline blocks or other attachments (excluding this template if already attached)
    inline_blocks = (agent.executable_code_blocks or [])
    inline_names = {b.get('name') for b in inline_blocks if isinstance(b, dict)}
    if not existing_for_template and template_name in inline_names:
        return JsonResponse({"error": f"Executable block '{template_name}' already exists inline"}, status=400)

    attached_qs = AgentSharedCodeAttachment.objects.filter(agent=agent)
    if existing_for_template:
        attached_qs = attached_qs.exclude(id=existing_for_template.id)
    existing_attached_names = set(attached_qs.values_list('template__name', flat=True))
    if template_name in existing_attached_names:
        return JsonResponse({"error": f"Executable block '{template_name}' already attached"}, status=400)

    try:
        if existing_for_template:
            # Update the pinned version on the existing attachment
            if existing_for_template.version_id != version.id:
                existing_for_template.version = version
                existing_for_template.save(update_fields=['version'])
        else:
            AgentSharedCodeAttachment.objects.create(
                agent=agent,
                org_id=agent.agent_template.org_id,
                template=version.template,
                version=version,
                created_by_id=user_info.get('user_id', ''),
            )
        # Fresh serialized agent with merged executable_code_blocks
        agent_data = AgentService.get_serializer(agent).data
        agent_data = AgentService._merge_shared_scenarios(agent, agent_data, runtime_merge=False)
        return JsonResponse(agent_data, status=200)
    except Exception as e:
        Backend.error(f"Error attaching executable block ref: {e}")
        return JsonResponse({"error": str(e)}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def detach_executable_block_ref(request):
    """Detach a shared executable block reference from an agent.

    Body: { agent_id: str, attachment_id: str }
    """
    user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if user_info.get('error'):
        return JsonResponse({"error": "User not found"}, status=400)
    if not user_info.get('is_write_access', False):
        Backend.error("Invalid role for detach_executable_block_ref")
        return JsonResponse({"error": "Invalid"}, status=400)

    data = request.data if hasattr(request, 'data') else json.loads(request.body)
    agent_id = data.get('agent_id')
    attachment_id = data.get('attachment_id')
    if not agent_id or not attachment_id:
        return JsonResponse({"error": "agent_id and attachment_id are required"}, status=400)

    try:
        agent = (
            Agent.objects.select_related('agent_template', 'agent_template__team')
            .get(id=agent_id, agent_template__org_id=user_info['org_id'])
        )
    except Agent.DoesNotExist:
        return JsonResponse({"error": "Agent not found"}, status=404)

    resolved_team = getattr(request, 'resolved_team', None)
    if agent.agent_template.team and resolved_team and str(agent.agent_template.team.id) != str(resolved_team.id):
        return JsonResponse({"error": "Access denied for requested team"}, status=403)

    try:
        att = AgentSharedCodeAttachment.objects.select_related('template').get(id=attachment_id, agent=agent)
    except AgentSharedCodeAttachment.DoesNotExist:
        return JsonResponse({"error": "Attachment not found"}, status=404)

    try:
        att.delete()
        agent_data = AgentService.get_serializer(agent).data
        agent_data = AgentService._merge_shared_scenarios(agent, agent_data, runtime_merge=False)
        return JsonResponse(agent_data, status=200)
    except Exception as e:
        Backend.error(f"Error detaching executable block ref: {e}")
        return JsonResponse({"error": str(e)}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def pull_latest_executable_block(request):
    """Update an attachment to the latest published version on the same template.

    Body: { agent_id: str, attachment_id: str }
    """
    user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if user_info.get('error'):
        return JsonResponse({"error": "User not found"}, status=400)
    if not user_info.get('is_write_access', False):
        Backend.error("Invalid role for pull_latest_executable_block")
        return JsonResponse({"error": "Invalid"}, status=400)

    data = request.data if hasattr(request, 'data') else json.loads(request.body)
    agent_id = data.get('agent_id')
    attachment_id = data.get('attachment_id')
    if not agent_id or not attachment_id:
        return JsonResponse({"error": "agent_id and attachment_id are required"}, status=400)

    try:
        agent = (
            Agent.objects.select_related('agent_template', 'agent_template__team')
            .get(id=agent_id, agent_template__org_id=user_info['org_id'])
        )
    except Agent.DoesNotExist:
        return JsonResponse({"error": "Agent not found"}, status=404)

    resolved_team = getattr(request, 'resolved_team', None)
    if agent.agent_template.team and resolved_team and str(agent.agent_template.team.id) != str(resolved_team.id):
        return JsonResponse({"error": "Access denied for requested team"}, status=403)

    try:
        att = AgentSharedCodeAttachment.objects.select_related('version', 'version__workspace', 'template').get(id=attachment_id, agent=agent)
    except AgentSharedCodeAttachment.DoesNotExist:
        return JsonResponse({"error": "Attachment not found"}, status=404)

    try:
        template = att.template
        latest = SharedCodeVersion.objects.latest_version(template, att.version.workspace)
        if not latest:
            return JsonResponse({"error": "No published versions available"}, status=400)
        if latest.id == att.version_id:
            agent_data = AgentService.get_serializer(agent).data
            agent_data = AgentService._merge_shared_scenarios(agent, agent_data, runtime_merge=False)
            agent_data["executable_block_pull_latest"] = False
            return JsonResponse(agent_data, status=200)

        prev_id = att.version_id
        att.version = latest
        att.save(update_fields=['version'])
        agent_data = AgentService.get_serializer(agent).data
        agent_data = AgentService._merge_shared_scenarios(agent, agent_data, runtime_merge=False)
        agent_data["executable_block_pull_latest"] = True
        agent_data["executable_block_prev_version_id"] = prev_id
        agent_data["executable_block_new_version_id"] = latest.id
        return JsonResponse(agent_data, status=200)
    except Exception as e:
        Backend.error(f"Error pulling latest executable block ref: {e}")
        return JsonResponse({"error": str(e)}, status=500)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def create_agent_template(request):
    """Create a new agent template.

    Supports two content-types:
    1. application/json – current behaviour
    2. multipart/form-data – allows uploading files under the form key
       ``documents`` (multiple files supported).  The files are currently
       *ignored* by business logic but accepted so that the FE can already send
       them without breaking the endpoint.
    """
    user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if user_info.get('error'):
        return JsonResponse({"error": "User not found"}, status=400)
    
    if not user_info.get('is_write_access', False):
        # Intentionally masking the error in response
        Backend.error(f"Invalid role")
        return Response({"error": "Invalid"}, status=400)
    
    # ------------------------------------------------------------------
    # Parse payload based on content-type
    # ------------------------------------------------------------------
    initial_policies = None

    if request.content_type.startswith('multipart/form-data'):
        post = request.POST
        files = request.FILES.getlist('documents')

        # Access fields as strings
        agent_type = post.get('agent_type')
        name = post.get('name')
        full_name = post.get('full_name')
        description = post.get('description', "")

        if files:
            Backend.info(f"Received {len(files)} relevant documents during agent creation: {[f.name for f in files]}")

        # get the markdown for each file 
        markdowns = []
        for file in files:
            markdown = get_markdown(file)
            markdowns.append(markdown)
            Backend.info(f"Markdown for {file.name}: {markdown}")

        initial_policies = "\n\n".join(f"# {file.name}\n{markdown}" for file, markdown in zip(files, markdowns))
    else:
        data = json.loads(request.body)
        agent_type = data.get('agent_type')
        name = data.get('name')
        full_name = data.get('full_name')
        description = data.get('description', "")
  

    if not agent_type or not name or not (full_name and full_name.strip()):
        return JsonResponse(
            {"error": "agent_type, full_name, and name are required"},
            status=400
        )

    # Resolved team provided by permission; fallback to default when no team_id provided
    resolved_team = getattr(request, 'resolved_team', None)
    if not resolved_team:
        return JsonResponse({"error": "Team is required to create an agent"}, status=400)

    try:
        # Create new agent using service
        agent: dict = AgentService.create_agent_template(
            org_id=user_info['org_id'],
            user_id=user_info['user_id'],
            agent_type=agent_type,
            name=name,
            last_edited_by_name=full_name,
            description=description,
            initial_policies=initial_policies,
            team_id=str(resolved_team.id),
        )
        return JsonResponse(agent, status=201)
    except Exception as e:
        print(f"Error creating agent template: {e}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def create_agent_version(request):
    user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if user_info.get('error'):
        return JsonResponse({"error": "User not found"}, status=400)
    
    if not user_info.get('is_write_access', False):
        # Intentionally masking the error in response
        Backend.error(f"Invalid role")
        return Response({"error": "Invalid"}, status=400)
    
    data = json.loads(request.body)
    agent_id = data.get('agent_id')
    full_name = data.get('full_name')

    if not all([agent_id, full_name]):
        return JsonResponse({"error": "agent_id and full_name are required"}, status=400)
    
    try:
        #create the agent version
        agent: dict = AgentService.create_agent_from_version(
            org_id=user_info['org_id'], 
            agent_id=agent_id,
            last_edited_by_id=user_info['user_id'],
            last_edited_by_name=full_name
        )

        return JsonResponse(agent, status=201)
    except ValueError as e:
        return JsonResponse({"error": str(e)}, status=400)
    except IntegrityError:
        return JsonResponse({"error": "Something went wrong, please try again."}, status=409)
    except Exception as e:
        print(f"Error creating agent version: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def get_agent(request):
    user_info = get_user_org_info(request.propelauth_user)
    if user_info.get('error'):
        return JsonResponse({"error": "User not found"}, status=400)

    data = json.loads(request.body)
    agent_id = data.get('agent_id')
    is_dev_mode = data.get('is_dev_mode')
    channel = data.get('channel')

    agent = AgentService.get_agent(org_id=user_info['org_id'], agent_id=agent_id, is_dev_mode=is_dev_mode, channel=channel)
    
    # Channel-specific shaping is handled by serializers via context; no extra shaping here
    
    return JsonResponse(agent, status=200)


@api_view(['POST'])
@permission_classes([require_service_auth({'agents'})])
def get_agent_no_auth(request):
    """This is the endpoint that is used for all requests from agents repo"""
    data = None
    try:
        data = json.loads(request.body)
        agent_id = data.get('agent_id')
        mobile_number = data.get('mobile_number')
        email_address = data.get('email_address')
        experiment_id = data.get('experiment_id')
        agent_template_id = data.get('agent_template_id')
        org_id = data.get('org_id')
        channel = data.get('channel')  # optional: 'chat' or 'voice'

        if not agent_id and not mobile_number and not email_address and not experiment_id and not agent_template_id:
            return JsonResponse({"error": "agent_id or mobile_number or email_address or experiment_id or agent_template_id is required"}, status=400)

        if agent_id and mobile_number:
            Backend.error(f"Invalid request: agent_id and mobile_number provided")
            return JsonResponse({"error": "only one of agent_id or mobile_number is required"}, status=400)

        if email_address and (agent_id or mobile_number or agent_template_id):
            Backend.error(f"Invalid request: email_address provided with another identifier")
            return JsonResponse({"error": "email_address cannot be combined with agent_id, mobile_number, or agent_template_id"}, status=400)

        agent = AgentService.get_agent_no_auth(
            agent_template_id=agent_template_id,
            agent_id=agent_id,
            mobile_number=mobile_number,
            email_address=email_address,
            experiment_id=experiment_id,
            org_id=org_id,
            channel=channel
        )

        # for mobile number, we need to return the default initialization values
        if mobile_number:
            try:
                number = MobileNumbers.objects.get(number=mobile_number, active=True, org_id=agent.get('org_id'))
                agent['default_initialization_values'] = number.default_initialization_values
            except MobileNumbers.DoesNotExist:
                pass

        # for email address, return the from_name from the email route
        if email_address:
            try:
                normalized_email = email_address.strip().lower()
                if '@' in normalized_email:
                    email_domain = normalized_email.split('@')[1]
                    route = EmailRouting.objects.get(
                        domain__name=email_domain,
                        domain__deleted_at__isnull=True,
                        domain__status='verified',
                        email=normalized_email
                    )
                    agent['email_from_name'] = route.from_name
            except EmailRouting.DoesNotExist:
                pass

        return JsonResponse(agent, status=200)
    except UnauthorizedException as e:
        return JsonResponse({"error": str(e)}, status=401)
    except Exception as e:
        safe_data = data if data is not None else "unavailable"
        Backend.error(f"Error in get_agent_no_auth: {e}, traceback: {traceback.format_exc()}, data in the request: {safe_data}")
        return JsonResponse({"error": str(e)}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def get_all_agents_for_template(request):
    user_info = get_user_org_info(request.propelauth_user)
    if user_info.get('error'):
        return JsonResponse({"error": "User not found"}, status=400)
        
    data = json.loads(request.body)
    agent_template_id = data.get('agent_template_id')
    if not agent_template_id:
        return JsonResponse({"error": "agent_template_id is required"}, status=400)

    # Get pagination parameters with defaults
    page = int(data.get('page', 1))
    items_per_page = int(data.get('items_per_page', 10))
    include_document_counts = data.get('include_ticket_counts', False)
    ticket_medium = data.get('ticket_medium')  # Optional: 'chat', 'voice', 'email'

    response = AgentService.get_all_agents_for_template(
        org_id=user_info['org_id'], 
        agent_template_id=agent_template_id,
        page=page,
        items_per_page=items_per_page,
        include_document_counts=include_document_counts,
        ticket_medium=ticket_medium
    )
    return JsonResponse(response, safe=False, status=200)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def get_all_templates(request):
    # Get user org info
    user_info = get_user_org_info(request.propelauth_user)
    if user_info.get('error'):
        return JsonResponse({"error": "User not found"}, status=400)
    
    data: dict = json.loads(request.body)
    
    # Resolve team
    resolved_team = getattr(request, 'resolved_team', None)
    filter_params = AgentFilter(
        page=data.get('page', 1),
        items_per_page=data.get('items_per_page', 10),
        keywords=data.get('keywords', []),
        sort_by=data.get('sort_by', 'updated_at'),
        sort_order=data.get('sort_order', 'asc'),
        team_id=str(resolved_team.id) if resolved_team else None,
    )
        
    templates = AgentService.get_all_templates(
        org_id=user_info['org_id'],
        filter_params=filter_params
    )
    return JsonResponse(templates, safe=False)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def update_agent(request):
    # Get user org info
    user_info = get_user_org_info(request.propelauth_user)
    if user_info.get('error'):
        return JsonResponse({"error": "User not found"}, status=400)
    
    if not user_info.get('is_write_access', False):
        # Intentionally masking the error in response
        Backend.error(f"Invalid role")
        return Response({"error": "Invalid"}, status=400)

    agent_data: dict = request.data
    # Optional channel param to scope updates
    channel = agent_data.get('channel')

    # Remove voice_config if this is a chat-scoped update
    if channel and str(channel).lower() == SupportedChannel.CHAT and 'voice_config' in agent_data:
        del agent_data['voice_config']

    agent_id: str = agent_data.get('id')
    if not agent_id:
        return JsonResponse({"error": "agent_id is required"}, status=400)
    
    user_id = user_info['user_id']
    if not user_id:
       return JsonResponse({"error": "user_id not found"}, status=400) 
    
    full_name = agent_data.get('full_name')
    if not full_name:
       return JsonResponse({"error": "user full name not found"}, status=400) 
        

    try:
        agent = AgentService.update_agent(
            agent_id=agent_id,
            org_id=user_info['org_id'],
            last_edited_by_id=user_id,
            last_edited_by_name=full_name,
            data=agent_data,
            org_name=user_info['org_name'],
            channel=channel
        )
        return JsonResponse(agent, status=200)
    except ValidationError as e:
        # Handle validation errors specifically
        error_message = parse_validation_error(e)
        Backend.info(f"Validation error updating agent: {error_message}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": error_message}, status=400)
    except Exception as e:
        # Get the error message in a clean format
        if hasattr(e, 'detail'):
            error = ", ".join(e.detail) if isinstance(e.detail, list) else str(e.detail)
        else:
            error = str(e)
            
        print(f"Error updating agent: {error}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": error}, status=400)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def delete_agent(request):
    # Get user org info
    user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if user_info.get('error'):
        return JsonResponse({"error": "User not found"}, status=400)
    
    if not user_info.get('is_write_access', False):
        # Intentionally masking the error in response
        Backend.error(f"Invalid role")
        return Response({"error": "Invalid"}, status=400)

    data = json.loads(request.body)
    agent_template_id = data.get('agent_template_id')

    if not agent_template_id:
        return JsonResponse({"error": "agent_template_id is required"}, status=400)

    # Team scoping is enforced inside the service via team_id; no need to prefetch here
    resolved_team = getattr(request, 'resolved_team', None)
    try:
        AgentService.delete_agent(
            org_id=user_info['org_id'],
            agent_template_id=str(agent_template_id),
            team_id=str(resolved_team.id) if resolved_team else None,
        )
    except ValueError as e:
        return JsonResponse({"error": str(e)}, status=400)
    return JsonResponse({"message": "Agent deleted successfully"})


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def publish_agent(request):
    # Get user org info
    user_info = get_user_org_info(request.propelauth_user)
    if user_info.get('error'):
        return JsonResponse({"error": "User not found"}, status=400)
    
    if not user_info.get('is_write_access', False):
        # Intentionally masking the error in response
        Backend.error(f"Invalid role")
        return Response({"error": "Invalid"}, status=400)

    data = json.loads(request.body)
    agent_id = data.get('agent_id')
    full_name = data.get('full_name')

    if not all([agent_id, full_name]):
        return JsonResponse({"error": "agent_id and full_name are required"}, status=400)

    try:
        # Make agent live using service
        agent = AgentService.make_agent_live(
            agent_id=agent_id,
            org_id=user_info['org_id'],
            last_published_by_id=user_info['user_id'],
            last_published_by_name=full_name
        )
        return JsonResponse(agent, status=200)
    except Agent.DoesNotExist:
        return JsonResponse({"error": "Agent not found"}, status=404)
    except ValueError as e:
        return JsonResponse({"error": str(e)}, status=400)
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def get_latest_agent(request):
    user_org_info = get_user_org_info(request.propelauth_user)
    if user_org_info.get('error'):
        return JsonResponse({"error": "User not found"}, status=401)

    agent_template_id = request.data.get('agent_template_id')
    if not agent_template_id:
        return JsonResponse({"error": "agent_template_id is required"}, status=400)

    try:
        latest_agent: dict = AgentService.get_latest_agent(org_id=user_org_info['org_id'], agent_template_id=agent_template_id)

        print(f"Latest agent: {latest_agent}")
        return JsonResponse(latest_agent, status=200)
    except (Agent.DoesNotExist, AgentTemplate.DoesNotExist):
        return JsonResponse({"error": "Invalid agent_template_id"}, status=400)
    except ValueError as e:
        return JsonResponse({"error": str(e)}, status=404)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def get_all_agent_versions(request):
    user_info = get_user_org_info(request.propelauth_user)
    data = json.loads(request.body)

    if not data.get('agent_template_ids'):
        return JsonResponse({'error': 'agent_template_ids is required'}, status=400)

    try:
        # Get all agent versions for the given template IDs
        agents = Agent.objects.filter(
            agent_template_id__in=data['agent_template_ids'],
            agent_template__org_id=user_info['org_id'],
        ).order_by('agent_template_id', 'version')

        # Group versions by template ID
        versions_by_template = {}
        for agent in agents:
            if agent.agent_template_id not in versions_by_template:
                versions_by_template[agent.agent_template_id] = []
            
            versions_by_template[agent.agent_template_id].append({
                'id': agent.id,
                'version': agent.version,
                'created_at': agent.created_at,
                'template_id': agent.agent_template_id,
                'template_name': agent.agent_template.name
            })

        return JsonResponse(versions_by_template)

    except Exception as e:
        Backend.error(f"Error in get_all_agent_versions: {str(e)}")
        return JsonResponse({'error': str(e)}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def delete_document(request):
    user_info = get_user_org_info(request.propelauth_user)
    if user_info.get('error'):
        return JsonResponse({"error": "User not found"}, status=401)
    
    if not user_info.get('is_write_access', False):
        # Intentionally masking the error in response
        Backend.error(f"Invalid role")
        return Response({"error": "Invalid"}, status=400)
    
    data = json.loads(request.body)

    doc_id = data.get('doc_id')
    ticket_medium = data.get('ticket_medium')
    org_id = user_info['org_id']

    if not doc_id or not ticket_medium:
        return JsonResponse({'error': 'doc_id and ticket_medium are required'}, status=400)
    
    try:
        success = elastic_client.delete_document(doc_id=doc_id, org_id=org_id, ticket_medium=ticket_medium)
        if not success:
            return JsonResponse({'error': 'Document not found'}, status=404)
        
        return JsonResponse({'message': 'Document removed successfully'}, status=200)
    except Exception as e:
        return JsonResponse({'error': 'Document not found'}, status=404)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def make_agent_live(request):
    # Get user org info
    user_info = get_user_org_info(request.propelauth_user)
    if user_info.get('error'):
        return JsonResponse({"error": "User not found"}, status=400)
    
    if not user_info.get('is_write_access', False):
        # Intentionally masking the error in response
        Backend.error(f"Invalid role")
        return Response({"error": "Invalid"}, status=400)

    data = json.loads(request.body)
    agent_id = data.get('agent_id')
    full_name = data.get('full_name')

    if not all ([agent_id, full_name]):
        return JsonResponse({"error": "agent_id and full_name are required"}, status=400)

    try:
        # Make agent live using service
        new_agent_data: dict = AgentService.make_agent_live(org_id=user_info['org_id'], agent_id=agent_id, last_published_by_id=user_info['user_id'], last_published_by_name=full_name)
        return JsonResponse(new_agent_data, status=200)

    except Agent.DoesNotExist:
        return JsonResponse({"error": "Agent not found"}, status=404)

    except Exception as e:
        print(f"Error making agent live: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def create_new_version(request):
    user_info = get_user_org_info(request.propelauth_user)
    if user_info.get('error'):
        return JsonResponse({"error": "User not found"}, status=400)
    
    if not user_info.get('is_write_access', False):
        # Intentionally masking the error in response
        Backend.error(f"Invalid role")
        return Response({"error": "Invalid"}, status=400)

    data = json.loads(request.body)
    agent_id = data.get('agent_id')
    is_make_live = data.get('is_make_live')
    full_name = data.get('full_name')
    commit_message = data.get('commit_message')

    if not all([agent_id, full_name]):
        return JsonResponse({"error": "agent_id and full_name are required"}, status=400)

    try:
        # Create a new version and make it live
        new_agent_data: dict = AgentService.create_new_version(
            org_id=user_info['org_id'], 
            agent_id=agent_id, 
            is_make_live=is_make_live,
            last_edited_by_id=user_info['user_id'],
            last_edited_by_name=full_name,
            commit_message=commit_message,
        )
        return JsonResponse(new_agent_data, status=200)
        
    except ValueError as e:
        return JsonResponse({"error": str(e)}, status=400)
    except IntegrityError:
        return JsonResponse({"error": "Something went wrong, please try again."}, status=409)
    except Exception as e:
        print(f"Error creating new version and making it live: {is_make_live}, {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def copy_agent_to_draft(request):
    user_info = get_user_org_info(request.propelauth_user)
    if user_info.get('error'):
        return JsonResponse({"error": "User not found"}, status=400)
    
    if not user_info.get('is_write_access', False):
        # Intentionally masking the error in response
        Backend.error(f"Invalid role")
        return Response({"error": "Invalid"}, status=400)

    data = json.loads(request.body)
    agent_id = data.get('agent_id')
    full_name = data.get('full_name')

    if not all([agent_id, full_name]):
        return JsonResponse({"error": "agent_id and full_name are required"}, status=400)

    try:
        # Copy agent to draft using service
        agent_data: dict = AgentService.copy_agent_to_draft(
            org_id=user_info['org_id'], 
            agent_id=agent_id,
            last_edited_by_id=user_info['user_id'],
            last_edited_by_name=full_name
        )
        return JsonResponse(agent_data, status=200)

    except Agent.DoesNotExist:
        return JsonResponse({"error": "Agent not found"}, status=404)
    except ValueError as e:
        return JsonResponse({"error": str(e)}, status=400)
    except IntegrityError:
        return JsonResponse({"error": "A draft already exists for this agent. Please refresh and try again."}, status=409)
    except Exception as e:
        print(f"Error moving agent to draft: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=500)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def run_code_block(request):
    try:
        start_time = time.time()
        
        user_org_info = get_user_org_info(request.propelauth_user)
        if user_org_info.get('error'):
            return Response({
                "status_code": 401,
                "error": "User not found",
                "data": None,
                "duration": round((time.time() - start_time) * 1000, 2)
            }, status=401)
        
        data = json.loads(request.body)

        active_code_block = data.get("active_code_block")
        if not active_code_block:
            return Response({
                "status_code": 401,
                "error": "Active code block required",
                "data": None,
                "duration": round((time.time() - start_time) * 1000, 2)
            }, status=401)

        selected_agent = data.get("selected_agent")
        
        if not selected_agent:
            return Response({
                "status_code": 401,
                "error": "Agent required",
                "data": None,
                "duration": round((time.time() - start_time) * 1000, 2)
            }, status=401)

        # Validate the incoming agent data using the code block specific serializer
        agent_serializer = CodeBlockAgentSerializer(data=selected_agent)
        if not agent_serializer.is_valid():
            return Response({
                "status_code": 400,
                "error": f"Invalid agent data: {agent_serializer.errors}",
                "data": None,
                "duration": round((time.time() - start_time) * 1000, 2)
            }, status=400)

        test_input = data.get("test_input", {})

        print('test_input', test_input)
        
        # Extract team_id from agent_template for secret resolution
        agent_template = selected_agent.get('agent_template', {}) or {}
        team_id = agent_template.get('team')

        # Run the code block using the service with only the necessary fields
        result = AgentService.run_executable_code_block(
            initialization_schema=selected_agent['initialization_schema'],
            initialization_code=selected_agent['initialization_code'],
            post_conversation_code=selected_agent['post_conversation_code'],
            executable_code_blocks=selected_agent['executable_code_blocks'],
            variable_store_schema=selected_agent.get('variable_store_schema'),
            actions=selected_agent.get('actions'),
            code_block_name=active_code_block,
            test_input=test_input,
            team_id=team_id,
        )
        
        # Format the response
        response_data = {
            "status_code": 200 if result["status"] == "success" else 500,
            "data": {
                "logs": result["logs"],
                "result": result.get("result"),
                "error": result.get("error")
            },
            "duration": f"{round((time.time() - start_time) * 1000, 2)}ms",
            "error": None if result["status"] == "success" else result["error"]
        }
        
        return Response(response_data, status=200)
        
    except Exception as e:
        duration = round((time.time() - start_time) * 1000, 2)  # duration in ms
        print(f"Error: {str(e)}, traceback: {traceback.format_exc()}")
        return Response({
            "status_code": 500,
            "error": str(e),
            "data": None,
            "duration": duration
        }, status=500)
    
@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def upload_policy(request):
    """
    Handle file uploads for policy scenarios and convert them to markdown.
    Expects multiple files, a scenario name, and an agent_id in the request.
    """
    try:
        # Get user org info
        user_info = get_user_org_info(request.propelauth_user)
        if user_info.get('error'):
            return JsonResponse({"error": "User not found"}, status=400)
        
        if not user_info.get('is_write_access', False):
            # Intentionally masking the error in response
            Backend.error(f"Invalid role")
            return Response({"error": "Invalid"}, status=400)

        # Get files, scenario name, and agent_id from request
        files = request.FILES.getlist('files')
        name = request.POST.get('name')
        # Retrieve kind as a raw string first
        kind_str = request.POST.get('kind')
        agent_id = request.POST.get('agent_id')

        if not files:
            Backend.error(f"No files provided")
            return JsonResponse({"error": "No files provided"}, status=400)
        
        if not name:
            Backend.error(f"name is required")
            return JsonResponse({"error": "name is required"}, status=400)

        if not agent_id:
            Backend.error(f"agent_id is required")
            return JsonResponse({"error": "agent_id is required"}, status=400)

        # Validate and convert kind to ImportItemKind enum
        if not kind_str:
            Backend.error("kind is required")
            return JsonResponse({"error": "kind is required"}, status=400)

        try:
            kind = ImportItemKind(kind_str.lower())
        except ValueError:
            valid_kinds = [k.value for k in ImportItemKind]
            Backend.error(f"Invalid kind value: {kind_str}")
            return JsonResponse({"error": f"Invalid kind. Must be one of {valid_kinds}"}, status=400)

        # Use the service to handle the file upload and markdown conversion
        result = AgentService.handle_policy_file_upload(
            org_id=user_info['org_id'],
            agent_id=agent_id,
            files=files,
            name=name,
            kind=kind
        )

        return JsonResponse({"success": result}, status=200)

    except ValueError as e:
        return JsonResponse({"error": str(e)}, status=400)
    except Exception as e:
        Backend.error(f"Error uploading policy files: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=500)
    
@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def duplicate_agent(request):
    user_info = get_user_org_info(request.propelauth_user)
    if user_info.get('error'):
        return JsonResponse({"error": "User not found"}, status=400)
    
    if not user_info.get('is_write_access', False):
        # Intentionally masking the error in response
        Backend.error(f"Invalid role")
        return Response({"error": "Invalid"}, status=400)
    
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        Backend.error(f"Malformed JSON")
        return JsonResponse({"error": "Malformed JSON"}, status=400)

    agent_id = data.get('agent_id')
    agent_type = data.get('agent_type')
    name = data.get('name')
    full_name = data.get('full_name')

    if not all([agent_id, agent_type, name, full_name]):
        Backend.error(f"agent_id, agent_type, full_name and name are required")
        return JsonResponse({"error": "agent_id, agent_type and name are required"}, status=400)

    try:
        # Create new agent using service
        agent: dict = AgentService.duplicate_agent(
            org_id=user_info['org_id'],
            user_id=user_info['user_id'],
            agent_id=agent_id,
            agent_type=agent_type,
            name=name,
            last_edited_by_name=full_name
        )
        return JsonResponse(agent, status=201)
    except Exception as e:
        Backend.error(f"Error duplicating agent_id: {agent_id}, to {agent_type}, {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=500)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def unlock_agent(request):
    """
    Update only the locking information for an agent.
    """
    user_info = get_user_org_info(request.propelauth_user)
    if user_info.get('error'):
        return JsonResponse({"error": "User not found"}, status=400)
    
    if not user_info.get('is_write_access', False):
        # Intentionally masking the error in response
        Backend.error(f"Invalid role")
        return Response({"error": "Invalid"}, status=400)
    
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        Backend.error(f"Malformed JSON")
        return JsonResponse({"error": "Malformed JSON"}, status=400)

    try:
        # Get request data
        data = request.data
        agent_id = data.get('agent_id')
        unlocked_by_name = data.get('full_name')
        
        if not agent_id:
            return Response({"error": "agent_id is required"}, status=400)
        if not unlocked_by_name:
            return Response({"error": "unlocked_by_name is required"}, status=400)

        # Update agent lock info
        updated_agent = AgentService.unlock_agent(
            org_id=user_info['org_id'],
            agent_id=agent_id,
            last_locked_by_id=user_info['user_id'],
            last_locked_by_name=unlocked_by_name
        )

        return Response(updated_agent)

    except ValueError as e:
        return Response({"error": str(e)}, status=400)
    except Exception as e:
        Backend.error(f"Error in update_agent_lock_info: {str(e)}, traceback: {traceback.format_exc()}")
        return Response({"error": str(e)}, status=500)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def add_approval(request):
    """
    Add an approval for an agent from a user for a specific department.
    """
    user_info = get_user_org_info(request.propelauth_user)
    if user_info.get('error'):
        return JsonResponse({"error": "User not found"}, status=400)
    
    if not user_info.get('is_write_access', False):
        # Intentionally masking the error in response
        Backend.error(f"Invalid role")
        return Response({"error": "Invalid"}, status=400)

    data = json.loads(request.body)
    agent_id = data.get('agent_id')
    full_name = data.get('full_name')
    department = data.get('department', 'operations')

    if not all([agent_id, full_name]):
        return JsonResponse({"error": "agent_id and full_name are required"}, status=400)

    try:
        # Add approval using service
        agent = AgentService.add_approval(
            org_id=user_info['org_id'],
            agent_id=agent_id,
            user_id=user_info['user_id'],
            user_name=full_name,
            department=department
        )
        return JsonResponse(agent, status=200)
    except ValueError as e:
        return JsonResponse({"error": str(e)}, status=400)
    except Exception as e:
        print(f"Error adding approval: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=500)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def remove_approval(request):
    """
    Remove an approval for an agent from a user for a specific department.
    """
    user_info = get_user_org_info(request.propelauth_user)
    if user_info.get('error'):
        return JsonResponse({"error": "User not found"}, status=400)
    
    if not user_info.get('is_write_access', False):
        # Intentionally masking the error in response
        Backend.error(f"Invalid role")
        return Response({"error": "Invalid"}, status=400)

    data = json.loads(request.body)
    agent_id = data.get('agent_id')
    department = data.get('department', 'operations')

    if not agent_id:
        return JsonResponse({"error": "agent_id is required"}, status=400)

    try:
        # Remove approval using service
        agent = AgentService.remove_approval(
            org_id=user_info['org_id'],
            agent_id=agent_id,
            user_id=user_info['user_id'],
            department=department
        )
        return JsonResponse(agent, status=200)
    except ValueError as e:
        return JsonResponse({"error": str(e)}, status=400)
    except Exception as e:
        print(f"Error removing approval: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=500)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def request_approval(request):
    """
    Request approval for an agent to go live.
    Sets the approval status to pending and returns the agent.
    """
    user_info = get_user_org_info(request.propelauth_user)
    if user_info.get('error'):
        return JsonResponse({"error": "User not found"}, status=400)
    
    if not user_info.get('is_write_access', False):
        # Intentionally masking the error in response
        Backend.error(f"Invalid role")
        return Response({"error": "Invalid"}, status=400)

    data = json.loads(request.body)
    agent_id = data.get('agent_id')
    full_name = data.get('full_name')

    if not all([agent_id, full_name]):
        return JsonResponse({"error": "agent_id and full_name are required"}, status=400)

    try:
        # Request approval using service
        agent = AgentService.request_approval(
            org_id=user_info['org_id'],
            agent_id=agent_id,
            last_published_by_id=user_info['user_id'],
            last_published_by_name=full_name
        )
        return JsonResponse(agent, status=200)
    except ValueError as e:
        return JsonResponse({"error": str(e)}, status=400)
    except Exception as e:
        print(f"Error requesting approval: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=500)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def reset_approvals(request):
    """
    Reset the agent's approval info to match the agent template's default.
    This clears all approvals and resets to the template's approval configuration.
    """
    user_info = get_user_org_info(request.propelauth_user)
    if user_info.get('error'):
        return JsonResponse({"error": "User not found"}, status=400)
    
    if not user_info.get('is_write_access', False):
        # Intentionally masking the error in response
        Backend.error(f"Invalid role")
        return Response({"error": "Invalid"}, status=400)

    data = json.loads(request.body)
    agent_id = data.get('agent_id')

    if not agent_id:
        return JsonResponse({"error": "agent_id is required"}, status=400)

    try:
        # Reset approvals using service
        agent = AgentService.reset_approvals(
            org_id=user_info['org_id'],
            agent_id=agent_id
        )
        return JsonResponse(agent, status=200)
    except ValueError as e:
        return JsonResponse({"error": str(e)}, status=400)
    except Exception as e:
        print(f"Error resetting approvals: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=500)


@api_view(['POST'])
@permission_classes([require_service_auth({'jobs'})])
def get_agents_with_stale_timeout(request):
    """Get all agents that have stale_session_timeout_minutes configured.
    
    Returns a list of agents with their org_id, agent_id, and timeout value.
    Used by the stale session cleanup cron job.
    """
    try:
        # Query ChatConfig where stale_session_timeout_minutes is not null
        configs = ChatConfig.objects.filter(
            stale_session_timeout_minutes__isnull=False
        ).select_related('agent', 'agent__agent_template')
        
        result = []
        for config in configs:
            agent = config.agent
            result.append({
                "org_id": str(agent.agent_template.org_id),
                "agent_id": str(agent.id),
                "agent_template_id": str(agent.agent_template_id),
                "agent_name": agent.agent_template.name,
                "stale_session_timeout_minutes": config.stale_session_timeout_minutes,
            })
        
        Backend.info(f"Found {len(result)} agents with stale timeout configured")
        return JsonResponse(result, safe=False, status=200)
        
    except Exception as e:
        Backend.error(f"Error getting agents with stale timeout: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=500)
