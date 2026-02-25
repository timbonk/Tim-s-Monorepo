import time
import traceback
from typing import Optional
import elasticsearch
from rest_framework.decorators import api_view, permission_classes
from analytics.prompts import LANGUAGE_TRANSLATION_PROMPT
from auth.utils import auth, validate_authorization
from django.http import JsonResponse
from dotenv import load_dotenv
import os
import json
import logging
from datetime import datetime, timezone, timedelta
from dateutil.parser import parse
from shared.utils.vault import get_secret
from logger import Backend, fatal_alert_decorator
from services.tickets_service import tickets_service
from services.types import TicketFilter, GetTicketsResponse, PaginationInfo, ChatTicket, AggregationItem, GetVoiceTicketsResponse, VoiceTicket, TimeRange, GetChatTicketAttributesResponse, GetVoiceTicketAttributesResponse, GetEmailTicketsResponse, GetEmailTicketAttributesResponse, EmailTicket, TicketMedium
import boto3
from shared.utils.s3_client import S3Client
from utils.time_utils import adjust_time_range_for_elastic
from rest_framework import status
from .constants import GIGAML_ORG_IDS
from analytics.constants import GIGAML_ORG_IDS, INTENTS_DRILLDOWN_VIEW_NAME
from auth.types import AuthRole
import litellm
from analytics.models import DashboardView, DashboardChart, TicketSet, TicketItem, validate_chart_filters
from django.core.exceptions import ValidationError
from analytics.serializers import TicketSetSerializer
from analytics.types import ChartFilter, DashboardChartType, FilterField, TimeRange, DashboardViewResponse
from services.charts_service import charts_service
from analytics.services.dashboard_service import (
    create_default_dashboard_views,
    create_intents_drilldown_view,
    get_dashboard_insights_preview_payload,
)
from analytics.explain_reasoning_constants import (
    EXPLANATION_MODEL,
    EXPLANATION_TEMPERATURE,
    EXPLANATION_PROMPT_TEMPLATE,
    EXPLAIN_REASONING_RESPONSE_SCHEMA,
)
from constants import VOICE_RESPONSE_SEPARATOR
from agents.models import Agent
from agents.models.shared_policies import AgentSharedPolicyAttachment
from agents.types.base_types import BlockNote
from concurrent.futures import ThreadPoolExecutor, as_completed
from django.forms.models import model_to_dict
from services.preview_charts_service import PreviewChart, PreviewChartFilter, InMemoryFilterManager
from accounts.permissions import HasValidTeamAccess, require_service_auth
from accounts.models import OrgConfig
from shared.utils.time_utils import get_current_timestamp_ms

logger = logging.getLogger(__name__)

load_dotenv(override=True)

STAGING_GIGAML_ORG_ID = '1c996ee8-581c-4b20-acf7-d4204dffa2f0'

aws_region = os.getenv('AWS_DEFAULT_REGION')

def get_user_org_info(user):
    """
    Retrieves the organization name, organization ID, and user ID from the user object.

    Args:
        user: The propelauth user object.

    Returns:
        dict: A dictionary containing 'org_name', 'org_id', and 'user_id'.
    """
    orgs = user.get_orgs()
    if orgs:
        org_info = {
            'org_name': orgs[0].org_name,  # Assuming org_name is an attribute
            'org_id': orgs[0].org_id,      # Assuming org_id is an attribute
            'user_id': user.user_id        # Assuming user_id is an attribute
        }
        return org_info
    else:
        return {'error': 'User is not in any organization'}

