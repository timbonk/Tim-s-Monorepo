import json
import traceback

import requests
from accounts.models import OrgConfig
from accounts.permissions import HasValidTeamAccess, require_service_auth
from auth.utils import auth, get_user_org_info
from django.db import transaction
from django.db.models import F
from django.http import JsonResponse
from logger import Backend
from rest_framework.decorators import api_view, permission_classes
from twilio.rest import Client
from twilio.rest.messaging.v2 import ChannelsSenderList
from shared.utils.vault import get_secret

from agents.livekit_utils import (
    create_sip_trunks_for_agent,
    delete_sip_trunks_for_agent,
)
from agents.models import Agent, AgentTemplate, MobileNumbers, get_utc_now
from agents.types import AgentType, PhoneNumberProvider


def _get_twilio_client_for_org(org_id: str) -> Client:
    """Return a Twilio REST Client for the given org.

    Prefers the org's subaccount credentials when present, otherwise
    falls back to the parent/global credentials.
    """
    org_config = OrgConfig.objects.get(org_id=org_id)
    twcfg = (org_config.twilio_config or {}) if org_config.twilio_config else {}
    sub_sid = twcfg.get('subaccount_sid')
    auth_token_secret_name = twcfg.get('auth_token_secret_name')

    if sub_sid and auth_token_secret_name:
        auth_token = get_secret(auth_token_secret_name)
        return Client(sub_sid, auth_token)

    account_sid = get_secret("TWILIO_ACCOUNT_SID")
    auth_token = get_secret("TWILIO_AUTH_TOKEN")
    return Client(account_sid, auth_token)


@api_view(['GET'])
@permission_classes([auth.IsUserAuthenticated])
def get_available_mobile_numbers(request):
    #get the available mobile numbers
    try:    
        user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        country_code: str = request.GET.get('country_code', 'US')
        provider: str = request.GET.get('provider', PhoneNumberProvider.TWILIO)

        if provider.lower() == PhoneNumberProvider.TWILIO:
            org_id = user_info['org_id']
            client = _get_twilio_client_for_org(org_id)
            Backend.info(f"Getting available Twilio numbers for org: {user_info['org_id']}")

            all_available_numbers = []

            if country_code in ['CA', 'US']:
                # Local numbers are tied to a location. Return numbers for Canada and US
                # US & Canadian numbers are all provisioned as local which is why we cannot use the .mobile endpoint.
                all_available_numbers.extend(client.available_phone_numbers(country_code).local.list(
                    limit=10,
                    sms_enabled=True,
                    voice_enabled=True
                ))

            # Mobile are tied to a carrier, not a location. This call will fail for Canada and US since numbers are local in those countries.
            # Twilio does not support local numbers for the UK so we must use the .mobile endpoint.
            # Mobile numbers might not match the country code, but usually do.
            if country_code not in ['CA', 'US']:
                all_available_numbers.extend(client.available_phone_numbers(country_code).mobile.list(
                    limit=10,
                    sms_enabled=True,
                    voice_enabled=True,
                ))

            if not all_available_numbers:
                return JsonResponse({'error': 'No available Twilio numbers found'}, status=404)
            Backend.info(f"Available Twilio numbers: {all_available_numbers}")
            return JsonResponse({'numbers': [number.phone_number for number in all_available_numbers]}, safe=False)
        
        elif provider.lower() == PhoneNumberProvider.TELNYX:
            telnyx_api_key = get_secret("TELNYX_API_KEY")
            import telnyx
            telnyx.api_key = telnyx_api_key
            Backend.info(f"Getting available Telnyx numbers for org: {user_info['org_id']}")

            search_params = {
                'country_code': country_code,
                'features': ['voice', 'hd_voice'],
                'limit': 10,
                'phone_number_type': 'local'  # This ensures no toll-free numbers
            }

            Backend.info(f"Telnyx search parameters: {search_params}")
            available_numbers = telnyx.AvailablePhoneNumber.list(filter=search_params)

            if not available_numbers or not hasattr(available_numbers, 'data') or len(available_numbers.data) == 0:
                return JsonResponse({'error': 'No available Telnyx numbers found'}, status=400)
            
            # Extract the phone numbers from the response
            phone_numbers = [number.phone_number for number in available_numbers.data]
            Backend.info(f"Found {len(phone_numbers)} Telnyx numbers")
            
            return JsonResponse({'numbers': phone_numbers}, safe=False)
        
        else:
            return JsonResponse({'error': f'Unsupported provider: {provider}'}, status=400)

    except Exception as e:
        Backend.error(f"Error in get_available_mobile_numbers: {str(e)}")
        return JsonResponse({'error': str(e)}, status=500)


