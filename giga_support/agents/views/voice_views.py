import uuid
import json
from django.http import JsonResponse
from rest_framework.decorators import api_view, permission_classes

from agents.models import Agent, AgentTemplate
from agents.utils import create_participant_token
from shared.enums import Language, LANGUAGE_STT_SUPPORT
from auth.utils import validate_authorization
from shared.utils.vault import get_secret
from logger import Backend
from clients.elastic import elastic_client
from services.types import TicketMedium
from accounts.permissions import require_service_auth
from auth.utils import auth
from accounts.team_access import resolve_and_enforce_team


@api_view(['GET'])
def get_room_id(request):
    try:
        Backend.info("Starting get_room_id process")
        
        agent_id = request.GET.get('agent_id', None)
        agent_template_id = request.GET.get('agent_template_id')
        # Voice ID is optional. This is used to get a specific voice for the agent
        voice_id = request.GET.get('voice_id', "")
        initialization_values = request.GET.get('initialization_values')
        # Optional: phone number (E.164) to enable SMS during web call
        customer_e164 = request.GET.get('customer_e164', None)

        if initialization_values:
            initialization_values = json.loads(initialization_values)
        

        # Experiment ID is optional. This is used to get a specific experiment for the agent
        experiment_id = request.GET.get('experiment_id', "")
        Backend.info(f"Fetching VoiceAgent with id: {agent_id} and voice_id: {voice_id}")

        if agent_id is None and agent_template_id:
            try:
                agent_template = AgentTemplate.objects.get(id=agent_template_id)

                if agent_template is not None:
                    agent_id = agent_template.live_version.id
                else:
                    Backend.error(f"Unable to find agent template with agent_template_id: {agent_template_id}")

            except AgentTemplate.DoesNotExist:
                return JsonResponse({'error': 'Agent template not found'}, status=404)


        #check if its a public agent or not
        try:
            agent = Agent.objects.get(id=agent_id)
        except Agent.DoesNotExist:
            return JsonResponse({'error': 'Agent not found'}, status=404)
        
        success, error_message, user_metadata = validate_authorization(request.headers.get('Authorization'), agent.agent_template.org_id)
        
        #check if agent is public or not and handle it accordingly
        if not agent.is_public:
            #validate the api key or access token 
            if not success:
                return JsonResponse({'error': error_message}, status=401)
            
        

        roomId = str(uuid.uuid4())
        roomName = f"room_{roomId}"
        serverUrl = get_secret("LIVEKIT_URL")
        participantName = f"user_{roomId}"
        end_user_id = None

        # send user_id as well if its a webcall and the user is authorised 
        if success and user_metadata:
            end_user_id = user_metadata.user_id

        metadata = {
            'agent_id': agent_id,
            'agent_template_id': agent_template_id,
            'voice_id': voice_id,
            'experiment_id': experiment_id,
            'initialization_values': initialization_values,
            'end_user_id': end_user_id
        }

        # Include customer_e164 only when provided
        if customer_e164:
            metadata['customer_e164'] = customer_e164

        participantToken = create_participant_token(participantName, roomName, metadata)
        
        
        Backend.info("Successfully created participant token")
        return JsonResponse({
            'roomId': roomId,
            'roomName': roomName,
            'serverUrl': serverUrl,
            'participantName': participantName,
            'participantToken': participantToken,
            'initializationSchema': agent.initialization_schema,
        }, safe=False)

    except Exception as e:
        Backend.error(f"Error in get_room_id: {str(e)}")
        return JsonResponse({'error': str(e)}, status=500) 
    

@api_view(['POST'])
@permission_classes([require_service_auth({'agents'})])
def get_ticket_status(request):
    try:
        data = json.loads(request.body)
        call_id = data.get('call_id')
        org_id = data.get('org_id')
        ticket_medium = data.get('ticket_medium', TicketMedium.VOICE)
        
        if not all([call_id, org_id, ticket_medium]):
            return JsonResponse({'error': 'Missing required fields'}, status=400)
        
        call_data: dict = elastic_client.get_ticket(call_id, org_id, ticket_medium)
        
        if not call_data:
            return JsonResponse({'error': 'Session not found'}, status=404)
        
        transcript = call_data.get('messages', None)
        status = call_data.get('status', None)

        #return the outbound trunk id
        return JsonResponse({'transcript': transcript, 'status': status}, status=200)
        
    except Exception as e:
        Backend.error(f"Error in getting ticket status: {str(e)}")
        return JsonResponse({'error': str(e)}, status=500)


@api_view(['GET'])
@permission_classes([auth.IsUserAuthenticated])
def get_stt_language_support(request):
    """Return STT provider support by language for frontend.

    Returns a list of all languages with their supported STT providers.
    If a language has no entry in LANGUAGE_STT_SUPPORT, all providers are supported (null).
    """
    _, error_response = resolve_and_enforce_team(request)
    if error_response:
        return error_response

    languages_data = []
    for lang in Language:
        providers = LANGUAGE_STT_SUPPORT.get(lang)
        languages_data.append({
            "code": lang.value,
            "supported_stt_providers": [p.value for p in providers] if providers else None,
        })

    return JsonResponse({"languages": languages_data})