# Signals feature has been removed from the Django service. Previous endpoints
# (CRUD, analytics, and callbacks) are no longer available.

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def get_chat_tickets(request):
    try:
        user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if 'error' in user_info:
            return JsonResponse({"error": user_info['error']}, status=404)

        org_id: str = user_info['org_id']
        data: dict = json.loads(request.body)
        filter: dict = data.get('filter')
        customer_org_id: str = filter.get('customer_org_id')

        if org_id in GIGAML_ORG_IDS and customer_org_id:
            org_id = customer_org_id

        # Respect resolved team if provided
        team = getattr(request, 'resolved_team', None)
        if team and not filter.get('team_id'):
            filter['team_id'] = str(team.id)

        # Get main tickets
        filter_params = TicketFilter(**filter)
        tickets_response: GetTicketsResponse = tickets_service.get_chat_tickets(
            org_id=org_id,
            filter_params=filter_params
        )

        # Get additional tickets if needed
        if filter_params.additional_conversation_ids:
            try:
                # Create a minimal filter with just conversation_ids
                additional_filter = TicketFilter(
                    ticket_medium=filter_params.ticket_medium,
                    conversation_ids=filter_params.additional_conversation_ids
                )
                
                # Get additional tickets
                additional_response = tickets_service.get_chat_tickets(
                    org_id=org_id,
                    filter_params=additional_filter
                )
                tickets_response.additional_tickets = additional_response.tickets
            except Exception as e:
                Backend.error(f"Error fetching additional tickets: {str(e)}, traceback: {traceback.format_exc()}")

        tickets: list[ChatTicket] = tickets_response.tickets
        pagination: PaginationInfo = tickets_response.pagination
        return JsonResponse({
            'tickets': [ticket.model_dump() for ticket in tickets],
            'additional_tickets': [ticket.model_dump() for ticket in tickets_response.additional_tickets] if tickets_response.additional_tickets else None,
            'pagination': pagination.model_dump()
        }, status=200)

    except Exception as e:
        Backend.error(f"Error fetching chat tickets: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({'error': 'An error occurred while fetching chat tickets'}, status=500)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def get_chat_ticket_attributes(request):
    try:
        user_info = get_user_org_info(request.propelauth_user)
        if 'error' in user_info:
            return JsonResponse({"error": user_info['error']}, status=404)

        org_id: str = user_info['org_id']

        team = getattr(request, 'resolved_team', None)
        tickets_response: GetChatTicketAttributesResponse = tickets_service.get_chat_ticket_attributes(
            org_id=org_id,
            team_id=str(team.id) if team else None,
        )

        return JsonResponse(tickets_response.model_dump(), status=200)

    except Exception as e:
        Backend.error(f"Error fetching chat ticket attributes: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({'error': 'An error occurred while fetching chat ticket attributes'}, status=500)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def get_voice_ticket_attributes(request):
    try:
        user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if 'error' in user_info:
            return JsonResponse({"error": user_info['error']}, status=404)

        org_id: str = user_info['org_id']
        # org_id = "da5f987a-59ad-42b6-95bd-483c80256ff4"

        team = getattr(request, 'resolved_team', None)
        tickets_response: GetVoiceTicketAttributesResponse = tickets_service.get_voice_ticket_attributes(
            org_id=org_id,
            team_id=str(team.id) if team else None,
        )

        return JsonResponse(tickets_response.model_dump(), status=200)

    except Exception as e:
        Backend.error(f"Error fetching voice ticket attributes: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({'error': 'An error occurred while fetching voice ticket attributes'}, status=500)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def get_voice_tickets(request):
    try:
        user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if 'error' in user_info:
            return JsonResponse({"error": user_info['error']}, status=404)
        
        data: dict = request.data

        org_id: str = user_info['org_id']
        filter: dict = data.get('filter')
        customer_org_id: str = filter.get('customer_org_id')

        if org_id in GIGAML_ORG_IDS and customer_org_id:
            org_id = customer_org_id

        # org_id = "da5f987a-59ad-42b6-95bd-483c80256ff4"
        team = getattr(request, 'resolved_team', None)
        if team and not filter.get('team_id'):
            filter['team_id'] = str(team.id)

        filter_params=TicketFilter(**filter)
        tickets_response: GetVoiceTicketsResponse = tickets_service.get_voice_tickets(
            org_id=org_id,
            filter_params=filter_params
        )

        if filter_params.additional_conversation_ids:
            try:
                # Create a minimal filter with just conversation_ids
                additional_filter = TicketFilter(
                    ticket_medium=filter_params.ticket_medium,
                    conversation_ids=filter_params.additional_conversation_ids
                )
                
                # Get additional tickets
                additional_response = tickets_service.get_voice_tickets(
                    org_id=org_id,
                    filter_params=additional_filter
                )
                tickets_response.additional_tickets = additional_response.tickets
            except Exception as e:
                Backend.error(f"Error fetching additional tickets: {str(e)}, traceback: {traceback.format_exc()}")

        tickets: list[VoiceTicket] = tickets_response.tickets
        pagination: PaginationInfo = tickets_response.pagination
        
        return JsonResponse({
            'tickets': [ticket.model_dump() for ticket in tickets],
            'additional_tickets': [ticket.model_dump() for ticket in tickets_response.additional_tickets] if tickets_response.additional_tickets else None,
            'pagination': pagination.model_dump()
        }, status=200)

    except Exception as e:
        Backend.error(f"Error fetching voice tickets: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({'error': 'An error occurred while fetching voice tickets'}, status=500)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def get_ticket_types(request):
    try:
        user_info = get_user_org_info(request.propelauth_user)
        if 'error' in user_info:
            return JsonResponse({"error": user_info['error']}, status=404)

        org_id: str = user_info['org_id']

        data: dict = json.loads(request.body)
        time_range_before_adjust: Optional[TimeRange] = TimeRange(**data.get('time_range')) if data.get('time_range') else None
        time_range = adjust_time_range_for_elastic(time_range_before_adjust)
        ticket_medium = data.get('ticket_medium')

        ticket_types: list[AggregationItem] = tickets_service.get_ticket_types(org_id, ticket_medium, time_range)
        return JsonResponse([item.model_dump() for item in ticket_types], status=200, safe=False)
    except elasticsearch.exceptions.NotFoundError as e:
        Backend.error(f"Error fetching ticket types: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse([], status=200, safe=False)
    except Exception as e:
        Backend.error(f"Error fetching ticket types: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({'error': 'An error occurred while fetching ticket types'}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def get_email_ticket_attributes(request):

    try:
        user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if 'error' in user_info:
            return JsonResponse({"error": user_info['error']}, status=404)
        
        org_id: str = user_info['org_id']

        team = getattr(request, 'resolved_team', None)
        tickets_response: GetEmailTicketAttributesResponse = tickets_service.get_email_ticket_attributes(
            org_id=org_id,
            team_id=str(team.id) if team else None,
        )

        return JsonResponse(tickets_response.model_dump(), status=200)

    except Exception as e:
        Backend.error(f"Error fetching email ticket attributes: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({'error': 'An error occurred while fetching email ticket attributes'}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def get_email_tickets(request):
    try:
        user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if 'error' in user_info:
            return JsonResponse({"error": user_info['error']}, status=404)
        
        org_id: str = user_info['org_id']
        data: dict = json.loads(request.body)
        filter: dict = data.get('filter')  # Changed from 'ticket_filter' to 'filter' to match chat tickets
        customer_org_id: str = filter.get('customer_org_id')

        if org_id in GIGAML_ORG_IDS and customer_org_id:
            org_id = customer_org_id

        # Respect resolved team if provided
        team = getattr(request, 'resolved_team', None)
        if team and not filter.get('team_id'):
            filter['team_id'] = str(team.id)

        # Get main tickets
        filter_params = TicketFilter(**filter)
        tickets_response: GetEmailTicketsResponse = tickets_service.get_email_tickets(
            org_id=org_id,
            filter_params=filter_params
        )

        # Get additional tickets if needed
        if filter_params.additional_conversation_ids:
            try:
                # Create a minimal filter with just conversation_ids
                additional_filter = TicketFilter(
                    ticket_medium=filter_params.ticket_medium,
                    conversation_ids=filter_params.additional_conversation_ids
                )
                
                # Get additional tickets
                additional_response = tickets_service.get_email_tickets(
                    org_id=org_id,
                    filter_params=additional_filter
                )
                tickets_response.additional_tickets = additional_response.tickets
            except Exception as e:
                Backend.error(f"Error fetching additional tickets: {str(e)}, traceback: {traceback.format_exc()}")

        tickets: list[EmailTicket] = tickets_response.tickets
        pagination: PaginationInfo = tickets_response.pagination

        return JsonResponse({
            'tickets': [ticket.model_dump() for ticket in tickets],
            'additional_tickets': [ticket.model_dump() for ticket in tickets_response.additional_tickets] if tickets_response.additional_tickets else None,
            'pagination': pagination.model_dump()
        }, status=200)

    except Exception as e:
        Backend.error(f"Error fetching email tickets: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({'error': 'An error occurred while fetching email tickets'}, status=500)
    
@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def get_voice_recording_presigned_url(request):
    try:
        user_info = get_user_org_info(request.propelauth_user)
        if 'error' in user_info:
            return JsonResponse({"error": user_info['error']}, status=404)

        data: dict = json.loads(request.body)

        org_id: str = data.get('org_id', '')
        if org_id != user_info['org_id']:
            Backend.error(f"Invalid org_id provided for user {user_info['user_id']} and recording_url {data.get('recording_url', '')}")
            return JsonResponse({"error": "Invalid request"}, status=404)

        bucket_name = get_secret('CALL_RECORDING_BUCKET_NAME')
        object_url: str = data.get('recording_url', '')

        s3_client = S3Client(bucket_name=bucket_name)
        presigned_url = s3_client.get_presigned_url_sync(object_url)

        return JsonResponse({'presigned_url': presigned_url}, status=200)

    except Exception as e:
        Backend.error(f"Error fetching presigned url: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({'error': 'An error occurred while fetching the presigned url'}, status=500)

    
@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def get_dashboard_view_with_data(request) -> DashboardViewResponse:
    """Get a dashboard view by org_id and view_id with data for each chart"""
    try:
        # Start timing for entire request
        total_start_time = time.perf_counter()

        # Get user organization info (use cached from DRF if present)
        user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if 'error' in user_info:
            return JsonResponse({"error": user_info['error']}, status=404)

        org_id = user_info['org_id']
        request_data = json.loads(request.body)
        Backend.info(f"--> Request data is: {request_data}")

        filter_params = request_data.get('filter')
        if not filter_params:
            Backend.error("No filter provided")
            return JsonResponse({"error": "No filter provided"}, status=status.HTTP_400_BAD_REQUEST)
        
        ticket_medium = filter_params.get('ticket_medium')
        if not ticket_medium:
            Backend.error("No ticket medium provided")
            return JsonResponse({"error": "No ticket medium provided"}, status=status.HTTP_400_BAD_REQUEST)

        # Extract optional experiment_ids and agent_version from request
        experiment_ids = filter_params.get('experiment_ids')
        agent_versions = filter_params.get('agent_versions')

        # Check if we have at least 2 agent versions for comparison
        has_comparison = agent_versions and len(agent_versions) >= 2

        # Warn if more than 2 versions provided (only first 2 will be used)
        if agent_versions and len(agent_versions) > 2:
            Backend.warning(f"More than 2 agent versions provided ({len(agent_versions)}). Only comparing first 2: {agent_versions[:2]}")

        # Extract optional selected_agent_template_id from request_data
        selected_agent_template_id = filter_params.get('selected_agent_template_id')

        # Resolve team from explicit field only
        resolved_team = getattr(request, 'resolved_team', None)

        # Get view_id from request if provided
        view_id = request_data.get('view_id')
        view = None

        # If view_id is provided, try to get that specific view (team-scoped if available)
        if view_id:
            filters = {
                'org_id': org_id,
                'ticket_medium': ticket_medium,
                'id': view_id,
                'team_id': resolved_team.id if resolved_team else None,
            }
            view = DashboardView.objects.filter(**filters).first()

        # If no view found, create default view(s) scoped to the resolved team when present,
        # otherwise fall back to org's default team (legacy)
        if not view:
            Backend.info(
                f"No dashboard view found for org_id={org_id}, ticket_medium={ticket_medium}, "
                f"team_id={getattr(resolved_team, 'id', None)}. Creating defaults."
            )
            views = create_default_dashboard_views(org_id, ticket_medium, team=resolved_team)
            
            # Get the appropriate view based on ticket medium
            if ticket_medium == TicketMedium.VOICE.value:
                view = views['voice_view']
            elif ticket_medium == TicketMedium.CHAT.value:
                view = views['chat_view']
            elif ticket_medium == TicketMedium.EMAIL.value:
                view = views['email_view']
            else:
                Backend.error(f"Invalid ticket medium: {ticket_medium}")
                return JsonResponse({"error": "Invalid ticket medium"}, status=400)

            # Use the newly created view's ID
            view_id = view.id

        # Extract team_id from the dashboard view itself
        dashboard_team_id = view.team_id if view.team_id else None

        # Get all charts for this view
        start_time = time.perf_counter()
        charts = view.charts.all().prefetch_related('chart_filters')
        charts_list = list(charts)  # Force query execution
        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
        Backend.info(f"Fetched {len(charts_list)} charts with prefetch_related in {duration_ms}ms (org_id={org_id}, view_id={view.id})")
        

        # Helper function to process a single chart
        def process_chart(chart):
            chart_start_time = time.perf_counter()
            try:
                # Combine base filter_params with chart-specific filters
                combined_filters = filter_params.copy()

                # Add experiment_ids and agent_version from request if provided
                if experiment_ids is not None:
                    combined_filters['experiment_ids'] = experiment_ids
                if agent_versions is not None:
                    combined_filters['agent_versions'] = agent_versions

                # Apply view-level chart_filters if they exist
                if view.chart_filters:
                    for view_filter in view.chart_filters:
                        field = view_filter.get('field')
                        values = view_filter.get('values', [])

                        if field == FilterField.AGENT_TEMPLATE.value and values:
                            # Union with existing agent_template_ids (additive filtering)
                            existing_template_ids = combined_filters.get('agent_template_ids', [])
                            combined_filters['agent_template_ids'] = list(set(existing_template_ids) | set(values))
                        # Add support for other filter fields as needed in the future

                # Add chart-specific filters if they exist
                chart_filters = chart.chart_filters.all()
                
                if chart_filters:
                    for chart_filter in chart_filters:
                        field = chart_filter.field
                        values = chart_filter.values or []
                        
                        # Skip empty chart filter values so we don't override global filters
                        if len(values) == 0 and field != FilterField.DURATION_SECONDS.value:
                            continue

                        # Handle different filter fields
                        if field == FilterField.STATUS.value:
                            combined_filters['status'] = values
                        elif field == FilterField.AGENT_TEMPLATE.value:
                            # Union with existing agent_template_ids (additive filtering)
                            existing = combined_filters.get('agent_template_ids', [])
                            combined_filters['agent_template_ids'] = list(set(existing) | set(values))
                        elif field == FilterField.AGENT.value:
                            combined_filters['agent_ids'] = values
                        elif field == FilterField.TAG.value:
                            combined_filters['tags'] = values
                        elif field == FilterField.TICKET_TYPE.value:
                            combined_filters['ticket_types'] = values
                        elif field == FilterField.SENTIMENT.value:
                            combined_filters['sentiments'] = values
                        elif field == FilterField.DURATION_SECONDS.value:
                            if len(values) >= 2:
                                combined_filters['duration_range'] = {
                                    'min': values[0],
                                    'max': values[1]
                                }
                        elif field == FilterField.HEALTH_STATUS.value:
                            # Handle health status filter
                            combined_filters['health_status'] = values
                        elif field == FilterField.API_NAME.value:
                            combined_filters['api_names'] = values
                        elif field == FilterField.API_STATUS.value:
                            combined_filters['api_statuses'] = values
                        elif field == FilterField.API_DURATION_BUCKETS.value:
                            combined_filters['api_duration_buckets'] = values
                        elif field == FilterField.REPEAT_SESSION.value:
                            combined_filters['repeat_sessions'] = values
                        elif field == FilterField.IS_AMAZON_CONNECT.value:
                            combined_filters['amazon_connects'] = values
                        elif field == FilterField.CALL_MEDIUM.value:
                            combined_filters['call_mediums'] = values
                        elif field == FilterField.RESOLUTION_STATUS.value:
                            combined_filters['resolution_statuses'] = values
                        elif field == FilterField.INTENT.value:
                            combined_filters['intents'] = values
                        elif field == FilterField.LANGUAGE.value:
                            combined_filters['languages'] = values
                        elif field == FilterField.SMS_SUCCESS.value:
                            combined_filters['sms_success'] = values
                
                # Add selected_agent_template_id if provided - union with existing filters
                if selected_agent_template_id is not None:
                    existing_template_ids = combined_filters.get('agent_template_ids', [])
                    # Union: add selected agent to existing filters
                    combined_filters['agent_template_ids'] = list(set(existing_template_ids) | {selected_agent_template_id})

                # Helper function to get chart data with specific agent version
                def get_chart_data_with_agent_version(agent_version_list=None):
                    filters_copy = combined_filters.copy()
                    if agent_version_list is not None:
                        filters_copy['agent_versions'] = agent_version_list

                    ticket_filter = ChartFilter(**filters_copy)

                    # Convert time_range to TimeRange object and adjust for Elasticsearch
                    if ticket_filter.time_range:
                        time_range_before_adjust = ticket_filter.time_range
                        time_range_obj = adjust_time_range_for_elastic(time_range_before_adjust)
                        ticket_filter.time_range.start_time = time_range_obj.start_time
                        ticket_filter.time_range.end_time = time_range_obj.end_time

                    # Get chart data based on chart type and ticket medium
                    if chart.chart_type == DashboardChartType.SYSTEM_HEALTH:
                        return charts_service.get_health_status_chart_tickets(
                            org_id=org_id,
                            chart=chart,
                            filter_params=ticket_filter,
                            team_id=dashboard_team_id
                        )
                    else:
                        if ticket_medium == TicketMedium.CHAT:
                            return charts_service.get_chat_chart_tickets(
                                org_id=org_id,
                                chart=chart,
                                filter_params=ticket_filter,
                                team_id=dashboard_team_id
                            )
                        elif ticket_medium == TicketMedium.VOICE:
                            return charts_service.get_voice_chart_tickets(
                                org_id=org_id,
                                chart=chart,
                                filter_params=ticket_filter,
                                team_id=dashboard_team_id
                            )
                        elif ticket_medium == TicketMedium.EMAIL:
                            return charts_service.get_email_chart_tickets(
                                org_id=org_id,
                                chart=chart,
                                filter_params=ticket_filter,
                                team_id=dashboard_team_id
                            )

                # Get main chart data (using first agent version if comparison mode)
                main_agent_versions = [agent_versions[0]] if has_comparison else agent_versions
                chart_response = get_chart_data_with_agent_version(main_agent_versions)

                # Add comparison data if we have 2 agent versions
                if has_comparison and chart_response:
                    try:
                        # Get comparison data using second agent version
                        comparison_chart_response = get_chart_data_with_agent_version([agent_versions[1]])
                        # Only include the 'data' object from the comparison response
                        comparison_data = comparison_chart_response.get('data') if comparison_chart_response else None
                        chart_response['comparison_data'] = [comparison_data] if comparison_data else []

                        # Combine metrics from main and comparison into a single array
                        if comparison_data and comparison_data.get('metrics'):
                            main_metrics = chart_response.get('data', {}).get('metrics', [])
                            comparison_metrics = comparison_data.get('metrics', [])
                            # Combine both metric arrays into the main response
                            chart_response['data']['metrics'] = main_metrics + comparison_metrics
                    except Exception as e:
                        Backend.error(f"Error getting comparison data for chart {chart.id}: {str(e)}, traceback: {traceback.format_exc()}")
                        chart_response['comparison_data'] = []
                else:
                    # Add empty comparison_data array if no comparison
                    if chart_response:
                        chart_response['comparison_data'] = []

                # Log chart processing time
                chart_duration_ms = round((time.perf_counter() - chart_start_time) * 1000, 2)
                Backend.info(f"Processed chart {chart.id} ({chart.chart_type}) in {chart_duration_ms}ms (org_id={org_id}, has_comparison={has_comparison})")

                return chart_response
            except Exception as e:
                chart_duration_ms = round((time.perf_counter() - chart_start_time) * 1000, 2)
                Backend.error(f"Error processing chart {chart.id} after {chart_duration_ms}ms: {str(e)}, traceback: {traceback.format_exc()}")
                return None

        # Process charts in parallel
        parallel_start_time = time.perf_counter()
        charts_data = []
        with ThreadPoolExecutor(max_workers=5) as executor:
            # Submit all chart processing tasks with their original index
            future_to_index = {executor.submit(process_chart, chart): index for index, chart in enumerate(charts_list)}

            # Collect results with their original index
            chart_results = []
            for future in as_completed(future_to_index):
                index = future_to_index[future]
                try:
                    chart_response = future.result()
                    if chart_response:
                        chart_results.append((index, chart_response))
                except Exception as exc:
                    Backend.error(f"Chart at index {index} processing failed: {exc}")
                    # Continue processing other charts

            # Sort results by original index and extract chart responses to preserve order
            chart_results.sort(key=lambda x: x[0])
            charts_data = [chart_response for _, chart_response in chart_results]

        parallel_duration_ms = round((time.perf_counter() - parallel_start_time) * 1000, 2)
        Backend.info(f"Parallel chart processing completed in {parallel_duration_ms}ms (org_id={org_id}, charts_count={len(charts_list)}, successful={len(charts_data)})")

        # Log total request time
        total_duration_ms = round((time.perf_counter() - total_start_time) * 1000, 2)
        Backend.info(f"get_dashboard_view_with_data completed in {total_duration_ms}ms (org_id={org_id}, view_id={view_id}, charts={len(charts_list)})")

        return JsonResponse({
            'id': view_id,
            'name': view.name,
            'updated_at': view.updated_at,
            'charts': charts_data,
            'charts_format': [{
                'id': chart.id,
                **model_to_dict(chart),
                'filters': [model_to_dict(filter) for filter in chart.chart_filters.all().order_by('id')]
            } for chart in charts_list]
        }, status=200)

    except Exception as e:
        Backend.error(f"Error getting dashboard view: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=500)
    
@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def update_dashboard_view_layout(request):
    """Update the dashboard view layout for an org"""
    try:
        # Get user organization info
        user_info = get_user_org_info(request.propelauth_user)
        if 'error' in user_info:
            return JsonResponse({"error": user_info['error']}, status=404)
        
        org_id = user_info['org_id']   
        request_data = json.loads(request.body)

        view_id = request_data.get('view_id')
        if not view_id:
            Backend.error("No view ID")
            return JsonResponse({"error": "No view ID provided"}, status=status.HTTP_400_BAD_REQUEST)

        layout = request_data.get('layout')
        if not layout:
            Backend.error("No layout provided")
            return JsonResponse({"error": "No layout provided"}, status=status.HTTP_400_BAD_REQUEST)

        # Get the dashboard view
        view = DashboardView.objects.filter(
            org_id=org_id,
            id=view_id
        ).first()

        if not view:
            Backend.error(f"Dashboard view {view_id} not found for org_id {org_id}")
            return JsonResponse({"error": "View not found"}, status=404)

        # Get the layout for small screens (sm)
        sm_layout = layout.get('sm', [])
        
        # Update each chart's position and dimensions
        for chart_layout in sm_layout:
            chart_id = chart_layout.get('i')
            if not chart_id:
                continue
                
            try:
                chart = view.charts.get(id=chart_id)
                chart.position_x = chart_layout.get('x', chart.position_x)
                chart.position_y = chart_layout.get('y', chart.position_y)
                chart.width = chart_layout.get('w', chart.width)
                chart.height = chart_layout.get('h', chart.height)
                chart.save()
            except DashboardChart.DoesNotExist:
                Backend.warning(f"Chart {chart_id} not found in view {view_id}")
                continue

        # Update the view's updated_at timestamp
        view.save()

        return JsonResponse({
            'message': 'Layout updated successfully',
            'view_id': view_id
        }, status=200)

    except Exception as e:
        Backend.error(f"Error updating dashboard layout: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=500)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def update_dashboard_view(request):
    """Update the dashboard view name and/or chart filters for an org"""
    try:
        user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if 'error' in user_info:
            return JsonResponse({"error": user_info['error']}, status=404)

        org_id = user_info['org_id']
        request_data = json.loads(request.body) if request.body else {}

        view_id = request_data.get('view_id')
        if not view_id:
            return JsonResponse({"error": "No view ID provided"}, status=status.HTTP_400_BAD_REQUEST)

        new_name = request_data.get('name')
        if not new_name or not isinstance(new_name, str):
            return JsonResponse({"error": "Name must be a non-empty string"}, status=status.HTTP_400_BAD_REQUEST)

        trimmed_name = new_name.strip()
        if not trimmed_name or len(trimmed_name) > 255:
            return JsonResponse({"error": "Name must be non-empty and max 255 characters"}, status=status.HTTP_400_BAD_REQUEST)

        # Get the dashboard view scoped to team when available
        resolved_team = getattr(request, 'resolved_team', None)
        filters = {
            'org_id': org_id,
            'id': view_id,
        }
        if resolved_team:
            filters['team_id'] = resolved_team.id
        view = DashboardView.objects.filter(**filters).first()

        if not view:
            Backend.error(f"Dashboard view {view_id} not found for org_id {org_id}")
            return JsonResponse({"error": "View not found"}, status=404)

        # Prevent renaming to reserved name
        if trimmed_name == INTENTS_DRILLDOWN_VIEW_NAME:
            return JsonResponse({"error": "This view name is reserved and cannot be used."}, status=400)

        # Update the view name using trimmed name
        view.name = trimmed_name

        chart_filters = request_data.get('chart_filters')
        if chart_filters is not None:
            try:
                validate_chart_filters(chart_filters)
            except ValidationError as e:
                return JsonResponse({"error": str(e)}, status=400)
            view.chart_filters = chart_filters

        view.save()

        return JsonResponse({
            'message': 'View name updated successfully',
            'view_id': view_id,
            'name': view.name
        }, status=200)

    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)
    except Exception as e:
        Backend.error(f"Error updating dashboard view name: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=500)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def create_dashboard_view(request):
    """Create a new dashboard view with optional agent scoping"""
    try:
        user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if 'error' in user_info:
            return JsonResponse({"error": user_info['error']}, status=404)

        org_id = user_info['org_id']
        request_data = json.loads(request.body) if request.body else {}

        name = request_data.get('name')
        if not name or not isinstance(name, str):
            return JsonResponse({"error": "Dashboard view name is required"}, status=400)
        name = name.strip()
        if not name or len(name) > 255:
            return JsonResponse({"error": "Invalid name (must be non-empty and max 255 chars)"}, status=400)

        ticket_medium = request_data.get('ticket_medium', TicketMedium.VOICE.value)
        if ticket_medium not in [TicketMedium.VOICE.value, TicketMedium.CHAT.value, TicketMedium.EMAIL.value]:
            return JsonResponse({"error": "Invalid ticket medium"}, status=400)

        # Optional team scoping
        resolved_team = getattr(request, 'resolved_team', None)
        if resolved_team is None:
            # Fallback to default team if not specified
            from accounts.services import TeamService
            resolved_team = TeamService.get_default_team(org_id)

        chart_filters = request_data.get('chart_filters', [])
        try:
            validate_chart_filters(chart_filters)
        except ValidationError as e:
            return JsonResponse({"error": str(e)}, status=400)

        # Check for duplicate names in the same org and team
        existing = DashboardView.objects.filter(
            org_id=org_id,
            name=name,
            ticket_medium=ticket_medium,
            team=resolved_team,
            is_public=True
        ).first()

        if existing:
            return JsonResponse({"error": f"A dashboard view with name '{name}' already exists"}, status=400)

        # Create the dashboard view
        dashboard_view = DashboardView.objects.create(
            name=name,
            org_id=org_id,
            ticket_medium=ticket_medium,
            team=resolved_team,
            is_public=True,
            chart_filters=chart_filters
        )

        # Return the created view
        return JsonResponse({
            'id': dashboard_view.id,
            'name': dashboard_view.name,
            'ticket_medium': dashboard_view.ticket_medium,
            'team_id': dashboard_view.team.id if dashboard_view.team else None,
            'chart_filters': dashboard_view.chart_filters,
            'created_at': dashboard_view.created_at.isoformat()
        }, status=201)

    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)
    except Exception as e:
        Backend.error(f"Error creating dashboard view: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": "Failed to create dashboard view"}, status=500)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def translate_text(request):
    """
    Endpoint to translate text using gpt-4.1-nano.
    Makes parallel calls for each message containing text content.
    """
    try:
        data = json.loads(request.body)
        messages = data.get('messages')
        if not messages:
            return JsonResponse({"error": "Messages array is required"}, status=400)

        # Collect messages that need translation
        translation_tasks = []
        
        for msg_idx, message in enumerate(messages):
            if 'content' in message and isinstance(message['content'], list):
                for content_idx, content_item in enumerate(message['content']):
                    if (content_item.get('type') == 'text' and 
                        'text' in content_item and 
                        content_item['text'].strip()):
                        translation_tasks.append({
                            'msg_idx': msg_idx,
                            'content_idx': content_idx,
                            'text': content_item['text']
                        })

        if not translation_tasks:
            return JsonResponse({"messages": messages}, status=200)

        # Function to translate a single text
        def translate_single_text(text):
            response = litellm.completion(
                model="gpt-4.1-nano",
                messages=[
                    {"role": "system", "content": LANGUAGE_TRANSLATION_PROMPT},
                    {"role": "user", "content": text}
                ],
                max_tokens=1000,
                temperature=0.0,
            )
            return response['choices'][0]['message']['content'].strip()

        # Make parallel API calls
        with ThreadPoolExecutor(max_workers=10) as executor:
            # Submit all translation tasks
            future_to_task = {
                executor.submit(translate_single_text, task['text']): task 
                for task in translation_tasks
            }
            
            # Process completed translations
            for future in as_completed(future_to_task):
                task = future_to_task[future]
                try:
                    translated_text = future.result()
                    # Update the original message with translated text
                    messages[task['msg_idx']]['content'][task['content_idx']]['text'] = translated_text
                except Exception as exc:
                    Backend.error(f"Translation failed for task {task}: {exc}")
                    # Keep original text if translation fails
                    pass

        return JsonResponse({"messages": messages}, status=200)
    except Exception as e:
        Backend.error(f"Error translating messages: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": "An error occurred while translating messages"}, status=500)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def get_available_chart_fields_and_data(request):
    """
    Get available chart fields and data configuration for voice charts.
    Returns configuration for both graph and stat chart types.
    """
    try:
        # Get user organization info (use cached from DRF if present)
        user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if 'error' in user_info:
            return JsonResponse({"error": user_info['error']}, status=404)

        org_id = user_info['org_id']

        # Get resolved team from permission (enforces team access)
        resolved_team = getattr(request, 'resolved_team', None)
        team_id = resolved_team.id if resolved_team else None

        # TODO integrate ticket_medium (already being sent from the FE)
        response = charts_service.get_available_chart_fields_and_data(org_id=org_id, team_id=team_id)
        return JsonResponse(response.model_dump(), status=200)

    except Exception as e:
        Backend.error(f"Error getting chart fields and data: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=500)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def create_or_update_dashboard_chart(request):
    """
    Create a new chart or update an existing one.
    
    Request body:
    {
        "view_id": "view_id",
        "chart_id": "chart_id",  # Optional, for updates
        "title": "Chart Title",
        "chart_type": "bar",  # One of DashboardChartType values
        "position": {
            "x": 0,
            "y": 0,
            "w": 6,
            "h": 5
        },
        "is_show_legend": true,
        "is_show_prior_period": false,
        "metric_types": ["total", "average"],  # Optional
        "optional": {"percentile": "p95"},  # Optional, generic config field
        "filters": [  # Optional
            {
                "field": "status",
                "values": ["closed", "resolved"]
            }
        ]
    }
    """
    try:
        data = json.loads(request.body)
        view_id = data.get('view_id')
        chart_id = data.get('chart_id')
        title = data.get('title')
        chart_type = data.get('chart_type')
        position = data.get('position', {})
        is_show_legend = data.get('is_show_legend')
        is_show_prior_period = data.get('is_show_prior_period')
        metric_types = data.get('metric_types')
        optional = data.get('optional')  # Generic optional config
        filters = data.get('filters')

        if not all([view_id, title, chart_type, position]):
            Backend.error("Missing required fields")
            return JsonResponse({"error": "view_id, title, chart_type, and position are required"}, status=400)
        
        position_x = position.get('x')
        position_y = position.get('y')
        width = position.get('w')
        height = position.get('h')

        if any(x is None for x in [position_x, position_y, width, height]):
            Backend.error(f"Missing required positions, position_x: {position_x}, position_y: {position_y}, width: {width}, height: {height}")
            return JsonResponse({"error": "chart positions are required"}, status=400)

        user_info = get_user_org_info(request.propelauth_user)
        if 'error' in user_info:
            Backend.error(f"Error getting user info: {user_info['error']}")
            return JsonResponse({"error": user_info['error']}, status=404)

        chart = charts_service.create_or_update_chart(
            org_id=user_info['org_id'],
            view_id=view_id,
            chart_id=chart_id,
            title=title,
            chart_type=chart_type,
            position_x=position_x,
            position_y=position_y,
            width=width,
            height=height,
            is_show_legend=is_show_legend,
            is_show_prior_period=is_show_prior_period,
            metric_types=metric_types,
            optional=optional,
            filters=filters
        )
        return JsonResponse(chart, status=200)

    except json.JSONDecodeError:
        Backend.error("Invalid JSON")
        return JsonResponse({"error": "Invalid JSON"}, status=400)
    except Exception as e:
        Backend.error(f"Error creating/updating chart: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=400)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def delete_dashboard_chart(request):
    """
    Delete a chart by ID.
    
    Request body:
    {
        "chart_id": "chart_id"
    }
    """
    try:
        data = json.loads(request.body)
        chart_id = data.get('chart_id')

        if not chart_id:
            Backend.error("Chart ID is required")
            return JsonResponse({"error": "chart_id is required"}, status=400)

        user_info = get_user_org_info(request.propelauth_user)
        if 'error' in user_info:
            Backend.error(f"Error getting user info: {user_info['error']}")
            return JsonResponse({"error": user_info['error']}, status=404)

        charts_service.delete_chart(
            org_id=user_info['org_id'],
            chart_id=chart_id
        )
        return JsonResponse({"message": "Chart deleted successfully"}, status=200)

    except json.JSONDecodeError:
        Backend.error("Invalid JSON")
        return JsonResponse({"error": "Invalid JSON"}, status=400)
    except Exception as e:
        Backend.error(f"Error deleting chart: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=400)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def get_dashboard_chart_preview(request):
    """
    Get a preview of a chart based on the provided configuration.
    
    Request body:
    {
        "ticket_medium": "voice",
        "title": "Chart Title",
        "chart_type": "bar",  # One of DashboardChartType values
        "position": {
            "x": 0,
            "y": 0,
            "w": 6,
            "h": 5
        },
        "is_show_legend": true,
        "is_show_prior_period": false,
        "metric_types": ["total", "average"],  # Optional
        "filters": [  # Optional
            {
                "field": "status",
                "values": ["closed", "resolved"]
            }
        ]
    }
    """
    try:
        data = json.loads(request.body)
        
        # Extract filter params (same structure as main dashboard)
        filter_params = data.get('filter')
        if not filter_params:
            Backend.error("No filter provided")
            return JsonResponse({"error": "No filter provided"}, status=400)
        
        ticket_medium = filter_params.get('ticket_medium')
        if not ticket_medium:
            Backend.error("No ticket medium provided")
            return JsonResponse({"error": "No ticket medium provided"}, status=400)
        
        title = data.get('title')
        chart_type = data.get('chart_type')
        position = data.get('position', {})
        is_show_legend = data.get('is_show_legend')
        is_show_prior_period = data.get('is_show_prior_period')
        metric_types = data.get('metric_types')
        optional = data.get('optional')  # Generic optional config
        filters = data.get('filters')

        if not all([title, chart_type, position]):
            Backend.error("Missing required fields")
            return JsonResponse({"error": "title, chart_type, and position are required"}, status=400)
        
        position_x = position.get('x')
        position_y = position.get('y')
        width = position.get('w')
        height = position.get('h')

        if any(x is None for x in [position_x, position_y, width, height]):
            Backend.error(f"Missing required positions, position_x: {position_x}, position_y: {position_y}, width: {width}, height: {height}")
            return JsonResponse({"error": "chart positions are required"}, status=400)

        user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if 'error' in user_info:
            Backend.error(f"Error getting user info: {user_info['error']}")
            return JsonResponse({"error": user_info['error']}, status=404)

        # Get resolved team from permission (enforces team access)
        resolved_team = getattr(request, 'resolved_team', None)
        
        # Get the view to determine team scoping
        view_id = data.get('view_id')
        dashboard_team_id = None
        
        if view_id:
            # Filter by org_id and team_id to ensure user has access to the view
            view_filters = {
                'id': view_id,
                'org_id': user_info['org_id'],
                'team_id': resolved_team.id if resolved_team else None,
            }
            
            view = DashboardView.objects.filter(**view_filters).first()
            if view:
                dashboard_team_id = view.team_id if view.team_id else None

        # Create preview filters
        preview_filters = []
        if filters:
            for filter_cfg in filters:
                f_field = filter_cfg.get('field')
                if not f_field:
                    continue
                preview_filters.append(PreviewChartFilter(
                    field=f_field,
                    values=filter_cfg.get('values', [])
                ))

        chart = PreviewChart(
            id="preview",
            title=title,
            chart_type=chart_type,
            metric_types=metric_types if metric_types is not None else [],
            optional=optional if optional is not None else {},
            position_x=position_x,
            position_y=position_y,
            width=width,
            height=height,
            is_show_legend=is_show_legend if is_show_legend is not None else False,
            is_show_prior_period=is_show_prior_period if is_show_prior_period is not None else False,
            chart_filters=InMemoryFilterManager(preview_filters)
        )

        # Create filter params using the provided filter data
        time_range_data = filter_params.get('time_range', {})
        filter_params = ChartFilter(
            ticket_medium=ticket_medium,
            time_range=TimeRange(
                start_time=time_range_data.get('start_time', int((datetime.now() - timedelta(days=7)).timestamp() * 1000)),
                end_time=time_range_data.get('end_time', int(datetime.now().timestamp() * 1000))
            )
        )

        # Get chart data based on ticket medium
        chart_response = None
        try:
            if ticket_medium == TicketMedium.VOICE:
                chart_response = charts_service.get_voice_chart_tickets(
                    org_id=user_info['org_id'],
                    chart=chart,
                    filter_params=filter_params,
                    team_id=dashboard_team_id
                )
            elif ticket_medium == TicketMedium.CHAT:
                chart_response = charts_service.get_chat_chart_tickets(
                    org_id=user_info['org_id'],
                    chart=chart,
                    filter_params=filter_params,
                    team_id=dashboard_team_id
                )
            elif ticket_medium == TicketMedium.EMAIL:
                chart_response = charts_service.get_email_chart_tickets(
                    org_id=user_info['org_id'],
                    chart=chart,
                    filter_params=filter_params,
                    team_id=dashboard_team_id
                )
            else:
                Backend.error(f"Invalid ticket medium: {ticket_medium}")
                return JsonResponse({"error": f"Invalid ticket medium: {ticket_medium}"}, status=400)
        except Exception as chart_error:
            Backend.error(f"Error getting chart data: {str(chart_error)}, traceback: {traceback.format_exc()}")
            return JsonResponse({"error": f"Error getting chart data: {str(chart_error)}"}, status=400)

        if not chart_response:
            Backend.error("Failed to generate chart preview - no response from chart service")
            return JsonResponse({"error": "Failed to generate chart preview"}, status=400)

        return JsonResponse({
            'chart': chart_response
        }, status=200)

    except json.JSONDecodeError as e:
        Backend.error(f"Invalid JSON: {str(e)}")
        return JsonResponse({"error": "Invalid JSON"}, status=400)
    except Exception as e:
        Backend.error(f"Error generating chart preview: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=400)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def get_voice_ticket_history(request):
    """Return previous voice tickets (history) for a caller based on from_number."""
    user_info = get_user_org_info(request.propelauth_user)
    if 'error' in user_info:
        return JsonResponse({"error": user_info['error']}, status=404)

    try:
        body = json.loads(request.body or '{}')
        from_number = body.get('from_number')
        if not from_number:
            return JsonResponse({'error': 'from_number is required'}, status=400)

        # if user journey is disabled, return empty list 
        try:
            org_config = OrgConfig.objects.get(org_id=user_info['org_id'])
            if not org_config.is_user_journey_enabled:
                return JsonResponse({'tickets': [], 'count': 0}, status=200)
        except OrgConfig.DoesNotExist:
            # Default to disabled if org config doesn't exist
            return JsonResponse({'tickets': [], 'count': 0}, status=200)

        limit = int(body.get('limit', 5))
        anchor_created_at = body.get('anchor_created_at')
        current_call_id = body.get('current_call_id')

        org_id = user_info['org_id']
        tickets = tickets_service.get_voice_ticket_history(
            org_id=org_id,
            from_number=from_number,
            anchor_created_at=anchor_created_at,
            limit=limit,
        )
        return JsonResponse({
            'count': len(tickets),
            'tickets': [t.model_dump() for t in tickets],
            'anchor_created_at': anchor_created_at,
            'current_call_id': current_call_id,
        })
    except Exception as e:
        Backend.warning(f"Error in get_voice_ticket_history: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({'error': 'internal error'}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def create_intents_drilldown_view(request):
    """Create the intents drill-down dashboard view for testing"""
    try:
        # Get user organization info
        user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if 'error' in user_info:
            return JsonResponse({"error": user_info['error']}, status=404)
        
        org_id = user_info['org_id']
        request_data = json.loads(request.body)
        
        # Get ticket medium from request, default to voice
        ticket_medium = request_data.get('ticket_medium', TicketMedium.VOICE.value)
        resolved_team = getattr(request, 'resolved_team', None)
        
        # Create the view
        view = create_intents_drilldown_view(org_id=org_id, ticket_medium=ticket_medium, team=resolved_team)
        
        return JsonResponse({
            'message': 'Intents drill-down view created successfully',
            'view_id': view.id,
            'view_name': view.name,
            'ticket_medium': view.ticket_medium
        }, status=200)
        
    except Exception as e:
        Backend.error(f"Error creating intents drill-down view: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=500)

# billing/get_metrics endpoint removed during rebuild


def _build_policy_from_spc(
    spc: dict,
    injected_scenario_ids: list[str] | None = None,
) -> str | None:
    """
    Build policy content from SystemPromptConfig if enabled.
    Mirrors the runtime assembly: base_prompt + injected scenario prompts.
    
    Args:
        spc: System prompt config dict (agent.system_prompt_config)
        injected_scenario_ids: Scenario IDs injected up to the target message
        
    Returns:
        Policy content string or None if SPC not enabled/valid
    """
    try:
        if not spc or not spc.get("enabled"):
            return None
        
        base_prompt = spc.get("base_prompt", "")
        if not base_prompt:
            return None
        
        # Build scenario lookup
        scenarios = spc.get("scenarios", [])
        scenario_by_id = {s.get("id"): s for s in scenarios if s.get("id")}
        
        # Collect scenario prompts in injection order
        # Use injected order when provided (even if empty), only fall back to all scenarios if None
        scenario_prompts: list[str] = []
        if injected_scenario_ids is not None:
            # Use only the injected scenarios in order (empty list = no scenarios)
            for sid in injected_scenario_ids:
                scn = scenario_by_id.get(sid)
                if scn and scn.get("scenario_prompt"):
                    scenario_prompts.append(scn["scenario_prompt"].strip())
        else:
            # No injection info available (None) - fall back to all scenarios (legacy behavior)
            for scn in scenarios:
                if scn.get("scenario_prompt"):
                    scenario_prompts.append(scn["scenario_prompt"].strip())
        
        # Keep voice guidelines at the end, matching runtime composition
        base_prefix = base_prompt
        guidelines_suffix = ""
        try:
            if VOICE_RESPONSE_SEPARATOR in base_prompt:
                head, tail = base_prompt.split(VOICE_RESPONSE_SEPARATOR, 1)
                base_prefix = head.rstrip()
                guidelines_suffix = f"{VOICE_RESPONSE_SEPARATOR}{tail}"
        except Exception as e:
            Backend.warning(f"Failed to split voice guidelines from base prompt: {e}")
            base_prefix = base_prompt
        
        # Compose: base_prefix + scenarios + voice guidelines suffix
        body = base_prefix.rstrip()
        if scenario_prompts:
            joined_scenarios = "\n\n".join(scenario_prompts).strip()
            body = f"{body}\n\n{joined_scenarios}".rstrip()
        
        if guidelines_suffix:
            policy_content = f"{body}\n\n{guidelines_suffix.strip()}"
        else:
            policy_content = body
        
        return policy_content
        
    except Exception as e:
        Backend.warning(f"Failed to build policy from SPC: {e}")
        return None


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def explain_reasoning(request):
    """
    Explain why the agent responded with a specific message.
    
    Works for voice and chat tickets.
    
    Flow:
    1. Retrieves ticket from Elasticsearch
    2. Extracts policy files from agent config (excludes overrides)
    3. Builds conversation history up to the target message
    4. Uses Gemini 2.0 Flash to generate a concise explanation
    
    Returns a 2-3 sentence explanation of the agent's reasoning.
    """
    try:
        # Use request.user_org_info cached by HasValidTeamAccess
        user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if 'error' in user_info:
            return JsonResponse({"error": user_info['error']}, status=404)
        
        org_id = user_info['org_id']
        body = json.loads(request.body)
        
        ticket_id = body.get('ticket_id')
        message_index = body.get('message_index')
        ticket_medium = body.get('ticket_medium', TicketMedium.VOICE.value)
        
        if not ticket_id:
            return JsonResponse({"error": "ticket_id is required"}, status=400)
        if message_index is None:
            return JsonResponse({"error": "message_index is required"}, status=400)
        
        # Convert string to enum
        try:
            medium = TicketMedium(ticket_medium)
        except ValueError:
            return JsonResponse({"error": f"Invalid ticket_medium: {ticket_medium}"}, status=400)
        
        # Retrieve ticket from Elasticsearch
        ticket_data = tickets_service.elastic_client.get_ticket(
            id=ticket_id,
            org_id=org_id,
            ticket_medium=medium
        )
        
        if not ticket_data:
            return JsonResponse({"error": "Ticket not found"}, status=404)
        
        # Parse messages
        messages_raw = ticket_data.get("messages", [])
        if not messages_raw:
            return JsonResponse({"error": "No messages found in ticket"}, status=404)
        
        # Validate message_index
        if message_index < 0 or message_index >= len(messages_raw):
            return JsonResponse({"error": f"Invalid message index: {message_index}"}, status=400)
        
        target_message = messages_raw[message_index]
        
        # Validate it's an assistant message
        if target_message.get("role") != "assistant":
            return JsonResponse({
                "error": "Invalid message type."
            }, status=400)
        
        # Extract content from target message
        message_content = ""
        content = target_message.get("content", "")
        if isinstance(content, str):
            message_content = content
        elif isinstance(content, list):
            message_content = " ".join([
                item.get("text", "") for item in content 
                if isinstance(item, dict) and item.get("type") == "text"
            ])
        
        # Get agent_id from ticket to fetch policies from Agent model
        agent_id = ticket_data.get("agent_id")
        if not agent_id:
            return JsonResponse({"error": "No agent_id found in ticket"}, status=404)
        
        # Fetch agent with policies from database
        try:
            agent = Agent.objects.select_related('policies').get(id=agent_id, agent_template__org_id=org_id)
        except Agent.DoesNotExist:
            return JsonResponse({"error": "Agent not found"}, status=404)
        
        # --- Build policy content based on SPC enabled status ---
        policy_content = None
        
        # The ticket stores the actual SPC that was used at runtime, including shared scenarios
        agent_cfg = ticket_data.get("agent_config") or {}
        spc = agent_cfg.get("system_prompt_config")
        
        # Try SPC first if enabled
        if spc and spc.get("enabled"):
            # Aggregate injected_scenario_ids from messages up to (and including) target
            # Classifier already deduplicates at runtime, so we can simply concatenate
            injected_ids: list[str] = []
            has_injection_data = False  # Track if any message has injection tracking
            
            for msg in messages_raw[:message_index + 1]:
                # Check if this message has the injected_scenario_ids field at all
                if "injected_scenario_ids" in msg:
                    has_injection_data = True
                    injected_ids.extend(msg.get("injected_scenario_ids") or [])
            
            # Pass None if no injection data available (old conversations) to trigger all-scenarios fallback
            # Pass the list (even if empty) if injection tracking was present
            injected_ids_arg = injected_ids if has_injection_data else None
            
            try:
                Backend.info(f"[explain_reasoning] Building policy from SPC with {len(injected_ids) if has_injection_data else 'None (legacy)'} injected IDs")
                policy_content = _build_policy_from_spc(spc, injected_ids_arg)
                if policy_content:
                    Backend.info(
                        f"[explain_reasoning] Using SPC policy with {len(injected_ids) if has_injection_data else 'all (legacy)'} scenarios"
                    )
            except Exception as e:
                Backend.warning(f"[explain_reasoning] SPC build failed: {e}, falling back")
                policy_content = None
        
        # Fallback: use full system_prompt from ticket's agent_config (historical, not current DB value)
        historical_system_prompt = agent_cfg.get("system_prompt")
        if not policy_content and historical_system_prompt:
            policy_content = historical_system_prompt.strip()
            Backend.info("[explain_reasoning] Using historical system_prompt from agent_config (SPC disabled or not available)")
        
        # Final fallback: legacy policy building from policy files
        if not policy_content and agent.policies:
            policy_pydantic = agent.policies.to_pydantic()
            
            def _fmt_section(name: str, markdown: str) -> str:
                title = str(name or "Policy Section").strip()
                return f"## {title}\n\n{markdown}\n\n"

            policy_sections = []

            # Supporting Docs (list of docs) -> UI label: "Supporting Docs / <name>"
            for doc in policy_pydantic.supporting_docs:
                if doc.markdown:
                    policy_sections.append(_fmt_section(f"Supporting Docs / {doc.name}", doc.markdown))

            # Rules -> UI label: "Rules"
            if policy_pydantic.rules and policy_pydantic.rules.markdown:
                policy_sections.append(_fmt_section("Rules", policy_pydantic.rules.markdown))

            # Brand -> UI label: "Brand"
            if policy_pydantic.brand and policy_pydantic.brand.markdown:
                policy_sections.append(_fmt_section("Brand", policy_pydantic.brand.markdown))

            # Scenarios (list) -> UI label: "Scenarios / <name>"
            for scenario in policy_pydantic.scenarios:
                if scenario.markdown:
                    policy_sections.append(_fmt_section(f"Scenarios / {scenario.name}", scenario.markdown))

            # Shared Policy Scenarios (list) -> UI label: "Scenarios / <name>"
            try:
                for att in AgentSharedPolicyAttachment.objects.filter(agent=agent, org_id=org_id).select_related('template', 'pinned_version'):
                    ver = att.pinned_version if att.pinned_version_id else att.template.versions.order_by('-version').first()
                    if ver and ver.blocks_snapshot and ver.blocks_snapshot.get('blocks') and ver.blocks_snapshot.get('name'):
                        markdown = BlockNote.model_validate(ver.blocks_snapshot).content_markdown.strip()
                        if markdown:
                            policy_sections.append(_fmt_section(f"Scenarios / {att.template.name}", markdown))
            except Exception as e:
                Backend.warning(f"Failed to include shared policy scenarios in explain_reasoning: {e}")

            # Append Transfer Reasons from human_transfer_config (if any)
            try:
                transfer_cfg = agent.human_transfer_config or {}
                if isinstance(transfer_cfg, str):
                    try:
                        transfer_cfg = json.loads(transfer_cfg)
                    except Exception:
                        transfer_cfg = {}
                transfer_reasons = transfer_cfg.get("transfer_reasons", [])
                if transfer_reasons:
                    tr_lines = [
                        "# Transfer Reasons\nAny time you call the transfer_conversation(reason: str) tool, you must use one of the following reasons. You cannot use any other reason.\n"
                    ]
                    for r in transfer_reasons:
                        name = (r or {}).get("name", "")
                        desc = (r or {}).get("description", "")
                        if name:
                            tr_lines.append(f"- Reason: '{name}': {desc}\n")
                    policy_sections.append(_fmt_section("Transfer Reasons", "".join(tr_lines)))
            except Exception:
                pass

            policy_content = "".join(policy_sections) if policy_sections else ""
            if policy_content:
                Backend.info("[explain_reasoning] Using legacy policy files (fallback)")
        
        if not policy_content:
            return JsonResponse({
                "error": "No policy files found for this agent."
            }, status=404)
        
        # Helpers to stringify message content robustly
        def _extract_text_from_content(content_val):
            try:
                if isinstance(content_val, str):
                    return content_val
                if isinstance(content_val, list):
                    texts = []
                    for item in content_val:
                        if isinstance(item, dict):
                            if item.get("type") == "text" and "text" in item:
                                texts.append(str(item.get("text", "")))
                            elif "type" in item:
                                texts.append(f"[{item.get('type')}]")
                    return " ".join([t for t in texts if t])
                if isinstance(content_val, dict):
                    return json.dumps(content_val)
            except Exception:
                return ""
            return ""

        # Build conversation history up to target message
        # Include text, tool calls, and tool responses for full context / correlation
        history_parts = []
        for msg in messages_raw[:message_index]:
            role_prev = msg.get("role", "")
            content_prev = _extract_text_from_content(msg.get("content", ""))

            # Avoid duplicating tool results: skip generic line for tool messages
            if content_prev and role_prev != "tool":
                history_parts.append(f"{role_prev}: {content_prev}")

            # Include tool calls if present (assistant messages)
            tool_calls = msg.get("tool_calls", [])
            if tool_calls:
                for tc in tool_calls:
                    if isinstance(tc, dict):
                        func_name = tc.get("function", {}).get("name", "unknown")
                        func_args = tc.get("function", {}).get("arguments", "")
                        tc_id = tc.get("id") or tc.get("tool_call_id") or ""
                        args_str = str(func_args)
                        history_parts.append(f"[Tool Call name={func_name} id={tc_id}] args={args_str}")

            # Include tool results (role == tool)
            if role_prev == "tool":
                tool_name = msg.get("name") or "tool"
                tc_id = msg.get("tool_call_id") or ""
                result_str = content_prev
                history_parts.append(f"[Tool Result name={tool_name} id={tc_id}] {result_str}")

        history_str = "\n".join(history_parts)

        # Capture target message tool calls (if any)
        target_tool_calls_lines = []
        for tc in target_message.get("tool_calls", []) or []:
            if isinstance(tc, dict):
                func_name = tc.get("function", {}).get("name", "unknown")
                func_args = tc.get("function", {}).get("arguments", "")
                tc_id = tc.get("id") or tc.get("tool_call_id") or ""
                args_str = str(func_args)
                target_tool_calls_lines.append(f"[Tool Call name={func_name} id={tc_id}] args={args_str}")
        target_tool_calls_str = "\n".join(target_tool_calls_lines)

        # Build conversation configuration (exclude background sounds; exclude overrides, include messaging via policies above)
        conversation_config = {
            "welcome_message_config": agent.welcome_message_config,
            "inactivity_config": agent.inactivity_config,
            "close_ticket_config": agent.close_ticket_config,
        }
        # Voice-only additions (gate by ticket medium)
        if medium == TicketMedium.VOICE:
            voice_cfg = agent.voice_config
            if voice_cfg:
                # Transfers tab (voice-only)
                conversation_config["human_transfer_config"] = agent.human_transfer_config
                conversation_config["voicemail_config"] = voice_cfg.voicemail_config
                conversation_config["dwr_config"] = voice_cfg.dwr_config
                conversation_config["call_duration_config"] = voice_cfg.call_duration_config

        # Add runtime state (variable store only)
        latest_store = None
        for prev in reversed(messages_raw[: message_index]):
            vs = prev.get("variable_store")
            if vs:
                latest_store = vs
                break

        # Runtime state is only the variable store (globals)
        runtime_state = latest_store or {}
        
        # Generate explanation using LLM
        # Use .replace() instead of .format() to avoid issues with braces in content
        explanation_prompt = (
            EXPLANATION_PROMPT_TEMPLATE
            .replace("{policy_content}", policy_content)
            .replace("{conversation_config}", json.dumps(conversation_config, default=str))
            .replace("{runtime_state}", json.dumps(runtime_state, default=str))
            .replace("{history}", history_str)
            .replace("{target_tool_calls}", target_tool_calls_str)
            .replace("{message_content}", message_content)
        )
        # Log model input
        try:
            Backend.info(
                f"[explain_reasoning] Requesting LLM input (model={EXPLANATION_MODEL.value}, temp={EXPLANATION_TEMPERATURE}):\n{explanation_prompt}"
            )
        except Exception:
            pass
        
        try:
            response = litellm.completion(
                model=EXPLANATION_MODEL.value,
                messages=[{"role": "user", "content": explanation_prompt}],
                temperature=EXPLANATION_TEMPERATURE,
                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": "explain_reasoning_response",
                        "schema": EXPLAIN_REASONING_RESPONSE_SCHEMA,
                    },
                },
            )
            raw = response.choices[0].message.content
            parsed = json.loads(raw) if isinstance(raw, str) else raw
            # Log parsed JSON (structured) output from the LLM
            try:
                Backend.info(
                    "[explain_reasoning] Parsed LLM JSON (pre-normalization):\n"
                    + json.dumps(parsed, indent=2, ensure_ascii=False)
                )
            except Exception:
                pass
            if not isinstance(parsed, dict):
                raise ValueError("LLM did not return a JSON object")
            user_summary = str(parsed.get("user_summary") or "")
            general_explanation = str(parsed.get("general_explanation") or "")
            policy_references = parsed.get("policy_references") or []
            if not isinstance(policy_references, list):
                policy_references = []
            if policy_references and len(policy_references) > 0:
                general_explanation = ""
            else:
                policy_references = []
        except Exception as e:
            Backend.error(f"[explain_reasoning] LLM error: {str(e)}")
            return JsonResponse({"error": "Failed to generate explanation"}, status=500)

        return JsonResponse({
            "general_explanation": general_explanation,
            "policy_references": policy_references,
            "user_summary": user_summary,
            "message_content": message_content,
        }, status=200)
        
    except Exception as e:
        Backend.error(f"Error in explain_reasoning: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({"error": str(e)}, status=500)

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated])
def get_dashboard_insights_preview(request):
    """
    Preview insights for dashboard intents drilldown (non-persisted).

    - No filters: returns latest run items/stats
    - With filters: unions items + noise tickets from latest run, filters by
      intent/subintents, and returns counts. No jobs call, no persistence.
    """
    try:
        user_info = get_user_org_info(request.propelauth_user)
        body = json.loads(request.body) if request.body else {}
        active_org = user_info['org_id']

        # Get filter parameters
        run_id = body.get('run_id')
        intent = body.get('intent')
        sub_intents = body.get('sub_intents', [])

        # Get preview payload (sync)
        if not run_id:
            return JsonResponse({"error": "run_id is required"}, status=400)

        result = get_dashboard_insights_preview_payload(org_id=active_org, run_id=run_id, intent=intent, sub_intents=sub_intents)

        return JsonResponse(result, status=200)

    except Exception as e:
        logger.error(f"Error fetching dashboard insights preview: {str(e)}", exc_info=True)
        return JsonResponse({'error': 'Failed to fetch insights preview'}, status=500)

# Removed: ingest_jsonl endpoint (migrated to Jobs service)


# ------- TICKET SETS ENDPOINTS ------- #

@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def list_ticket_sets(request):
    """
    List all ticket sets for the org/team and ticket medium.
    
    Request body:
        {
            "ticket_medium": "voice" | "chat" | "email",
            "team_id": "optional_team_id"
        }
    
    Returns:
        {
            "ticket_sets": [...]
        }
    """
    try:
        user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if 'error' in user_info:
            return JsonResponse({"error": user_info['error']}, status=404)
        
        org_id = user_info['org_id']
        data = json.loads(request.body) if request.body else {}
        ticket_medium = data.get('ticket_medium')
        
        if not ticket_medium:
            return JsonResponse({"error": "ticket_medium is required"}, status=400)
        
        # Get team from middleware
        team = getattr(request, 'resolved_team', None)
        
        # Query ticket sets
        query_filters = {'org_id': org_id, 'ticket_medium': ticket_medium}
        if team:
            query_filters['team'] = team
        
        ticket_sets = TicketSet.objects.filter(**query_filters).order_by('-created_at')
        
        # Serialize response using DRF serializer
        serializer = TicketSetSerializer(ticket_sets, many=True)
        
        return JsonResponse({'ticket_sets': serializer.data}, status=200)
        
    except Exception as e:
        Backend.error(f"Error listing ticket sets: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({'error': 'An error occurred while listing ticket sets'}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def create_ticket_set(request):
    """
    Create a new ticket set from manual ticket IDs.
    
    Request body:
        {
            "name": "Set Name",
            "description": "Optional description",
            "ticket_medium": "voice" | "chat" | "email",
            "ticket_ids": ["id1", "id2", ...],  // List of ticket IDs
            "team_id": "team_..."
        }
    """
    try:
        user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if 'error' in user_info:
            return JsonResponse({"error": user_info['error']}, status=404)
        
        org_id = user_info['org_id']
        user_id = user_info['user_id']
        data = json.loads(request.body) if request.body else {}
        
        # Validate required fields
        name = data.get('name')
        ticket_medium = data.get('ticket_medium')
        ticket_ids = data.get('ticket_ids')
        
        if not name:
            return JsonResponse({"error": "name is required"}, status=400)
        if not ticket_medium:
            return JsonResponse({"error": "ticket_medium is required"}, status=400)
        if not ticket_ids:
            return JsonResponse({"error": "ticket_ids is required"}, status=400)
        if not isinstance(ticket_ids, list) or not ticket_ids:
            return JsonResponse({"error": "ticket_ids must be a non-empty list"}, status=400)
        
        # Get team from middleware
        team = getattr(request, 'resolved_team', None)
        
        # Create ticket set
        ticket_set = TicketSet.objects.create(
            name=name,
            description=data.get('description', ''),
            org_id=org_id,
            team=team,
            ticket_medium=ticket_medium,
            created_by=user_id,
        )
        
        # Create TicketItem objects for each ticket_id
        ticket_items = [
            TicketItem(ticket_set=ticket_set, ticket_id=ticket_id)
            for ticket_id in ticket_ids
        ]
        TicketItem.objects.bulk_create(ticket_items)
        
        # Serialize response using DRF serializer
        
        serializer = TicketSetSerializer(ticket_set)
        
        return JsonResponse({'ticket_set': serializer.data}, status=201)
        
    except Exception as e:
        Backend.error(f"Error creating ticket set: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({'error': 'An error occurred while creating ticket set'}, status=500)


@api_view(['POST'])
@permission_classes([require_service_auth({'jobs'})])
def update_ticket_set(request, set_id):
    """
    Endpoint for the jobs service to update ticket sets.
    This endpoint is authenticated using a service-to-service auth header.

    Request body:
        {
            "org_id": "org_...",  # REQUIRED
            "name": "Updated Name",  # optional
            "description": "Updated Description",  # optional
            "ticket_ids_to_add": ["ticket_1", "ticket_2"],  # optional - add tickets to set
            "ticket_ids_to_remove": ["ticket_3", "ticket_4"],  # optional - remove tickets from set
        }
    """
    try:
        data = json.loads(request.body) if request.body else {}
        
        # Require org_id
        org_id = data.get('org_id')
        if not org_id:
            return JsonResponse({"error": "org_id is required"}, status=400)
        
        # Find ticket set
        try:
            ticket_set = TicketSet.objects.get(id=set_id, org_id=org_id)
        except TicketSet.DoesNotExist:
            return JsonResponse({"error": "Ticket set not found"}, status=404)
        
        # Update fields
        if 'name' in data:
            ticket_set.name = data['name']
        if 'description' in data:
            ticket_set.description = data['description']
        
        # Handle ticket ID modifications
        if 'ticket_ids_to_add' in data:
            ids_to_add = data['ticket_ids_to_add']
            ticket_items = [
                TicketItem(ticket_set=ticket_set, ticket_id=ticket_id)
                for ticket_id in ids_to_add
            ]
            TicketItem.objects.bulk_create(ticket_items)
            Backend.info(f"Added {len(ids_to_add)} ticket IDs to set {set_id}")
        
        if 'ticket_ids_to_remove' in data:
            ids_to_remove = data['ticket_ids_to_remove']
            TicketItem.objects.filter(
                ticket_set=ticket_set,
                ticket_id__in=ids_to_remove
            ).delete()
            Backend.info(f"Removed {len(ids_to_remove)} ticket IDs from set {set_id}")
        
        ticket_set.save()
        
        # Serialize response using DRF serializer
        serializer = TicketSetSerializer(ticket_set)
        
        return JsonResponse(serializer.data, status=200)
        
    except Exception as e:
        Backend.error(f"Error updating ticket set: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({'error': 'An error occurred while updating ticket set'}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def delete_ticket_set(request, set_id):
    """
    Delete a ticket set.
    
    Request body:
        {
            "team_id": "team_..."
        }
    """
    try:
        user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if 'error' in user_info:
            return JsonResponse({"error": user_info['error']}, status=404)
        
        org_id = user_info['org_id']
        
        # Get team from middleware
        team = getattr(request, 'resolved_team', None)
        
        # Find ticket set
        query_filters = {'id': set_id, 'org_id': org_id}
        if team:
            query_filters['team'] = team
        
        try:
            ticket_set = TicketSet.objects.get(**query_filters)
        except TicketSet.DoesNotExist:
            return JsonResponse({"error": "Ticket set not found"}, status=404)
        
        # Delete
        ticket_set.delete()
        
        return JsonResponse({'message': 'Ticket set deleted successfully'}, status=200)
        
    except Exception as e:
        Backend.error(f"Error deleting ticket set: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({'error': 'An error occurred while deleting ticket set'}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def get_ticket_set_tickets(request, set_id):
    """
    Get tickets for a specific ticket set with pagination.

    Request body:
        {
            "team_id": "team_...",
            "page": 1,              # Page number (default: 1)
            "items_per_page": 50    # Items per page (default: 50)
        }

    Returns paginated tickets in the set based on ticket_medium.
    """
    try:
        user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if 'error' in user_info:
            return JsonResponse({"error": user_info['error']}, status=404)

        org_id = user_info['org_id']

        # Parse pagination params from request body
        data = json.loads(request.body) if request.body else {}
        page = data.get('page', 1)
        items_per_page = data.get('items_per_page', 50)
        
        # Get team from middleware
        team = getattr(request, 'resolved_team', None)
        
        # Find ticket set
        query_filters = {'id': set_id, 'org_id': org_id}
        if team:
            query_filters['team'] = team
        
        try:
            ticket_set = TicketSet.objects.get(**query_filters)
        except TicketSet.DoesNotExist:
            return JsonResponse({"error": "Ticket set not found"}, status=404)
        
        # Get ticket_ids from TicketItem objects
        ticket_ids = list(ticket_set.items.values_list('ticket_id', flat=True))

        # Short-circuit for empty ticket sets to avoid querying unrelated tickets
        if not ticket_ids:
            empty_pagination = PaginationInfo(
                total=0, total_unfiltered=0, page=page, items_per_page=items_per_page,
                total_pages=0, has_next=False, has_previous=False
            )
            return JsonResponse({
                'tickets': [],
                'pagination': empty_pagination.model_dump(),
                'ticket_count': 0,
                'ticket_medium': ticket_set.ticket_medium,
                'set_name': ticket_set.name
            }, status=200)

        # Prepare filter with conversation IDs from the set
        filter_params = TicketFilter(
            ticket_set_id=set_id,
            conversation_ids=ticket_ids,
            items_per_page=items_per_page,
            ticket_medium=ticket_set.ticket_medium,
            time_range=TimeRange(
                start_time=0,
                end_time=get_current_timestamp_ms()
            ),
            page=page
        )
        
        # Fetch tickets based on medium and use Pydantic model_dump
        if ticket_set.ticket_medium == TicketMedium.VOICE:
            tickets_response = tickets_service.get_voice_tickets(
                org_id=org_id,
                filter_params=filter_params
            )
        elif ticket_set.ticket_medium == TicketMedium.CHAT:
            tickets_response = tickets_service.get_chat_tickets(
                org_id=org_id,
                filter_params=filter_params
            )
        elif ticket_set.ticket_medium == TicketMedium.EMAIL:
            tickets_response = tickets_service.get_email_tickets(
                org_id=org_id,
                filter_params=filter_params
            )
        else:
            return JsonResponse({"error": "Invalid ticket medium"}, status=400)
        

        tickets_data = [ticket.model_dump() for ticket in tickets_response.tickets]
        return JsonResponse({
            'tickets': tickets_data,
            'pagination': tickets_response.pagination.model_dump(),
            'ticket_count': len(tickets_data),
            'ticket_medium': ticket_set.ticket_medium,
            'set_name': ticket_set.name
        }, status=200)
        
    except Exception as e:
        Backend.error(f"Error fetching tickets for set: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({'error': 'An error occurred while fetching tickets'}, status=500)


@api_view(['POST'])
@permission_classes([auth.IsUserAuthenticated, HasValidTeamAccess])
def duplicate_ticket_set(request, set_id):
    """
    Duplicate an existing ticket set.
    
    Request body:
        {
            "name": "Optional new name (defaults to 'Copy of {original_name}')",
            "team_id": "team_..."
        }
    """
    try:
        user_info = getattr(request, 'user_org_info', None) or get_user_org_info(request.propelauth_user)
        if 'error' in user_info:
            return JsonResponse({"error": user_info['error']}, status=404)
        
        org_id = user_info['org_id']
        user_id = user_info['user_id']
        data = json.loads(request.body) if request.body else {}
        
        # Get team from middleware
        team = getattr(request, 'resolved_team', None)
        
        # Find original ticket set
        query_filters = {'id': set_id, 'org_id': org_id}
        if team:
            query_filters['team'] = team
        
        try:
            original_set = TicketSet.objects.get(**query_filters)
        except TicketSet.DoesNotExist:
            return JsonResponse({"error": "Ticket set not found"}, status=404)
        
        # Create duplicate with new name
        new_name = data.get('name', f"Copy of {original_set.name}")
        
        duplicate_set = TicketSet.objects.create(
            name=new_name,
            description=original_set.description,
            org_id=org_id,
            team=team,
            ticket_medium=original_set.ticket_medium,
            created_by=user_id,
        )
        
        # Copy TicketItem objects from original set
        original_items = original_set.items.all()
        duplicate_items = [
            TicketItem(ticket_set=duplicate_set, ticket_id=item.ticket_id)
            for item in original_items
        ]
        TicketItem.objects.bulk_create(duplicate_items)
        
        # Serialize response using DRF serializer
        
        serializer = TicketSetSerializer(duplicate_set)
        
        return JsonResponse({'ticket_set': serializer.data}, status=201)
        
    except Exception as e:
        Backend.error(f"Error duplicating ticket set: {str(e)}, traceback: {traceback.format_exc()}")
        return JsonResponse({'error': 'An error occurred while duplicating ticket set'}, status=500)