@api_view(['DELETE'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def delete_mobile_number(request):
    try:
        user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if not user_info:
            Backend.error("Error user not found")
            return JsonResponse({"error": "User not found"}, status=401)

        if not user_info.get('is_write_access', False):
            # Intentionally masking the error in response
            Backend.error("Invalid role")
            return JsonResponse({"error": "Invalid"}, status=400)

        data = request.data if hasattr(request, 'data') else json.loads(request.body or '{}')

        # Enforce team scoping via AgentTemplate.team (MobileNumbers stores agent_template_id as string)
        resolved_team = getattr(request, 'resolved_team', None)
        if resolved_team:
            allowed_tpl_ids = AgentTemplate.objects.filter(
                org_id=user_info['org_id'],
                team_id=str(resolved_team.id)
            ).values_list('id', flat=True)
            mobile_number = MobileNumbers.objects.get(
                id=data['id'],
                org_id=user_info['org_id'],
                agent_template_id__in=list(allowed_tpl_ids),
            )
        else:
            mobile_number = MobileNumbers.objects.get(id=data['id'], org_id=user_info['org_id'])
        provider = data.get('provider', PhoneNumberProvider.TWILIO)

        if provider.lower() == PhoneNumberProvider.TWILIO:
            org_id = user_info['org_id']
            client = _get_twilio_client_for_org(org_id)
            
            # Delete WhatsApp sender if it exists
            if mobile_number.whatsapp_sender_sid:
                try:
                    client.messaging.v2.channels_senders(mobile_number.whatsapp_sender_sid).delete()
                except Exception as e:
                    Backend.error(f"Error deleting WhatsApp sender: {str(e)}")

            # Check if Twilio incoming phone number exists before deleting
            incoming_numbers = client.incoming_phone_numbers.list(phone_number=mobile_number.number)
            if incoming_numbers:
                incoming_numbers[0].delete()
        elif provider.lower() == PhoneNumberProvider.TELNYX:
            telnyx_api_key = get_secret("TELNYX_API_KEY")
            import telnyx
            telnyx.api_key = telnyx_api_key
            
            # First get the phone number ID from the number
            phone_numbers = telnyx.PhoneNumber.list(
                filter = {
                    'phone_number': mobile_number.number
                }
            )
            if phone_numbers and len(phone_numbers.data) > 0:
                phone_number_obj = phone_numbers.data[0]
                # Make direct API call to delete the number - their python sdk sucks
                headers = {
                    'Accept': 'application/json',
                    'Authorization': f'Bearer {telnyx_api_key}'
                }
                response = requests.delete(
                    f'https://api.telnyx.com/v2/phone_numbers/{phone_number_obj["id"]}',
                    headers=headers
                )
                if response.status_code not in [200, 202, 204]:
                    Backend.error(f"Failed to delete Telnyx number. Status code: {response.status_code}, Response: {response.text}")
                    return JsonResponse({'error': f'Failed to delete Telnyx number: {response.text}'}, status=400)
            else:
                Backend.error(f"Could not find Telnyx phone number: {mobile_number.number}")
                return JsonResponse({'error': f'Could not find Telnyx phone number: {mobile_number.number}'}, status=404)
        else:
            return JsonResponse({'error': f'Unsupported provider: {provider}'}, status=400)

        mobile_number.active = False
        mobile_number.save()

        #delete the sip trunks
        delete_sip_trunks_for_agent(mobile_number.inbound_trunk_sid, mobile_number.outbound_trunk_sid)

        return JsonResponse({'success': True}, safe=False)
    except Exception as e:
        Backend.error(f"Error in delete_mobile_number: {str(e)}")
        return JsonResponse({'error': str(e)}, safe=False)


@api_view(['GET'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def get_mobile_numbers(request):
    try:
        user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        org_id = user_info['org_id']
        # Build base queryset and apply optional team scoping via AgentTemplate.team
        Backend.info(f"Getting mobile numbers for org: {org_id}")

        resolved_team = getattr(request, 'resolved_team', None)
        if resolved_team:
            template_ids = AgentTemplate.objects.filter(
                org_id=org_id,
                team_id=str(resolved_team.id),
                is_internal=False,
            ).values_list('id', flat=True)
            mobile_numbers = MobileNumbers.objects.filter(
                org_id=org_id, active=True, agent_template_id__in=list(template_ids)
            ).order_by('agent_name')
        else:
            # Exclude internal templates even when team scoping is not provided
            template_ids = AgentTemplate.objects.filter(
                org_id=org_id,
                is_internal=False,
            ).values_list('id', flat=True)
            mobile_numbers = MobileNumbers.objects.filter(
                org_id=org_id, active=True, agent_template_id__in=list(template_ids)
            ).order_by('agent_name')

        final_data = []
        for mobile_number in mobile_numbers:
            try:
                agent_template = AgentTemplate.objects.get(id=mobile_number.agent_template_id)
                agent_name = agent_template.name

                pinned_agent_id = mobile_number.agent_id or None
                resolved_agent = None

                if pinned_agent_id:
                    try:
                        resolved_agent = Agent.objects.get(id=pinned_agent_id)
                    except Agent.DoesNotExist:
                        pinned_agent_id = None
                
                if resolved_agent is None:
                    resolved_agent = agent_template.live_version
                
                agent_id = resolved_agent.id if resolved_agent else ""
                agent_version = resolved_agent.version if resolved_agent else None

            except AgentTemplate.DoesNotExist:
                agent_name = "Unknown"
                agent_version = None
                agent_id = ""
                pinned_agent_id = None

            final_data.append({
                'id': mobile_number.id,
                'number': mobile_number.number,
                # agent_id used by UI for navigation – prefer pinned id if exists, else live
                'agent_id': agent_id,
                'agent_version_id': pinned_agent_id,
                'agent_name': agent_name,
                'agent_version': agent_version, 
                'provider': mobile_number.provider,
                'default_initialization_values': mobile_number.default_initialization_values,
                'description': mobile_number.description,
                'whatsapp_sender_sid': mobile_number.whatsapp_sender_sid or None,
                'whatsapp_sender_status': mobile_number.whatsapp_sender_status or None,
            })
        
        # Sort by agent_name and then version
        final_data.sort(key=lambda x: (x['agent_name'] or '', x['agent_version'] or 0))
        
        return JsonResponse(final_data, safe=False)
    except Exception as e:
        Backend.error(f"Error in get_mobile_numbers: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({'error': str(e)}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def create_mobile_number(request):
    user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if not user_info:
        Backend.error("Error user not found")
        return JsonResponse({"error": "User not found"}, status=401)

    if not user_info.get('is_write_access', False):
        # Intentionally masking the error in response
        Backend.error("Invalid role")
        return JsonResponse({"error": "Invalid"}, status=400)
    
    data = request.data if hasattr(request, 'data') else json.loads(request.body or '{}')
    agent_template_id = data.get('agent_template_id')
    agent_id_from_request = data.get('agent_id')

    provider = data.get('provider', PhoneNumberProvider.TWILIO)
    country_code = data.get('country_code', 'US')
    description = data.get('description', '')

    print(f"Creating mobile number: {data}")

    # Optional defaults payload (must be a JSON object if provided)
    default_init_values = data.get('default_initialization_values')
    if default_init_values is None:
        default_init_values = {}
    if not isinstance(default_init_values, dict):
        return JsonResponse({'error': 'default_initialization_values must be an object'}, status=400)

    #validate the agent id / template and enforce team scoping
    try:
        resolved_team = getattr(request, 'resolved_team', None)
        if agent_id_from_request:
            agent_filters = { 'id': agent_id_from_request, 'agent_template__org_id': user_info['org_id'], 'agent_template__is_internal': False }
            if resolved_team:
                agent_filters['agent_template__team_id'] = str(resolved_team.id)
            agent: Agent = Agent.objects.get(**agent_filters)
            agent_template: AgentTemplate = agent.agent_template
        else:
            tpl_filters = { 'id': agent_template_id, 'org_id': user_info['org_id'], 'is_internal': False }
            if resolved_team:
                tpl_filters['team_id'] = str(resolved_team.id)
            agent_template: AgentTemplate = AgentTemplate.objects.get(**tpl_filters)
            agent: Agent = agent_template.live_version

        if not agent:
            raise Exception("No live agent found for mobile number")
        
        # Allow VOICE and MULTI_MODAL templates to receive phone numbers
        if agent_template.agent_type not in [AgentType.VOICE.value, AgentType.MULTI_MODAL.value]:
            return JsonResponse({'error': 'Agent is not eligible for phone numbers'}, status=400)
    except Agent.DoesNotExist:  
        return JsonResponse({'error': 'Agent not found'}, status=404)
    except AgentTemplate.DoesNotExist:
        return JsonResponse({'error': 'Agent template not found'}, status=404)

    try:
        org_id = user_info['org_id']
        org_config = OrgConfig.objects.get(org_id=org_id)
        using_subaccount = False  # Track if actually using subaccount (for migrated_to_subaccount flag)
        if provider.lower() == PhoneNumberProvider.TWILIO:
            # Twilio credentials per org with fallback
            twcfg = (org_config.twilio_config or {}) if org_config.twilio_config else {}
            sub_sid = twcfg.get('subaccount_sid')
            auth_token_secret_name = twcfg.get('auth_token_secret_name')
            messaging_service_sid = twcfg.get('messaging_service_sid')
            trunk_sid = twcfg.get('sip_trunk_sid')
            if sub_sid and auth_token_secret_name and trunk_sid:
                auth_token = get_secret(auth_token_secret_name)
                client = Client(sub_sid, auth_token)
                using_subaccount = True
            else:
                account_sid = get_secret("TWILIO_ACCOUNT_SID")
                auth_token = get_secret("TWILIO_AUTH_TOKEN")
                client = Client(account_sid, auth_token)
                trunk_sid = get_secret("TWILIO_LIVEKIT_TRUNK_SID")
                messaging_service_sid = get_secret("TWILIO_MESSAGING_SERVICE_SID")

            # Purchase the phone number
            selected_phone_number = data['number']
            if country_code == 'GB':
                # Currently we don't support subaccount buying UK numbers yet
                if sub_sid:
                    raise Exception("Currently we don't support subaccount buying UK numbers yet")
                incoming_phone_number = client.incoming_phone_numbers.create(
                    phone_number=selected_phone_number,
                    trunk_sid=trunk_sid,
                    bundle_sid=get_secret("TWILIO_UK_BUNDLE_ID"),
                    address_sid=get_secret("TWILIO_UK_ADDRESS_ID")
                )
                phone_number = incoming_phone_number.phone_number
            else:
                incoming_phone_number = client.incoming_phone_numbers.create(
                    phone_number=selected_phone_number,
                    trunk_sid=trunk_sid
                )
                phone_number = incoming_phone_number.phone_number

            # Register number with messaging service (which should be connected to your campaign)
            try:
                if not messaging_service_sid:
                    raise Exception("Messaging Service SID missing")
                messaging_service = client.messaging.services(messaging_service_sid)
                phone_number_service = messaging_service.phone_numbers.create(
                    phone_number_sid=incoming_phone_number.sid
                )
                print('Registered number with messaging service:', phone_number_service.sid)
            except Exception as e:
                print(f"Error registering number with messaging service: {e}")
                pass # for now dont throw error when unable to register number with messaging service

        elif provider.lower() == PhoneNumberProvider.TELNYX:
            telnyx_api_key = get_secret("TELNYX_API_KEY")
            import telnyx
            telnyx.api_key = telnyx_api_key

            # Create number order with connection_id already set
            number_order = telnyx.NumberOrder.create(
                phone_numbers=[{
                    "phone_number": data['number']
                }],
                connection_id=get_secret("TELNYX_SIP_CONNECTION_ID")
            )

            # Check if order was successful
            if number_order and len(number_order.phone_numbers) > 0:
                phone_number = data['number']
                Backend.info(f"Successfully ordered number: {phone_number}")
                # Note: HD voice will be enabled manually in the Telnyx UI
            else:
                raise Exception("Failed to order phone number from Telnyx")

        else:
            return JsonResponse({'error': f'Unsupported provider: {provider}'}, status=400)

        #create the sip trunks
        inbound_trunk_sid, outbound_trunk_sid = create_sip_trunks_for_agent(agent.id, org_config, phone_number, provider)

        # Save the mobile number to the database
        # If created under a Twilio subaccount, mark as migrated
        mobile_number = MobileNumbers.objects.create(
            number=phone_number,
            agent_id=agent.id if agent_id_from_request else None,
            agent_template_id=agent.agent_template.id,
            org_id=org_id,
            agent_name=agent.agent_template.name,
            inbound_trunk_sid=inbound_trunk_sid,
            outbound_trunk_sid=outbound_trunk_sid,
            active=True,
            provider=provider,  # Store the provider enum value directly
            default_initialization_values=default_init_values,
            description=description,
            migrated_to_subaccount=using_subaccount,
        )

        return JsonResponse({
            'id': mobile_number.id,
            'number': mobile_number.number,
            'agent_id': mobile_number.agent_id,
            'agent_template_id': mobile_number.agent_template_id,
            'agent_name': mobile_number.agent_name,
            'provider': mobile_number.provider,  # Include provider in response
            'default_initialization_values': mobile_number.default_initialization_values,
            'description': mobile_number.description,
        }, safe=False)

    except Exception as e:
        Backend.error(f"Error in create_mobile_number: {str(e)}")
        return JsonResponse({'error': str(e)}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def update_mobile_number(request):
    user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if not user_info:
        Backend.error("Error user not found")
        return JsonResponse({"error": "User not found"}, status=401)

    if not user_info.get('is_write_access', False):
        # Intentionally masking the error in response
        Backend.error("Invalid role")
        return JsonResponse({"error": "Invalid"}, status=400)

    data = request.data if hasattr(request, 'data') else json.loads(request.body or '{}')

    agent_template_id = data.get('agent_template_id')
    mobile_number_id = data.get('id')
    agent_id = data.get('agent_id')
    org_id = user_info['org_id']
    description = data.get('description')

    # Optional defaults payload for update (must be a JSON object if provided)
    default_init_values = data.get('default_initialization_values')
    if default_init_values is not None and not isinstance(default_init_values, dict):
        return JsonResponse({'error': 'default_initialization_values must be an object'}, status=400)

    if not all([mobile_number_id, agent_template_id or agent_id]):
        return JsonResponse({'error': 'mobile_number_id is required. One of agent_template_id or agent_id is required.'}, status=400)

    try:
        resolved_team = getattr(request, 'resolved_team', None)
        # Verify mobile number exists and belongs to user's org (and team when present)
        if resolved_team:
            allowed_tpl_ids = AgentTemplate.objects.filter(
                org_id=org_id,
                team_id=str(resolved_team.id),
                is_internal=False,
            ).values_list('id', flat=True)
            mobile_number = MobileNumbers.objects.get(
                id=mobile_number_id,
                org_id=org_id,
                active=True,
                agent_template_id__in=list(allowed_tpl_ids),
            )
        else:
            mobile_number = MobileNumbers.objects.get(id=mobile_number_id, org_id=org_id, active=True)

        # If agent_id is provided, assign phone number to specific agent
        if agent_id:
            agent_filters = { 'id': agent_id, 'agent_template__org_id': org_id, 'agent_template__is_internal': False }
            if resolved_team:
                agent_filters['agent_template__team_id'] = str(resolved_team.id)
            agent = Agent.objects.get(**agent_filters)
            agent_template = agent.agent_template

        # Otherwise, assign phone number to the agent template's live version
        else:
            tpl_filters = { 'id': agent_template_id, 'org_id': org_id, 'is_internal': False }
            if resolved_team:
                tpl_filters['team_id'] = str(resolved_team.id)
            agent_template = AgentTemplate.objects.get(**tpl_filters)
            agent = agent_template.live_version

        if not agent:
            raise Exception("No live agent found for mobile number")
        
        # Allow VOICE and MULTI_MODAL templates to receive phone numbers
        if agent_template.agent_type not in [AgentType.VOICE.value, AgentType.MULTI_MODAL.value]:
            return JsonResponse({'error': 'Agent is not eligible for phone numbers'}, status=400)

        # Only set the agent_id it should be used instead of the agent template
        if agent_id:
            mobile_number.agent_id = agent.id
        else:
            mobile_number.agent_id = None
        # Update the mobile number with new agent info
        mobile_number.agent_name = agent_template.name
        mobile_number.agent_template_id = agent_template.id
        if default_init_values is not None:
            mobile_number.default_initialization_values = default_init_values
        if description is not None:
            mobile_number.description = description
        mobile_number.save()

        return JsonResponse({
            'id': mobile_number.id,
            'number': mobile_number.number,
            'agent_id': mobile_number.agent_id,
            'agent_name': mobile_number.agent_name,
            'provider': mobile_number.provider,
            'default_initialization_values': mobile_number.default_initialization_values,
            'description': mobile_number.description,
        })

    except MobileNumbers.DoesNotExist:
        return JsonResponse({'error': 'Mobile number not found'}, status=404)
    except Agent.DoesNotExist:
        return JsonResponse({'error': 'Agent not found'}, status=404)
    except AgentTemplate.DoesNotExist:
        return JsonResponse({'error': 'Agent template not found'}, status=404)
    except Exception as e:
        Backend.error(f"Error in update_mobile_number: {str(e)}")
        return JsonResponse({'error': str(e)}, status=500) 


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def create_whatsapp_sender(request):
    """Register a WhatsApp sender using Twilio Senders API.
    
    This endpoint is called after user completes Meta Embedded Signup.
    It registers the WhatsApp phone number with Twilio using the org's
    subaccount credentials.
    
    Required fields in request body:
    - waba_id: WhatsApp Business Account ID from Meta
    - phone_number: Phone number in E.164 format
    - profile_name: Display name for WhatsApp Business Profile
    
    Optional fields:
    - phone_number_id: Phone Number ID from Meta (optional)
    - agent_template_id: ID of agent template to link
    """
    user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if not user_info:
        Backend.error("create_whatsapp_sender: User not found")
        return JsonResponse({"error": "User not found"}, status=401)

    if not user_info.get('is_write_access', False):
        Backend.error("create_whatsapp_sender: Invalid role for user")
        return JsonResponse({"error": "Insufficient permissions"}, status=403)
    
    data = request.data if hasattr(request, 'data') else json.loads(request.body or '{}')
    
    # Extract and validate required fields
    waba_id = data.get('waba_id')
    phone_number = data.get('phone_number')
    profile_name = data.get('profile_name')
    agent_template_id = data.get('agent_template_id')
    
    if not all([waba_id, phone_number, profile_name]):
        return JsonResponse({
            'error': 'Missing required fields: waba_id, phone_number, profile_name'
        }, status=400)
    
    org_id = user_info['org_id']
    
    try:
        # Get organization's Twilio configuration
        org_config = OrgConfig.objects.get(org_id=org_id)
        twcfg = (org_config.twilio_config or {}) if org_config.twilio_config else {}
        
        # Check if Twilio subaccount exists; if not, create it
        sub_sid = twcfg.get('subaccount_sid')
        auth_token_secret_name = twcfg.get('auth_token_secret_name')
        
        if not sub_sid or not auth_token_secret_name:
            Backend.error(f"create_whatsapp_sender: This organization does not have a Twilio subaccount. Please provision one for this organization.")
            return JsonResponse({
                'error': 'The organization setup is not complete. Please contact support.'
            }, status=400)
        
        # Validate agent template BEFORE calling Twilio API to avoid orphaned senders
        agent = None
        agent_template = None
        resolved_team = getattr(request, 'resolved_team', None)
        
        if agent_template_id:
            tpl_filters = {
                'id': agent_template_id,
                'org_id': org_id,
                'is_internal': False
            }
            if resolved_team:
                tpl_filters['team_id'] = str(resolved_team.id)
            
            try:
                agent_template = AgentTemplate.objects.get(**tpl_filters)
                # WhatsApp senders require a live agent version
                agent = agent_template.live_version
                
                if not agent:
                    Backend.error(
                        f"create_whatsapp_sender: Agent template {agent_template_id} "
                        f"has no live version - WhatsApp requires a live agent"
                    )
                    return JsonResponse({
                        'error': 'WhatsApp senders can only be assigned to live agents. Please publish your agent first.'
                    }, status=400)
            except AgentTemplate.DoesNotExist:
                Backend.warning(
                    f"create_whatsapp_sender: Agent template {agent_template_id} not found"
                )
                return JsonResponse({
                    'error': 'Agent template not found'
                }, status=404)
        
        # Construct webhook URL (agents service should be accessible)
        agents_base_url = get_secret('AGENTS_BACKEND_URL')
        callback_url = f"{agents_base_url}/v1/external/twilio/inbound"
        
        # Prepare Twilio Senders API request
        # Reference: https://www.twilio.com/docs/whatsapp/isv/tech-provider-program/integration-guide
        sender_request = ChannelsSenderList.MessagingV2ChannelsSenderRequestsCreate({
            "sender_id": f"whatsapp:{phone_number}",
            "configuration": ChannelsSenderList.MessagingV2ChannelsSenderConfiguration({
                "waba_id": waba_id
            }),
            "profile": ChannelsSenderList.MessagingV2ChannelsSenderProfile({
                "name": profile_name
            }),
            "webhook": ChannelsSenderList.MessagingV2ChannelsSenderWebhook({
                "callback_method": "POST",
                "callback_url": callback_url
            })
        })
        client = _get_twilio_client_for_org(org_id)

        sender = client.messaging.v2.channels_senders.create(
            messaging_v2_channels_sender_requests_create=sender_request
        )

        # Create or update MobileNumbers record
        # Use update_or_create to handle case where number already exists
        defaults = {
            'whatsapp_sender_sid': sender.sid,
            'whatsapp_sender_status': sender.status,
            'active': True,
            'provider': PhoneNumberProvider.TWILIO,
        }
        
        # Only update agent fields if agent_template_id was provided
        # This preserves existing agent assignment when registering for WhatsApp
        if agent_template_id:
            defaults['agent_id'] = agent.id if agent else None
            defaults['agent_template_id'] = agent_template_id
            defaults['agent_name'] = agent_template.name if agent_template else ''
        
        mobile_number, created = MobileNumbers.objects.update_or_create(
            number=phone_number,
            org_id=org_id,
            defaults=defaults
        )
        
        return JsonResponse({
            'id': mobile_number.id,
            'number': mobile_number.number,
            'whatsapp_sender_sid': mobile_number.whatsapp_sender_sid,
            'whatsapp_sender_status': mobile_number.whatsapp_sender_status,
            'agent_template_id': mobile_number.agent_template_id,
            'agent_name': mobile_number.agent_name,
            'provider': mobile_number.provider,
        })
    except Exception as e:
        Backend.error(
            f"create_whatsapp_sender: Unexpected error: {str(e)}\n{traceback.format_exc()}"
        )
        return JsonResponse({'error': 'Internal server error'}, status=500)


@api_view(['GET'])
@permission_classes([auth.IsUserAuthenticated])
def get_whatsapp_sender_status(request):
    """Get the status of a WhatsApp sender and update it in the database.
    
    Query params:
    - sender_sid: The WhatsApp sender SID to check
    """
    user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
    if not user_info:
        return JsonResponse({"error": "User not found"}, status=401)
    
    sender_sid = request.GET.get('sender_sid')
    if not sender_sid:
        return JsonResponse({'error': 'sender_sid is required'}, status=400)
    
    org_id = user_info['org_id']
    
    try:
        # Get org's Twilio config
        org_config = OrgConfig.objects.get(org_id=org_id)
        twcfg = org_config.twilio_config or {}
        sub_sid = twcfg.get('subaccount_sid')
        auth_token_secret_name = twcfg.get('auth_token_secret_name')
        
        if not sub_sid or not auth_token_secret_name:
            return JsonResponse({'error': 'This organization does not have a Twilio subaccount. Please provision one for this organization.'}, status=400)
        
        auth_token = get_secret(auth_token_secret_name)
        if not auth_token:
            return JsonResponse({'error': 'Failed to retrieve Twilio credentials'}, status=500)
        
        # Call Twilio Senders API to get status
        client = _get_twilio_client_for_org(org_id)
        sender = client.messaging.v2.channels_senders(sender_sid).fetch()
        
        # Determine if registration actually failed (OFFLINE with reasons)
        failed = sender.status == 'OFFLINE' and bool(sender.offline_reasons)
        
        if failed:
            Backend.error(
                f"WhatsApp sender {sender_sid} registration failed. "
                f"Reasons: {sender.offline_reasons}"
            )
        
        # Update status in database
        MobileNumbers.objects.filter(
            whatsapp_sender_sid=sender_sid,
            org_id=org_id
        ).update(whatsapp_sender_status=sender.status)
        
        return JsonResponse({
            'status': sender.status,
            'failed': failed,
        })
    except Exception as e:
        Backend.error(f"get_whatsapp_sender_status: Error: {str(e)}")
        return JsonResponse({'error': 'Internal server error'}, status=500)

    
@api_view(['POST'])
@permission_classes([require_service_auth({'agents'})])
def get_outbound_trunk_id(request):
    try:
        #fetch the phone number
        data = json.loads(request.body)
        from_number = data.get('from_number')
        org_id = data.get('org_id')

        #find the mobile number row 
        mobile_number = MobileNumbers.objects.get(number=from_number, org_id=org_id, active=True)

        #return the outbound trunk id
        return JsonResponse({'outbound_trunk_sid': mobile_number.outbound_trunk_sid}, status=200)
    
    except MobileNumbers.DoesNotExist:
        return JsonResponse({'error': 'Mobile number not found'}, status=404)
    except Exception as e:
        Backend.error(f"Error in get_outbound_trunk_id: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({'error': str(e)}, status=500)

@api_view(['POST'])
@permission_classes([require_service_auth({'agents'})])
def get_rolling_mobile_number(request):
    """Return a list of active mobile numbers for the org with the rolling number first.

    Expected JSON body:
        {
            "org_id": "<org id>",
        }
    
    Returns:
        A list of mobile number objects, with the round-robin selected number in first position.
        The remaining numbers are ordered by the same rolling priority so the second item
        is the next rolling candidate if the first fails.
    """
    try:
        # ------------------------------------------------------------------
        # Validate payload
        # ------------------------------------------------------------------
        data = json.loads(request.body or '{}')
        org_id = data.get('org_id')
        agent_id = data.get('agent_id')
        agent_template_id = data.get('agent_template_id')
        if not org_id:
            return JsonResponse({'error': 'org_id is required'}, status=400)
        
        # Require agent targeting - org-level rolling numbers not supported
        if not agent_id and not agent_template_id:
            return JsonResponse({'error': 'agent_id or agent_template_id is required'}, status=400)

        # Validate mutually exclusive agent targeting
        if agent_id and agent_template_id:
            return JsonResponse({'error': 'Provide either agent_id or agent_template_id, not both'}, status=400)

        # ------------------------------------------------------------------
        # Build queryset
        # ------------------------------------------------------------------
        qs = MobileNumbers.objects.filter(org_id=org_id, active=True)
        if agent_id:
            qs = qs.filter(agent_id=agent_id)
        elif agent_template_id:
            qs = qs.filter(agent_template_id=agent_template_id)

        # ------------------------------------------------------------------
        # Concurrency-safe round-robin selection for the first number
        # ------------------------------------------------------------------
        rolling_number = None
        with transaction.atomic():
            mobile_number: MobileNumbers = (
                qs.select_for_update(skip_locked=True)
                .order_by('last_assigned_at', 'assignment_counter', 'id')
                .first()
            )

            if not mobile_number:
                return JsonResponse({'error': 'No mobile numbers available'}, status=404)

            # Update bookkeeping so the next caller gets the next number.
            mobile_number.last_assigned_at = get_utc_now()
            mobile_number.assignment_counter = F('assignment_counter') + 1
            mobile_number.save(update_fields=['last_assigned_at', 'assignment_counter'])
            rolling_number = mobile_number

        # ------------------------------------------------------------------
        # Get remaining active numbers ordered by rolling priority (next candidates first)
        # ------------------------------------------------------------------
        remaining_numbers = list(
            qs.exclude(id=rolling_number.id)
              .order_by('last_assigned_at', 'assignment_counter', 'id')
              .values('id', 'number')
        )
        
        # Build result list with rolling number first
        result = []
        
        # Add the rolling number first
        result.append({
            'id': rolling_number.id,
            'number': rolling_number.number,
        })
        
        # Add remaining numbers in deterministic round-robin order
        result.extend(remaining_numbers)

        return JsonResponse({
            'numbers': result
        }, status=200)

    except Exception as e:
        Backend.error(
            f"Error in get_rolling_mobile_number: {str(e)}, traceback: {traceback.format_exc()}"
        )
        return JsonResponse({'error': str(e)}, status=500)


@api_view(['POST'])
@permission_classes([require_service_auth({'agents'})])
def get_twilio_config(request):
    """Internal endpoint for Agents to fetch per-org Twilio config with fallback.

    Request JSON: { "org_id": "..." } OR { "phone_number": "..." }

    Response: {
        "account_sid": str,
        "auth_token_secret_name": str,  # secret name to fetch
        "messaging_service_sid": str,
        "whatsapp_session_window_hours": int,
        "org_id": str  # Included when resolved via phone_number
    }
    """
    try:
        data = json.loads(request.body or '{}')
        org_id = data.get('org_id')
        phone_number = data.get('phone_number')

        # Resolve org_id from phone_number if org_id not provided
        if not org_id and phone_number:
            mobile_numbers = MobileNumbers.objects.filter(
                number=phone_number,
                active=True,
                provider=PhoneNumberProvider.TWILIO
            )
            
            count = mobile_numbers.count()
            if count == 0:
                Backend.warning(f"No active Twilio MobileNumbers found for phone_number={phone_number}")
                return JsonResponse({
                    'error': f'No active Twilio phone number found for {phone_number}'
                }, status=404)
            
            # Get org_id from the first matching MobileNumber
            mobile_number = mobile_numbers.first()
            org_id = mobile_number.org_id
            Backend.info(
                f"Resolved org_id={org_id} from phone_number={phone_number} via MobileNumbers"
            )
        
        if not org_id:
            return JsonResponse({
                'error': 'Either org_id or phone_number must be provided'
            }, status=400)

        org_config = OrgConfig.objects.filter(org_id=org_id).first()
        twcfg = (org_config.twilio_config or {}) if (org_config and org_config.twilio_config) else {}

        sub_sid = twcfg.get('subaccount_sid')
        auth_token_secret_name = twcfg.get('auth_token_secret_name')
        messaging_service_sid = twcfg.get('messaging_service_sid')

        response_data = {}
        
        if sub_sid and auth_token_secret_name and messaging_service_sid:
            response_data = {
                'account_sid': sub_sid,
                'auth_token_secret_name': auth_token_secret_name,
                'messaging_service_sid': messaging_service_sid,
                'whatsapp_session_window_hours': twcfg.get('whatsapp_session_window_hours', 24),
            }
        else:
            # Fallback to parent/global
            response_data = {
                'account_sid': get_secret('TWILIO_ACCOUNT_SID'),
                'auth_token_secret_name': 'TWILIO_AUTH_TOKEN',
                'messaging_service_sid': get_secret('TWILIO_MESSAGING_SERVICE_SID'),
                'whatsapp_session_window_hours': twcfg.get('whatsapp_session_window_hours', 24),
            }
        
        # Include org_id in response when resolved via phone_number
        if phone_number and not data.get('org_id'):
            response_data['org_id'] = org_id
        
        return JsonResponse(response_data)

    except Exception as e:
        Backend.error(
            f"Error in get_twilio_config: {str(e)}, traceback: {traceback.format_exc()}"
        )
        return JsonResponse({'error': str(e)}, status=500)
