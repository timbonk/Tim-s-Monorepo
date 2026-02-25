import json
import time
import traceback
import uuid
from typing import Any, Dict, List, Literal, Optional, Tuple, Union

from analytics.constants import GIGAML_ORG_IDS
from analytics.types import ResolutionStatusConversionMode
from analytics.utils import (
    clean_agent_config,
    convert_resolution_status_value,
    convert_status_value,
    expand_resolution_status_values,
    expand_status_values,
    get_language_code_prefix
)
from clients.elastic import LEGACY_ZEPTO_INDEX, elastic_client
from logger import Backend
from pydantic import BaseModel
from qa.constants import HIGH_LATENCY_SCRIPT
from shared.utils.agent_version import decimal_to_integer_version, to_legacy_es_agent_version
from shared.utils.time_utils import get_current_timestamp_ms
from analytics.utils import cf_build_nested_filter
from custom_fields.models import CustomFieldDefinition
from django.db.models import Q
from custom_fields.models import CustomFieldAttachment
from custom_fields.types import CustomFieldType
from .types import CustomFieldFilterOption
from agents.models import Agent, Experiment
from agents.types import ExperimentStatus
from shared.schemas import ImageInput, OpenAIMessage, OpenAIUrl
from services.types import (
    DEFAULT_TIME_RANGE,
    LIVE_STATUSES,
    RESOLVED_STATUSES,
    TRANSFERRED_STATUSES,
    AggregationItem,
    APIDurationBucket,
    ChatTicket,
    CountOfField,
    DurationRange,
    EmailTicket,
    Environment,
    GetChatTicketAttributesResponse,
    GetEmailTicketAttributesResponse,
    GetEmailTicketsResponse,
    GetTicketsResponse,
    GetVoiceTicketAttributesResponse,
    GetVoiceTicketsResponse,
    HistoryTicket,
    PaginationInfo,
    PaginationRequest,
    ResolutionStatus,
    SortRequest,
    TicketFilter,
    TicketMedium,
    TicketStatus,
    TimeRange,
    VoiceTicket,
)
from services.ticket_field_config import (
    TABLE_VIEW_VOICE_INCLUDES,
    TABLE_VIEW_CHAT_INCLUDES,
    TABLE_VIEW_EMAIL_INCLUDES,
    FULL_VIEW_VOICE_INCLUDES,
    FULL_VIEW_CHAT_INCLUDES,
    FULL_VIEW_EMAIL_INCLUDES,
)


NORMAL_TICKET_TO_ZEPTO = {
    "conversation_id": "ticket_id",
    "created_at": "created_time",
    "finished_at": "finished_time",
    "reason": "reason",
    "notes": "remark",
    "status": "status",
    "ticket_type": "ticket_type",
    "duration_seconds": "resolution_time",
    "messages": "conversation_history",
    "agent_id": "support_agent_id",
    "finished_at": "picked_up_by_agent_time",
    "notes": "internal_comment"
}

ZEPTO_NON_TICKET_REASONS = [
    "not_wimo",
    "arrival_since_ten_mins",
    "delay_more_than_sixty_mins", 
    "created_more_than_five_days_ago",
    "no_entry_not_cancelled"
]

DEFAULT_SALES_MODE_RESOLVED_RATIO = 0.7
SALES_MODE_NON_RESOLVED_STATUSES = [
    ResolutionStatus.UNRESOLVED.value,
    ResolutionStatus.ABANDONED.value,
    ResolutionStatus.NOT_APPLICABLE.value,
    ResolutionStatus.TRANSFERRED.value,
]

# Used for testing only
class _TicketCreationResponse(BaseModel):
    """
    Model for ticket creation response.
    """
    id: str
    result: str
    error: Optional[str] = None

class TicketsService:
    def __init__(self):
        self.elastic_client = elastic_client

    def _get_sales_mode_tickets(
        self,
        org_id: str,
        filter_params: TicketFilter,
        fetch_fn,
        response_cls,
    ):
        """
        Sales mode: Show ~70% resolved tickets while maintaining time order.
        
        Approach:
        1. Fetch full page of resolved tickets
        2. Get their time window
        3. Fetch ~30% other tickets from SAME time window
        4. Merge-sort by time (naturally interleaves since same window)
        5. Take top items_per_page
        """
        items_per_page = filter_params.items_per_page
        other_ratio = 1 - DEFAULT_SALES_MODE_RESOLVED_RATIO  # ~0.3
        
        # Query 1: Get full page of resolved tickets
        resolved_filter = filter_params.model_copy(deep=True)
        resolved_filter.sales_mode = False
        resolved_filter.resolution_statuses = [ResolutionStatus.RESOLVED.value]
        resolved_filter.items_per_page = items_per_page

        resolved_response = fetch_fn(org_id, resolved_filter)
        
        # Fallback if no resolved tickets or too few to maintain good demo appearance
        # Need at least 50% of page size in resolved tickets to look good
        min_resolved_for_sales_mode = items_per_page // 2
        if (not resolved_response or 
            not resolved_response.tickets or 
            len(resolved_response.tickets) < min_resolved_for_sales_mode):
            fallback_filter = filter_params.model_copy(deep=True)
            fallback_filter.sales_mode = False
            return fetch_fn(org_id, fallback_filter)

        resolved_tickets = resolved_response.tickets
        
        # Get time range from resolved tickets
        resolved_times = [t.created_at for t in resolved_tickets if hasattr(t, 'created_at') and t.created_at]
        if not resolved_times:
            return resolved_response
        
        max_time = max(resolved_times)
        min_time = min(resolved_times)
        
        # Query 2: Get random sample of other tickets from the SAME time range
        # Using ES random sort - efficient because ES does the randomization server-side
        target_other_count = max(1, int(items_per_page * other_ratio))
        other_filter = filter_params.model_copy(deep=True)
        other_filter.sales_mode = False
        other_filter.resolution_statuses = SALES_MODE_NON_RESOLVED_STATUSES
        other_filter.items_per_page = target_other_count
        other_filter.page = 1  # Always get first page of random results from time window
        other_filter.sort_by = "random"  # ES will return random sample
        other_filter.time_range = TimeRange(
            start_time=min_time,
            end_time=max_time,
            timezone=filter_params.time_range.timezone if filter_params.time_range else "America/Los_Angeles"
        )
        
        other_response = fetch_fn(org_id, other_filter)
        other_tickets = other_response.tickets if other_response and other_response.tickets else []
        
        # Merge-sort by time (both from same window, so they naturally interleave)
        all_tickets = resolved_tickets + other_tickets
        
        # Determine sort field - fall back to created_at for random or invalid fields
        sort_field = filter_params.sort_by
        if sort_field == "random":
            sort_field = "created_at"
        is_desc = filter_params.sort_order == "desc"
        
        def get_sort_value(ticket):
            """Get sort value, handling nested fields like 'session_analysis.sentiment'"""
            if "." in sort_field:
                parts = sort_field.split(".")
                value = ticket
                for part in parts:
                    value = getattr(value, part, None) if value else None
            else:
                value = getattr(ticket, sort_field, None)
            
            # Return tuple (has_value, value) to handle None and mixed types consistently
            # None values sort last (or first if desc) by having has_value=False
            if value is None:
                return (False, "")
            return (True, value)
        
        all_tickets.sort(key=get_sort_value, reverse=is_desc)
        
        # Take top items_per_page
        combined_tickets = all_tickets[:items_per_page]
        
        # Pagination based on resolved tickets
        pagination = PaginationInfo(
            total=resolved_response.pagination.total,
            total_unfiltered=resolved_response.pagination.total_unfiltered,
            page=filter_params.page,
            items_per_page=items_per_page,
            total_pages=resolved_response.pagination.total_pages,
            has_next=filter_params.page < resolved_response.pagination.total_pages,
            has_previous=filter_params.page > 1,
        )

        return response_cls(tickets=combined_tickets, pagination=pagination)

    @staticmethod
    def _language_queries(language_name: str) -> List[dict]:
        raw = (language_name or "").strip()
        if not raw:
            return []
        
        return [{"term": {"language": v}} for v in get_language_code_prefix(raw.lower())]

    def _filter_sensitive_fields(self, ticket_data: dict, org_id: str) -> dict:
        """
        Remove sensitive fields for non-GigaML organizations.
        Fields to remove: incorrect_interrupts, call_quality_metrics
        For hallucination_beta: only include High severity for non-GigaML orgs
        """
        if org_id not in GIGAML_ORG_IDS:
            # Remove sensitive fields for non-GigaML orgs
            ticket_data.pop('incorrect_interrupts', None)
            ticket_data.pop('call_quality_metrics', None)
            
            # For hallucination_beta: only show High severity to customers
            hallucination_beta = ticket_data.get('hallucination_beta')
            if hallucination_beta and hallucination_beta.get('severity') != 'High':
                # Remove Low/None severity hallucinations for non-GigaML orgs
                ticket_data.pop('hallucination_beta', None)
        
        return ticket_data

    def _count_unfiltered(self, index: str, org_id: str, filter_params: TicketFilter) -> int:
        """
        Count total tickets for pagination footer. If team_id is provided,
        constrain to agents in that team's templates; otherwise count whole index.
        """
        try:
            # If no team constraint, return full index count
            if not getattr(filter_params, 'team_id', None):
                return self.elastic_client.client.count(index=index)["count"]

            # Build a lightweight count query constrained by agent_ids in team
            team_agent_ids = list(Agent.objects.filter(
                agent_template__org_id=org_id,
                agent_template__team__id=filter_params.team_id
            ).values_list('id', flat=True))

            # Include tickets with no attached agent for all teams
            should_clauses = []
            if team_agent_ids:
                should_clauses.append({"terms": {"agent_id": team_agent_ids}})
            # Missing or null agent_id (exists == false)
            should_clauses.append({
                "bool": {
                    "must_not": {
                        "exists": {"field": "agent_id"}
                    }
                }
            })

            count_query = {
                "query": {
                    "bool": {
                        "should": should_clauses,
                        "minimum_should_match": 1
                    }
                }
            }
            response = self.elastic_client.client.count(index=index, body=count_query)
            return int(response.get('count', 0))
        except Exception as e:
            Backend.error(f"Error counting unfiltered tickets with team scope: {str(e)}")
            # Fallback to full count to avoid breaking UI
            try:
                return self.elastic_client.client.count(index=index)["count"]
            except Exception:
                return 0

    def _append_intent_filters(self, must_list: list, intents: Optional[List[str]] = None, sub_intents: Optional[List[str]] = None, intent_field: str = "intent") -> None:
        """Append intents and positional sub_intents filters to an ES bool.must list."""
        if intents:
            must_list.append({"terms": {intent_field: intents}})
        if sub_intents:
            for position, sub_intent in enumerate(sub_intents):
                level_field = f"subintent_levels.l{position + 1}"
                must_list.append({"term": {level_field: sub_intent}})
    
    def _get_field_name(self, org_id: str, field_name: str, ticket_medium: TicketMedium = TicketMedium.CHAT) -> str:
        if not self.elastic_client.is_zepto_org(org_id) or ticket_medium == TicketMedium.VOICE or ticket_medium == TicketMedium.EMAIL:
            return field_name
        else:
            return NORMAL_TICKET_TO_ZEPTO[field_name]
        
    def _get_non_ticket_reasons(self, org_id: str) -> List[str]:
        if not self.elastic_client.is_zepto_org(org_id):
            return []
        else:
            return ZEPTO_NON_TICKET_REASONS

    def get_fixed_interval(self, time_range: TimeRange) -> str:
        """
        Get the fixed interval for histogram aggregation based on time range.
        Includes small interval expansion to make sure all values are captured.
        
        Time ranges and intervals:
        - Last 1 Hour: show every 3 minutes
        - Last 6 Hours: show every 15 minutes  
        - Last 1 Day: show every 2 hours (changed from 1 hour)
        - Last 1 Week: show every morning and evening (12h)
        - Last Month: show every day
        - Custom: Apply rules based on duration
        """

        time_diff_in_ms = time_range.end_time - time_range.start_time
        ONE_HOUR_MS = 60 * 60 * 1000

        # Last 1 Hour: 20 periods = 3 minute intervals
        if time_diff_in_ms <= ONE_HOUR_MS * 1.5:
            return "3m"
        
        # Last 6 Hours: 15 minute intervals  
        if time_diff_in_ms <= ONE_HOUR_MS * 7:
            return "15m"  # Fixed the typo from "m" to "15m"

        # Last 1 Day: 2 hour intervals
        if time_diff_in_ms <= ONE_HOUR_MS * 25:
            return "2h"
        
        # Last 1 Week: 12 hour intervals (morning/evening)
        if time_diff_in_ms <= ONE_HOUR_MS * 24 * 8:
            return "1d"
        
        # Last 1 Month: 1 day intervals
        if time_diff_in_ms <= ONE_HOUR_MS * 24 * 32:
            return "1d"
        
        # For longer custom ranges, scale up intervals:
        
        # Up to 3 months: 3 day intervals
        if time_diff_in_ms <= ONE_HOUR_MS * 24 * 91:
            return "3d"
        
        # Up to 6 months: 1 week intervals
        if time_diff_in_ms <= ONE_HOUR_MS * 24 * 181:
            return "7d"
        
        # Up to 1 year: 2 week intervals
        if time_diff_in_ms <= ONE_HOUR_MS * 24 * 366:
            return "14d"
        
        # Over 1 year: 1 month intervals
        return "30d"

    def get_chat_tickets(self, org_id: str, filter_params: TicketFilter) -> GetTicketsResponse:
        """
        Get chat tickets based on filter parameters. This is the main method for retrieving tickets.

        Returns:
            TicketListResponse: List of tickets with pagination info
        """
        index: str = self.elastic_client.get_ticket_index(org_id)
        # print("--> Index is: ", index)

        if filter_params.sales_mode and not filter_params.resolution_statuses:
            return self._get_sales_mode_tickets(
                org_id,
                filter_params,
                self.get_chat_tickets,
                GetTicketsResponse,
            )

        # Use zepto query builder if we're querying zepto index
        query: dict = self._build_query(filter_params, org_id) if index != LEGACY_ZEPTO_INDEX else self._build_zepto_ticket_query(filter_params, org_id)
        # print("--> Query for chat tickets is: ", query)

        # Field filtering for performance optimization (skip for legacy zepto index)
        if index != LEGACY_ZEPTO_INDEX:
            if not filter_params.include_full_details:
                # Table view: minimal fields for performance
                query["_source"] = {"includes": TABLE_VIEW_CHAT_INCLUDES}
            elif org_id not in GIGAML_ORG_IDS:
                # Full details for customers: all non-sensitive fields
                query["_source"] = {"includes": FULL_VIEW_CHAT_INCLUDES}
            # else: GigaML internal - fetch all fields (no restriction)

        Backend.info(
            f"[get_chat_tickets] Elasticsearch query for index={index}, with query: {query}",
            api="get_chat_tickets"
        )
        response: dict = self.elastic_client.client.search(index=index, body=query)
        
        hits: dict = response.get('hits', {})
        total: int = hits.get('total', {}).get('value', 0)
        total_pages: int = -(-total // filter_params.items_per_page)  # Ceiling division
        
        if index != LEGACY_ZEPTO_INDEX:
            tickets: List[ChatTicket] = []
            for hit in hits.get("hits", []):
                try:
                    source = hit["_source"]
                    
                    # Extract agent_name from agent_config
                    agent_name = None
                    if "agent_config" in source:
                        try:
                            agent_config = clean_agent_config(source["agent_config"])
                            agent_name = agent_config.get("name")
                            source["agent_config"] = agent_config
                        except Exception as e:
                            print(f"Error processing agent_config: {str(e)}")
                            agent_name = None

                    # Add agent_name to source
                    source["agent_name"] = agent_name
                    
                    # Convert resolution status for chat tickets to only allow resolved, transferred, or abandoned
                    if "session_analysis" in source and source["session_analysis"] and "resolution_status" in source["session_analysis"]:
                        source["session_analysis"]["resolution_status"] = convert_resolution_status_value(source["session_analysis"]["resolution_status"], ResolutionStatusConversionMode.TICKETS)
                    
                    # Filter sensitive fields for non-GigaML orgs
                    source = self._filter_sensitive_fields(source, org_id)

                    if "messages" in source:
                        tool_logs_payload = None
                        if source.get("tool_logs_v2"):
                            tool_logs_payload = source["tool_logs_v2"]

                        if tool_logs_payload:
                            source["messages"] = self._match_logs_to_messages(
                                source["messages"], tool_logs_payload
                            )
                    
                    # Create ticket with all source fields
                    tickets.append(ChatTicket(**source))
                except Exception as e:
                    Backend.error(f"Error creating ChatTicket: {str(e)}, traceback: {traceback.format_exc()}")
                    # Continue processing other tickets
        else:
            tickets: List[ChatTicket] = []
            for hit in hits.get("hits", []):
                ticket = self._zepto_ticket_to_normal_ticket(hit)
                # Convert to dict, filter sensitive fields, then back to ChatTicket
                ticket_dict = ticket.model_dump()
                ticket_dict = self._filter_sensitive_fields(ticket_dict, org_id)
                tickets.append(ChatTicket(**ticket_dict))
        
        # Get the total unfiltered count (team-scoped if team_id provided)
        total_unfiltered = self._count_unfiltered(index=index, org_id=org_id, filter_params=filter_params)
        
        pagination: PaginationInfo = PaginationInfo(
            total=total,
            total_unfiltered=total_unfiltered,
            page=filter_params.page,
            items_per_page=filter_params.items_per_page,
            total_pages=total_pages,
            has_next=filter_params.page < total_pages,
            has_previous=filter_params.page > 1
        )
        
        return GetTicketsResponse(tickets=tickets, pagination=pagination)

    def get_voice_tickets(self, org_id: str, filter_params: TicketFilter) -> GetVoiceTicketsResponse:
        """
        Get voice tickets based on filter parameters. This is the main method for retrieving tickets.

        Returns:
            TicketListResponse: List of tickets with pagination info
        """
        try:
            index: str = self.elastic_client.get_voice_ticket_read_index(org_id)

            if filter_params.sales_mode and not filter_params.resolution_statuses:
                return self._get_sales_mode_tickets(
                    org_id,
                    filter_params,
                    self.get_voice_tickets,
                    GetVoiceTicketsResponse,
                )

            # TODO update query builder to support voice ticket or create new query builder for voice tickets
            query: dict = self._build_query(filter_params, org_id)

            # Field filtering for performance optimization
            if not filter_params.include_full_details:
                # Table view: minimal fields for performance
                query["_source"] = {"includes": TABLE_VIEW_VOICE_INCLUDES}
            elif org_id not in GIGAML_ORG_IDS:
                # Full details for customers: all non-sensitive fields
                query["_source"] = {"includes": FULL_VIEW_VOICE_INCLUDES}
            # else: GigaML internal - fetch all fields (no restriction)

            response: dict = self.elastic_client.client.search(index=index, body=query)
            
            hits: dict = response.get('hits', {})
            total: int = hits.get('total', {}).get('value', 0)
            total_pages: int = -(-total // filter_params.items_per_page)  # Ceiling division
            
            # Collect all unique experiment_ids from the tickets
            experiment_ids_in_tickets = set()
            for hit in hits.get("hits", []):
                source = hit["_source"]
                if 'experiment_id' in source and source['experiment_id']:
                    experiment_ids_in_tickets.add(source['experiment_id'])
            
            # Efficiently get experiment information for all experiment_ids found in tickets
            experiment_info_map = {}
            if experiment_ids_in_tickets:
                # Get all experiments and their groups in one query
                experiments = Experiment.objects.filter(
                    id__in=experiment_ids_in_tickets
                ).prefetch_related('experiment_groups__agent')
                
                for experiment in experiments:
                    experiment_info_map[experiment.id] = {
                        'name': experiment.name,
                        'groups': {}
                    }
                    for group in experiment.experiment_groups.all():
                        experiment_info_map[experiment.id]['groups'][group.agent.id] = {
                            'traffic_percentage': group.traffic_percentage
                        }
            
            # Process the results to extract agent_name
            tickets: List[VoiceTicket] = []
            for hit in hits.get("hits", []):
                try:
                    source = hit["_source"]
                    
                    # Get experiment information for this ticket
                    experiment_name = None
                    traffic_percentage = None
                    if source.get('experiment_id'):
                        experiment_id = source.get('experiment_id')
                        agent_id = source.get('agent_id')
                        if experiment_id in experiment_info_map and agent_id in experiment_info_map[experiment_id]['groups']:
                            experiment_name = experiment_info_map[experiment_id]['name']
                            traffic_percentage = experiment_info_map[experiment_id]['groups'][agent_id]['traffic_percentage']
                    
                    # Checking for agent configs in case it doesn't exist (old tickets)
                    agent_name = None
                    if "agent_config" in source:
                        agent_config = clean_agent_config(source["agent_config"])
                        agent_name = agent_config.get("name")
                        source["agent_config"] = agent_config

                    # Extract initialization_values from source (assume dict)
                    if "initialization_values" in source and source["initialization_values"] is None:
                        source["initialization_values"] = {}

                    # Initialize a default session_analysis if it doesn't exist
                    if "session_analysis" not in source or not source["session_analysis"]:
                        source["session_analysis"] = {
                            "sentiment": None,
                            "sentiment_reasoning": "",
                            "summary": "",
                            "tags": [],
                            "resolution_status": None,
                            "resolution_reasoning": [],
                            "transfer_summary": ""
                        }
                    # Extract sentiment from session analysis
                    elif "session_analysis" in source:
                        try:
                            session_analysis = source["session_analysis"]
                            if isinstance(session_analysis, str):
                                try:
                                    session_analysis = json.loads(session_analysis)
                                except:
                                    session_analysis = {}
                            
                            # Ensure all required fields exist
                            if not isinstance(session_analysis, dict):
                                session_analysis = {}
                            
                            if "sentiment" not in session_analysis:
                                session_analysis["sentiment"] = None
                            if "sentiment_reasoning" not in session_analysis:
                                session_analysis["sentiment_reasoning"] = ""
                            if "summary" not in session_analysis:
                                session_analysis["summary"] = ""
                            if "tags" not in session_analysis or session_analysis["tags"] is None:
                                session_analysis["tags"] = []
                            if "resolution_status" not in session_analysis:
                                session_analysis["resolution_status"] = None
                            if "resolution_reasoning" not in session_analysis:
                                session_analysis["resolution_reasoning"] = []
                            if "transfer_summary" not in session_analysis:
                                session_analysis["transfer_summary"] = ""
                            # Pass through extracted custom fields array if present
                            if "custom_fields" not in session_analysis or session_analysis["custom_fields"] is None:
                                session_analysis["custom_fields"] = []

                            source["session_analysis"] = session_analysis
                        except Exception as e:
                            print(f"Error processing session_analysis: {str(e)}")
                            source["session_analysis"] = {
                                "sentiment": None,
                                "sentiment_reasoning": "",
                                "summary": "",
                                "tags": [],
                                "resolution_status": None,
                                "resolution_reasoning": [],
                                "transfer_summary": "",
                                "custom_fields": []
                            }
                    
                    # Build ticket with all source fields and add agent_name
                    ticket_data = dict(source)
                    ticket_data["agent_name"] = agent_name
                    ticket_data["experiment_name"] = experiment_name
                    ticket_data["traffic_percentage"] = traffic_percentage
                    
                    # Filter sensitive fields for non-GigaML orgs
                    ticket_data = self._filter_sensitive_fields(ticket_data, org_id)
                    
                    # Ensure DWR field is included if it exists and normalize result to uppercase
                    if "dwr" in source and source["dwr"]:
                        dwr_data = source["dwr"]
                        if isinstance(dwr_data, dict) and "result" in dwr_data:
                            # Convert lowercase result from ES to uppercase for frontend
                            # Ensure result is a string before calling .upper()
                            result_value = dwr_data["result"]
                            if result_value is not None and isinstance(result_value, str):
                                dwr_data["result"] = result_value.upper()
                            elif result_value is not None:
                                # Convert non-string values to string and then uppercase
                                dwr_data["result"] = str(result_value).upper()
                        ticket_data["dwr"] = dwr_data

                    # Ensure is_outbound has a boolean value
                    if "is_outbound" not in ticket_data or ticket_data["is_outbound"] is None:
                        ticket_data["is_outbound"] = False
                    
                    # Convert failed or expired statuses
                    if "status" in ticket_data:
                        ticket_data["status"] = convert_status_value(ticket_data["status"])
                    
                    # Convert resolution status
                    if "resolution_status" in ticket_data["session_analysis"]:
                        ticket_data["session_analysis"]["resolution_status"] = convert_resolution_status_value(ticket_data["session_analysis"]["resolution_status"], ResolutionStatusConversionMode.TICKETS)
                    
                    # Ensure is_outbound has a boolean value
                    if "is_outbound" not in ticket_data or ticket_data["is_outbound"] is None:
                        ticket_data["is_outbound"] = False
                    
                    # Ensure repeat_session has a boolean value
                    if "repeat_session" not in ticket_data or ticket_data["repeat_session"] is None:
                        ticket_data["repeat_session"] = False
                    
                    # Ensure environment has a valid value, default to Environment.PROD
                    if "environment" not in ticket_data or not ticket_data["environment"]:
                        ticket_data["environment"] = Environment.PROD.value

                    # Match logs to messages using v2 if available, else legacy
                    if "messages" in ticket_data:
                        tool_logs_payload = None
                        if "tool_logs_v2" in ticket_data and ticket_data["tool_logs_v2"]:
                            tool_logs_payload = ticket_data["tool_logs_v2"]
                        elif "tool_logs" in ticket_data and ticket_data["tool_logs"]:
                            tool_logs_payload = ticket_data["tool_logs"]

                        if tool_logs_payload is not None:
                            ticket_data["messages"] = self._match_logs_to_messages(
                                ticket_data["messages"], tool_logs_payload
                            )
                    
                    # Try to create the ticket, but catch any validation errors
                    try:
                        tickets.append(VoiceTicket(**ticket_data))
                    except Exception as e:
                        Backend.error(f"Error creating VoiceTicket: {str(e)}, traceback: {traceback.format_exc()}")
                        # Continue processing other tickets
                except Exception as e:
                    Backend.error(f"Error processing hit: {str(e)}, traceback: {traceback.format_exc()}")
                    # Continue processing other hits

            # Get the total unfiltered count (team-scoped if team_id provided)
            total_unfiltered = self._count_unfiltered(index=index, org_id=org_id, filter_params=filter_params)
            
            pagination: PaginationInfo = PaginationInfo(
                total=total,
                total_unfiltered=total_unfiltered,
                page=filter_params.page,
                items_per_page=filter_params.items_per_page,
                total_pages=total_pages,
                has_next=filter_params.page < total_pages,
                has_previous=filter_params.page > 1
            )
            
            return GetVoiceTicketsResponse(tickets=tickets, pagination=pagination)
        except Exception as e:
            Backend.error(f"Error in get_voice_tickets: {str(e)}, traceback: {traceback.format_exc()}")
            # Return empty response instead of raising an exception
            return GetVoiceTicketsResponse(
                tickets=[],
                pagination=PaginationInfo(
                    total=0,
                    total_unfiltered=0,
                    page=filter_params.page,
                    items_per_page=filter_params.items_per_page,
                    total_pages=0,
                    has_next=False,
                    has_previous=False
                )
            )

    def _match_logs_to_messages(self, messages: List[dict], tool_logs: List[dict]) -> List[dict]:
        """
        Match tool logs to messages. We match based on ordering and matching outputs.
        """
        messages = messages.copy()
        
        t_pointer = 0  # Track which tool log to start searching from
        
        # Iterate through each message exactly once
        for m_index, message in enumerate(messages):
            # Skip non-tool messages
            if message["role"] != "tool":
                continue
            
            # Get message content
            message_text = ""
            if message.get("content") and len(message["content"]) > 0:
                message_text = message["content"][0].get("text", "")
            
            # Search for matching tool log starting from t_pointer
            for t_index in range(t_pointer, len(tool_logs)):
                tool_log = tool_logs[t_index]
                
                # Skip tool logs without output
                if tool_log.get("output") is None:
                    continue
                
                output_length = len(tool_log.get("output"))

                # Account for long tool calls where we add additional text to the beginning og the output    
                if tool_log.get("output") == message_text[-output_length:]:
                    messages[m_index]["logs"] = tool_log
                    # Update pointer so we don't match this tool log again
                    t_pointer = t_index + 1
                    break  # Move to next message
        
        # === New logic: insert initialization_code log as synthetic message ===
        # Check whether an initialization_code log is already attached to any tool message
        try:
            init_log_present = any(
                msg.get("role") == "tool" and msg.get("logs", {}).get("name") == "initialization_code"
                for msg in messages
            )

            if not init_log_present:
                for log in tool_logs:
                    if log.get("name") == "initialization_code":
                        synthetic_msg = {
                            "role": "tool",
                            "tool_call_id": "initialization_code",
                            "content": [{"type": "text", "text": log.get("output", "")}],
                            "tool_calls": None,
                            "timestamp": log.get("timestamp"),
                            "logs": log,
                            "ui_meta": {"synthetic": True, "log_type": "initialization_code"},
                        }
                        messages.insert(0, synthetic_msg)
                        break
        except Exception as e:
            Backend.error(f"Error attaching initialization_code logs: {e}")
        
        # === New logic: insert send_sms logs as synthetic messages ===
        try:
            TIME_THRESHOLD_MS = 3_000  # 3 seconds

            for log in tool_logs:
                if log.get("name") != "send_sms":
                    continue

                log_output = log.get("output")
                log_ts = log.get("timestamp")

                duplicate_found = False

                # Look for an existing tool message whose content matches and is close in time
                for msg in messages:
                    if msg.get("role") != "tool":
                        continue

                    # Extract text content from the message (first text chunk)
                    msg_output = None
                    if msg.get("content") and isinstance(msg["content"], list) and len(msg["content"]) > 0:
                        msg_output = msg["content"][0].get("text")

                    if msg_output != log_output:
                        continue  # Output mismatch

                    # If either timestamp is missing, treat as duplicate as we cannot verify distance
                    if log_ts is None or msg.get("timestamp") is None:
                        duplicate_found = True
                        break

                    if abs(log_ts - msg.get("timestamp")) <= TIME_THRESHOLD_MS:
                        duplicate_found = True
                        break

                if duplicate_found:
                    continue  # Skip synthetic insertion

                # Otherwise insert synthetic message chronologically
                synthetic_msg = {
                    "role": "tool",
                    "tool_call_id": f"send_sms_{log_ts or str(uuid.uuid4())}",
                    "content": [{"type": "text", "text": log_output or ""}],
                    "tool_calls": None,
                    "timestamp": log_ts,
                    "logs": log,
                    "ui_meta": {"synthetic": True, "log_type": "send_sms"},
                }

                # Determine insertion index based on timestamp
                insert_idx = len(messages)
                if log_ts is not None:
                    for idx, msg in enumerate(messages):
                        msg_ts = msg.get("timestamp")
                        if msg_ts is not None and msg_ts > log_ts:
                            insert_idx = idx
                            break

                messages.insert(insert_idx, synthetic_msg)
        except Exception as e:
            Backend.error(f"Error attaching send_sms logs: {e}")

        # Insert post_conversation_code log as synthetic message
        try:
            for log in tool_logs:
                if log.get("name") == "post_conversation_code":
                    synthetic_msg = {
                        "role": "tool",
                        "tool_call_id": "post_conversation_code",
                        "content": [],
                        "tool_calls": None,
                        "timestamp": log.get("timestamp"),
                        "logs": {
                            **log,
                            "output": log.get("output", "") or ""
                        },
                        "ui_meta": {"synthetic": True, "log_type": "post_conversation_code"},
                    }
                    # Insert at the end since post-conversation code runs after the conversation
                    messages.append(synthetic_msg)
                    break
        except Exception as e:
            Backend.error(f"Error attaching post_conversation_code logs: {e}")

        return messages

    def get_email_tickets(self, org_id: str, filter_params: TicketFilter) -> GetEmailTicketsResponse:
        """
        Get email tickets based on filter parameters. This is the main method for retrieving tickets.

        Returns:
            GetEmailTicketsResponse: List of tickets with pagination info
        """
        index: str = self.elastic_client.get_email_ticket_index(org_id)

        if filter_params.sales_mode and not filter_params.resolution_statuses:
            return self._get_sales_mode_tickets(
                org_id,
                filter_params,
                self.get_email_tickets,
                GetEmailTicketsResponse,
            )

        # Build email ticket query
        query: dict = self._build_query(filter_params, org_id)

        # Field filtering for performance optimization
        if not filter_params.include_full_details:
            # Table view: minimal fields for performance
            query["_source"] = {"includes": TABLE_VIEW_EMAIL_INCLUDES}
        elif org_id not in GIGAML_ORG_IDS:
            # Full details for customers: all non-sensitive fields
            query["_source"] = {"includes": FULL_VIEW_EMAIL_INCLUDES}
        # else: GigaML internal - fetch all fields (no restriction)

        response: dict = self.elastic_client.client.search(index=index, body=query)
        
        hits: dict = response.get('hits', {})
        total: int = hits.get('total', {}).get('value', 0)
        total_pages: int = -(-total // filter_params.items_per_page)  # Ceiling division
        
        tickets: List[EmailTicket] = []
        for hit in hits.get("hits", []):
            try:
                source = hit["_source"]
                
                # Extract agent_name from agent_config
                agent_name = None
                if "agent_config" in source:
                    try:
                        agent_config = source["agent_config"]
                        
                        # Clean agent config
                        agent_config = clean_agent_config(agent_config)
                        
                        if "name" in agent_config:
                            agent_name = agent_config["name"]
                        
                        source["agent_config"] = agent_config
                    except Exception as e:
                        print(f"Error processing agent_config: {str(e)}")
                        agent_name = None

                # Add agent_name to source
                source["agent_name"] = agent_name
                
                # Transform messages content structure
                if "messages" in source:
                    for message in source["messages"]:
                        if "content" in message and isinstance(message["content"], dict):
                            # Extract body from content dict and replace content with the string
                            message["content"] = message["content"].get("body", "")

                # Filter sensitive fields for non-GigaML orgs
                source = self._filter_sensitive_fields(source, org_id)

                tickets.append(EmailTicket(**source))
            except Exception as e:
                Backend.error(f"Error creating EmailTicket: {str(e)}, traceback: {traceback.format_exc()}")
                # Continue processing other tickets

        # Get the total unfiltered count (team-scoped if team_id provided)
        total_unfiltered = self._count_unfiltered(index=index, org_id=org_id, filter_params=filter_params)
        
        pagination: PaginationInfo = PaginationInfo(
            total=total,
            total_unfiltered=total_unfiltered,
            page=filter_params.page,
            items_per_page=filter_params.items_per_page,
            total_pages=total_pages,
            has_next=filter_params.page < total_pages,
            has_previous=filter_params.page > 1
        )
        
        return GetEmailTicketsResponse(tickets=tickets, pagination=pagination)

    def get_ticket_count_and_previous_count(
        self,
        org_id: str,
        ticket_medium: TicketMedium, 
        time_range: Optional[TimeRange] = None,
        count_of_field: CountOfField = CountOfField.TotalTickets,
        ticket_types: List[str] = None,
        status: Optional[List[str]] = None,
        agent_ids: Optional[List[str]] = None,
        intents: Optional[List[str]] = None,
        tags: Optional[List[str]] = None,
        sentiments: Optional[List[str]] = None,
        duration_range: Optional[DurationRange] = None,
        api_names: Optional[List[str]] = None,
        api_statuses: Optional[List[str]] = None,
        repeat_sessions: Optional[List[str]] = None,
        amazon_connects: Optional[List[str]] = None,
        call_mediums: Optional[List[str]] = None,
        resolution_statuses: Optional[List[str]] = None,
        experiment_ids: Optional[List[str]] = None,
        agent_versions: Optional[List[float]] = None,
        languages: Optional[List[str]] = None,
        sms_success: Optional[List[str]] = None,
        **kwargs
    ) -> Tuple[int, int]:
        """
        Get ticket count for current time range and the previous time range of equal duration.
        For example, if time range is last 7 days, this will return:
        - count for last 7 days (e.g., now-7d to now)
        - count for the 7 days before that (e.g., now-14d to now-7d)
        
        Args:
            org_id: Organization ID
            time_range: TimeRange object with start and end time in epoch milliseconds. If None, uses DEFAULT_TIME_RANGE
            count_of_field: Type of tickets to count (total, live, resolved, etc)
            
        Returns:
            Tuple of (current_count, previous_count)
        """
        # Use default time range if none provided
        time_range = time_range or DEFAULT_TIME_RANGE
        
        # Get current time range count
        current_count = self.get_ticket_count(
            org_id=org_id, 
            ticket_medium=ticket_medium,
            time_range=time_range, 
            count_of_field=count_of_field, 
            ticket_types=ticket_types,
            status=status,
            agent_ids=agent_ids,
            intents=intents,
            tags=tags,
            sentiments=sentiments,
            duration_range=duration_range,
            api_names=api_names,
            api_statuses=api_statuses,
            repeat_sessions=repeat_sessions,
            amazon_connects=amazon_connects,
            call_mediums=call_mediums,
            resolution_statuses=resolution_statuses,
            experiment_ids=experiment_ids,
            agent_versions=agent_versions,
            languages=languages,
            sms_success=sms_success,
            **kwargs
        )

        # Calculate previous time range
        # Duration is the difference between end and start time
        duration_ms = time_range.end_time - time_range.start_time
        
        # Previous range ends at start of current range
        previous_end_time = time_range.start_time
        
        # Previous range starts at duration before the current start
        previous_start_time = time_range.start_time - duration_ms
            
        previous_time_range = TimeRange(
            start_time=previous_start_time,
            end_time=previous_end_time
        )
        
        # Get previous time range count
        previous_count = self.get_ticket_count(
            org_id=org_id, 
            ticket_medium=ticket_medium,
            time_range=previous_time_range, 
            count_of_field=count_of_field, 
            ticket_types=ticket_types,
            status=status,
            agent_ids=agent_ids,
            intents=intents,
            tags=tags,
            sentiments=sentiments,
            duration_range=duration_range,
            api_names=api_names,
            api_statuses=api_statuses,
            repeat_sessions=repeat_sessions,
            amazon_connects=amazon_connects,
            call_mediums=call_mediums,
            resolution_statuses=resolution_statuses,
            experiment_ids=experiment_ids,
            agent_versions=agent_versions,
            languages=languages,
            **kwargs
        )

        print(f"--> Current count: {current_count}, Previous count: {previous_count}")
        
        return current_count, previous_count
    
    def get_ticket_avg_and_previous_avg(
        self,
        org_id: str,
        ticket_medium: TicketMedium, 
        time_range: Optional[TimeRange] = None,
        count_of_field: CountOfField = CountOfField.TotalTickets,
        field_to_avg: Optional[str] = None,
        ticket_types: List[str] = None,
        status: Optional[List[str]] = None,
        agent_ids: Optional[List[str]] = None,
        intents: Optional[List[str]] = None,
        tags: Optional[List[str]] = None,
        sentiments: Optional[List[str]] = None,
        duration_range: Optional[DurationRange] = None,
        api_names: Optional[List[str]] = None,
        api_statuses: Optional[List[str]] = None,
        repeat_sessions: Optional[List[str]] = None,
        amazon_connects: Optional[List[str]] = None,
        call_mediums: Optional[List[str]] = None,
        resolution_statuses: Optional[List[str]] = None,
        experiment_ids: Optional[List[str]] = None,
        agent_versions: Optional[List[float]] = None,
        sms_success: Optional[List[str]] = None,
        **kwargs
    ) -> Tuple[int, int]:
        """
        Get ticket count for current time range and the previous time range of equal duration.
        For example, if time range is last 7 days, this will return:
        - count for last 7 days (e.g., now-7d to now)
        - count for the 7 days before that (e.g., now-14d to now-7d)
        
        Args:
            org_id: Organization ID
            time_range: TimeRange object with start and end time in epoch milliseconds. If None, uses DEFAULT_TIME_RANGE
            count_of_field: Type of tickets to count (total, live, resolved, etc)
            
        Returns:
            Tuple of (current_count, previous_count)
        """

        # Use default time range if none provided
        time_range = time_range or DEFAULT_TIME_RANGE
        
        # Get current time range count
        current_avg = self.get_ticket_avg(
            org_id,
            ticket_medium,
            time_range,
            count_of_field,
            field_to_avg,
            ticket_types=ticket_types,
            status=status,
            agent_ids=agent_ids,
            intents=intents,
            tags=tags,
            sentiments=sentiments,
            duration_range=duration_range,
            api_names=api_names,
            api_statuses=api_statuses,
            repeat_sessions=repeat_sessions,
            amazon_connects=amazon_connects,
            call_mediums=call_mediums,
            resolution_statuses=resolution_statuses,
            experiment_ids=experiment_ids,
            agent_versions=agent_versions,
            sms_success=sms_success,
            **kwargs
        )

        # Calculate previous time range
        # Duration is the difference between end and start time
        duration_ms = time_range.end_time - time_range.start_time
        
        # Previous range ends at start of current range
        previous_end_time = time_range.start_time
        
        # Previous range starts at duration before the current start
        previous_start_time = time_range.start_time - duration_ms
            
        previous_time_range = TimeRange(
            start_time=previous_start_time,
            end_time=previous_end_time
        )
        
        # Get previous time range count
        previous_avg = self.get_ticket_avg(
            org_id,
            ticket_medium,
            previous_time_range,
            count_of_field,
            field_to_avg,
            ticket_types=ticket_types,
            status=status,
            agent_ids=agent_ids,
            intents=intents,
            tags=tags,
            sentiments=sentiments,
            duration_range=duration_range,
            api_names=api_names,
            api_statuses=api_statuses,
            repeat_sessions=repeat_sessions,
            amazon_connects=amazon_connects,
            call_mediums=call_mediums,
            resolution_statuses=resolution_statuses,
            experiment_ids=experiment_ids,
            agent_versions=agent_versions,
            sms_success=sms_success,
            **kwargs
        )

        print(f"--> Current avg: {current_avg}, Previous avg: {previous_avg}")
        
        return current_avg, previous_avg

    def _get_status_set(self, org_id: str, status_type: Literal["live", "resolved", "transferred"]) -> set[TicketStatus]:        
        if status_type == "live":
            return LIVE_STATUSES
        elif status_type == "resolved":
            return RESOLVED_STATUSES
        elif status_type == "transferred":
            return TRANSFERRED_STATUSES
        else:
            raise ValueError(f"Unknown status type: {status_type}")

    def get_ticket_count(
        self,
        org_id: str,
        ticket_medium: TicketMedium,
        time_range: Optional[TimeRange] = None, 
        count_of_field: CountOfField = CountOfField.TotalTickets,
        ticket_types: List[str] = None,
        status: Optional[List[str]] = None,
        agent_ids: Optional[List[str]] = None,
        intents: Optional[List[str]] = None,
        sub_intents: Optional[List[str]] = None,
        tags: Optional[List[str]] = None,
        sentiments: Optional[List[str]] = None,
        duration_range: Optional[DurationRange] = None,
        api_names: Optional[List[str]] = None,
        api_statuses: Optional[List[str]] = None,
        repeat_sessions: Optional[List[str]] = None,
        amazon_connects: Optional[List[str]] = None,
        call_mediums: Optional[List[str]] = None,
        resolution_statuses: Optional[List[str]] = None,
        experiment_ids: Optional[List[str]] = None,
        agent_versions: Optional[List[float]] = None,
        languages: Optional[List[str]] = None,
        sms_success: Optional[List[str]] = None,
        **kwargs
    ) -> int:
            
        index = self.elastic_client.get_read_index_by_ticket_medium(org_id, ticket_medium)
        print(f'index -> {index}')

        sentiment_field = 'session_analysis.sentiment'
        tag_field = 'session_analysis.tags'
        resolution_status_field = 'session_analysis.resolution_status'
        intent_field = 'intent'

        time_range = time_range or DEFAULT_TIME_RANGE

        base_must = [
            {
                "range": {
                    self._get_field_name(org_id, "created_at", ticket_medium): {
                        "gt": time_range.start_time,
                        "lte": time_range.end_time
                    }
                }
            }
        ]

        # Add ticket type filter
        if ticket_types:
            base_must.append({"terms": {"ticket_type": ticket_types}})

        # Add status filter
        if status:
            base_must.append({"terms": {"status": expand_status_values(status)}})

        # Add agent filter
        if agent_ids and ticket_medium != TicketMedium.EMAIL:
            base_must.append({"terms": {"agent_id": agent_ids}})

        # Add experiment ID filter
        if experiment_ids:
            base_must.append({"terms": {"experiment_id": experiment_ids}})

        # Add agent version filter
        if agent_versions:
            base_must.append({"terms": {"agent_version": [to_legacy_es_agent_version(v) for v in agent_versions]}})

        # Add intents/sub_intents filters
        self._append_intent_filters(base_must, intents=intents, sub_intents=sub_intents, intent_field=intent_field)

        # Add tags filter
        if tags:
            base_must.append({"terms": {tag_field: tags}})

        # Add sentiment filter
        if sentiments:
            base_must.append({"terms": {sentiment_field: sentiments}})
        
        # Custom fields (from kwargs: custom_fields={cf_id: [values]})
        custom_fields_map = kwargs.get('custom_fields')
        if custom_fields_map:
            for custom_field_id, selected_values in (custom_fields_map or {}).items():
                if not selected_values:
                    continue
                try:
                    cf_def = CustomFieldDefinition.objects.get(id=custom_field_id)
                except Exception:
                    continue
                cf_filter = cf_build_nested_filter(cf_def, selected_values)
                if cf_filter:
                    base_must.append(cf_filter)

        # Add resolution_status filter
        if resolution_statuses:
            # Handle missing values separately from explicit values
            full_resolution_status_values = expand_resolution_status_values(resolution_statuses, ResolutionStatusConversionMode.CHARTS)
            should_conditions = []
            
            # Add explicit values
            explicit_values = [v for v in full_resolution_status_values if v != ResolutionStatus.NULL_OR_MISSING]
            if explicit_values:
                should_conditions.append({
                    "terms": {
                        resolution_status_field: explicit_values
                    }
                })
            
            # Add missing values condition if NULL_OR_MISSING is in the expanded values
            if ResolutionStatus.NULL_OR_MISSING in full_resolution_status_values:
                should_conditions.append({
                    "bool": {
                        "must_not": {
                            "exists": {
                                "field": resolution_status_field
                            }
                        }
                    }
                })
            
            if should_conditions:
                base_must.append({
                    "bool": {
                        "should": should_conditions,
                        "minimum_should_match": 1
                    }
                })

        # Add repeat sessions filter
        if repeat_sessions:
            # Convert string values to booleans (consistent with _build_query method)
            # Ensure all values are strings before calling .lower()
            bool_values = [v.lower() == 'true' for v in repeat_sessions]
            if bool_values:
                base_must.append({"terms": {"repeat_session": bool_values}})

        # Add amazon connects filter
        if amazon_connects:
            truthy = any(str(v).lower() == "true" for v in amazon_connects)
            falsy = any(str(v).lower() == "false" for v in amazon_connects)
            if truthy:
                base_must.append({"term": {"initialization_values.is_amazon_connect": "true"}})
            if falsy:
                base_must.append({"bool": {"must_not": {"term": {"initialization_values.is_amazon_connect": "true"}}}})
        
        # Language filter        
        if languages:
            should_lang: List[dict] = []
            for lang in languages:
                should_lang.extend(self._language_queries(lang))
            if should_lang:
                base_must.append({
                    "bool": {
                        "should": should_lang,
                        "minimum_should_match": 1,
                    }
                })

        # SMS success filter
        if sms_success:
            sms_filters = []
            for success_status in sms_success:
                sms_filters.append({
                    "nested": {
                        "path": "tool_logs_v2",
                        "query": {
                            "bool": {
                                "must": [
                                    {"term": {"tool_logs_v2.name": "send_sms"}},
                                    {"term": {"tool_logs_v2.success": True if success_status.lower() == "true" else False }}
                                ]
                            }
                        }
                    }
                })
            
            if sms_filters:
                base_must.append({
                    "bool": {
                        "should": sms_filters,
                        "minimum_should_match": 1
                    }
                })

        # Add call_mediums filter
        if call_mediums:
            base_must.append({"terms": {"call_medium": call_mediums}})

        # Add API names filter
        if api_names:
            base_must.append({
                "nested": {
                    "path": "api_metrics",
                    "query": {
                        "terms": {"api_metrics.name": api_names}
                    }
                }
            })

        # Add API statuses filter
        if api_statuses:
            base_must.append({
                "nested": {
                    "path": "api_metrics",
                    "query": {
                        "terms": {"api_metrics.status": api_statuses}
                    }
                }
            })

        # DWR filters
        # dwr_exists: treat True as exists, False as must_not exists
        dwr_exists = kwargs.get('dwr_exists')
        if dwr_exists:
            truthy = any(str(v).lower() == 'true' for v in dwr_exists)
            falsy = any(str(v).lower() == 'false' for v in dwr_exists)
            if truthy:
                base_must.append({"exists": {"field": "dwr"}})
            if falsy:
                base_must.append({"bool": {"must_not": {"exists": {"field": "dwr"}}}})

        dwr_results = kwargs.get('dwr_results')
        if dwr_results:
            # Ensure all values are strings before calling .lower()
            lowercase_results = []
            for r in dwr_results:
                if r is not None:
                    lowercase_results.append(str(r).lower())
            if lowercase_results:
                base_must.append({"terms": {"dwr.result": lowercase_results}})

        dwr_capture_methods = kwargs.get('dwr_capture_methods')
        if dwr_capture_methods:
            base_must.append({"terms": {"dwr.capture_method": dwr_capture_methods}})

        dwr_question_asked = kwargs.get('dwr_question_asked')
        if dwr_question_asked:
            truthy = any(str(v).lower() == 'true' for v in dwr_question_asked)
            falsy = any(str(v).lower() == 'false' for v in dwr_question_asked)
            if truthy and not falsy:
                base_must.append({"term": {"dwr.question_asked": True}})
            elif falsy and not truthy:
                base_must.append({
                    "bool": {
                        "should": [
                            {"term": {"dwr.question_asked": False}},
                            {"bool": {"must_not": {"exists": {"field": "dwr"}}}}
                        ]
                    }
                })

        has_human_transcript = kwargs.get('has_human_transcript')
        if has_human_transcript is True:
            base_must.append({"exists": {"field": "human_transcript"}})
        elif has_human_transcript is False:
            base_must.append({"bool": {"must_not": {"exists": {"field": "human_transcript"}}}})

        # Outbound/inbound filter (voice-only; accepts [bool])
        if ticket_medium == TicketMedium.VOICE:
            is_outbound = kwargs.get('is_outbound')
            if isinstance(is_outbound, (list, tuple)) and len(is_outbound) == 1 and isinstance(is_outbound[0], bool):
                direction = is_outbound[0]
                if direction is True:
                    base_must.append({"term": {"is_outbound": True}})
                elif direction is False:
                    # Inbound semantics: NOT outbound => (is_outbound == false) OR (field missing)
                    base_must.append({
                        "bool": {
                            "should": [
                                {"term": {"is_outbound": False}},
                                {"bool": {"must_not": {"exists": {"field": "is_outbound"}}}}
                            ],
                            "minimum_should_match": 1
                        }
                    })

        # Add hallucination severity filter
        hallucination_severity = kwargs.get('hallucination_severity')
        if hallucination_severity and len(hallucination_severity) > 0:
            hallucination_field = "hallucination_beta.severity"
            filter_clause = {
                "terms": {
                    hallucination_field: hallucination_severity
                }
            }
            Backend.info(f"[get_ticket_count] Adding hallucination filter: {filter_clause}")
            base_must.append(filter_clause)

        # Add reasons filter
        reasons = kwargs.get('reasons')
        if reasons and len(reasons) > 0:
            reason_field = "reason"
            filter_clause = {
                "terms": {
                    reason_field: reasons
                }
            }
            Backend.info(f"[get_ticket_count] Adding reasons filter: {filter_clause}")
            base_must.append(filter_clause)

        # Add high latency filter if provided
        high_latency = kwargs.get('high_latency')
        if high_latency:
            Backend.info("[get_ticket_count] Adding high latency script filter")
            base_must.append({"script": {"script": HIGH_LATENCY_SCRIPT}})

        # Team scoping: constrain to agents belonging to team if team_id provided
        team_id = kwargs.get('team_id')
        if team_id:
            try:
                team_agent_ids = list(Agent.objects.filter(
                    agent_template__org_id=org_id,
                    agent_template__team__id=team_id
                ).values_list('id', flat=True))
                
                if team_agent_ids:
                    # Only show tickets from agents in this team
                    base_must.append({"terms": {"agent_id": team_agent_ids}})
                    Backend.info(f"[get_ticket_count] Team scoping applied: team_id={team_id}, agent_count={len(team_agent_ids)}")
                else:
                    # Team has no agents - return zero results by adding impossible filter
                    base_must.append({"match_none": {}})
                    Backend.info(f"[get_ticket_count] Team has no agents: team_id={team_id}")
            except Exception as e:
                Backend.error(f"Error applying team scoping in get_ticket_count: {str(e)}")

        # Add duration range filter if provided
        query = {
            "query": {
                "bool": {
                    "must": base_must,
                    "must_not": [
                        {"term": {"reason": reason}} for reason in self._get_non_ticket_reasons(org_id)
                    ]
                }
            }
        }

        response = self.elastic_client.client.count(index=index, body=query)
        count = response['count']
        return count

    def _build_query(self, filter_params: TicketFilter, org_id: str) -> dict:
        # Work on a deep copy to avoid mutating caller's filter object
        filter_params = filter_params.model_copy(deep=True)

        must_conditions = []
        id_keyword_rewritten = False

        # Simple server-side rewrite
        try:
            if filter_params.keywords and len(filter_params.keywords) == 1:
                raw_kw = str(filter_params.keywords[0]).strip()
                if raw_kw:
                    lkw = raw_kw.lower()
                    if filter_params.ticket_medium == TicketMedium.VOICE:
                        # Consider common voice ID prefixes and UUID-like tokens
                        looks_like_uuid = raw_kw.count('-') >= 3 and len(raw_kw) >= 20
                        if (
                            lkw.startswith("call-")
                            or lkw.startswith("room_")
                            or lkw.startswith("external_conversation_")
                            or lkw.startswith("outbound-")
                            or looks_like_uuid
                        ):
                            filter_params.conversation_ids = [raw_kw]
                            filter_params.keywords = []
                            id_keyword_rewritten = True
                    elif filter_params.ticket_medium == TicketMedium.CHAT:
                        # Chat conversation_ids are often raw UUIDs
                        looks_like_uuid_chat = raw_kw.count('-') >= 3 and len(raw_kw) >= 20
                        if lkw.startswith("conversation_") or looks_like_uuid_chat:
                            filter_params.conversation_ids = [raw_kw]
                            filter_params.keywords = []
                            id_keyword_rewritten = True
        except Exception:
            # Non-fatal: fall back to keyword behavior if anything goes wrong
            pass

        if filter_params.duration_range is not None and filter_params.duration_range.max != 0:
            min_duration = filter_params.duration_range.min
            max_duration = filter_params.duration_range.max
            
            # Get field name once
            duration_field = self._get_field_name(org_id, "duration_seconds", filter_params.ticket_medium)

            range_query = {"range": {duration_field: {}}}
            
            # Only add min if it's valid
            if min_duration is not None and min_duration != float('inf'):
                range_query["range"][duration_field]["gte"] = int(min_duration * 60)
            
            # Only add max if it's valid    
            if max_duration is not None and max_duration != float('inf'):
                range_query["range"][duration_field]["lte"] = int(max_duration * 60)
            
            # Only add the query if we have either min or max
            if range_query["range"][duration_field]:
                must_conditions.append(range_query)

        # --- 1) Collect MUST filters ---
        if filter_params.ticket_types:
            must_conditions.append({"terms": {"ticket_type": filter_params.ticket_types}})

        if filter_params.versions:
            must_conditions.append({"terms": {"agent_version": [to_legacy_es_agent_version(v) for v in filter_params.versions]}})

        # Add repeat sessions filter
        if filter_params.repeat_sessions:
            # Convert string values to booleans
            # Ensure all values are strings before calling .lower()
            bool_values = [v.lower() == 'true' for v in filter_params.repeat_sessions]
            must_conditions.append({"terms": {"repeat_session": bool_values}})

        # Add amazon connects filter
        if filter_params.amazon_connects:
            truthy = any(str(v).lower() == "true" for v in filter_params.amazon_connects)
            falsy = any(str(v).lower() == "false" for v in filter_params.amazon_connects)
            if truthy:
                must_conditions.append({"term": {"initialization_values.is_amazon_connect": "true"}})
            if falsy:
                must_conditions.append({"bool": {"must_not": {"term": {"initialization_values.is_amazon_connect": "true"}}}})

        # Add call medium filter
        if filter_params.call_mediums:
            must_conditions.append({"terms": {"call_medium": filter_params.call_mediums}})

        if filter_params.time_range and not id_keyword_rewritten:
            must_conditions.append({
                "range": {
                    "created_at": {
                        "gte": filter_params.time_range.start_time,
                        "lte": filter_params.time_range.end_time
                    }
                }
            })

        # Signals filter removed

        # To number filter
        if filter_params.to_numbers:
            must_conditions.append({
                "terms": {
                    "to_number": filter_params.to_numbers
                }
            })

        # Groups filter
        if filter_params.ticket_medium == TicketMedium.EMAIL and filter_params.groups:
            must_conditions.append({
                "terms": {
                    "group": filter_params.groups
                }
            })

        # Sentiments and Reasons - Support optional OR logic for QA use case
        sentiment_field = 'session_analysis.sentiment'
        reason_field = 'reason'

        # Check if we should use OR logic between sentiments and reasons (opt-in for QA)
        use_sentiment_or_reasons = getattr(filter_params, 'use_sentiment_or_reasons', False)

        if use_sentiment_or_reasons and filter_params.sentiments and filter_params.reasons:
            # Use OR logic: sentiment OR reason (for QA Poor Performance filter)
            should_conditions = []
            should_conditions.append({
                "terms": {
                    sentiment_field: filter_params.sentiments
                }
            })
            should_conditions.append({
                "terms": {
                    reason_field: filter_params.reasons
                }
            })

            must_conditions.append({
                "bool": {
                    "should": should_conditions,
                    "minimum_should_match": 1
                }
            })
        else:
            # Default AND logic (existing behavior for all non-QA queries)
            if filter_params.sentiments:
                must_conditions.append({
                    "terms": {
                        sentiment_field: filter_params.sentiments
                    }
                })
            
            if filter_params.reasons:
                must_conditions.append({
                    "terms": {
                        reason_field: filter_params.reasons
                    }
                })

        # Resolution status filter
        resolution_status_field = 'session_analysis.resolution_status'
        if filter_params.resolution_statuses:
            must_conditions.append({
                "terms": {
                    resolution_status_field: expand_resolution_status_values(filter_params.resolution_statuses, ResolutionStatusConversionMode.TICKETS)
                }
            })

        # DWR result filter - handle case insensitive matching
        if hasattr(filter_params, 'dwr_results') and filter_params.dwr_results:
            # Convert filter values to lowercase since ES stores them in lowercase
            # Ensure all values are strings before calling .lower()
            lowercase_results = []
            for r in filter_params.dwr_results:
                if r is not None:
                    lowercase_results.append(str(r).lower())
            if lowercase_results:
                must_conditions.append({
                    "terms": {"dwr.result": lowercase_results}
                })

        # DWR capture method filter
        if hasattr(filter_params, 'dwr_capture_methods') and filter_params.dwr_capture_methods:
            must_conditions.append({
                "terms": {"dwr.capture_method": filter_params.dwr_capture_methods}
            })

        # Outbound/inbound filter (voice-only; accepts [bool])
        if filter_params.ticket_medium == TicketMedium.VOICE and getattr(filter_params, 'is_outbound', None) is not None:
            io = filter_params.is_outbound
            if isinstance(io, (list, tuple)) and len(io) == 1 and isinstance(io[0], bool):
                # True => explicit outbound only
                if io[0] is True:
                    must_conditions.append({"term": {"is_outbound": True}})
                elif io[0] is False:
                    # Inbound semantics: NOT outbound => (is_outbound == false) OR (field missing)
                    must_conditions.append({
                        "bool": {
                            "should": [
                                {"term": {"is_outbound": False}},
                                {"bool": {"must_not": {"exists": {"field": "is_outbound"}}}}
                            ],
                            "minimum_should_match": 1
                        }
                    })

        # Intent field resolution
        intent_field = 'intent'

        # Sub-intents filter (positional) – reuse same logic as get_ticket_count
        self._append_intent_filters(must_conditions, intents=filter_params.intents, sub_intents=filter_params.sub_intents, intent_field=intent_field)

        # Languages filter
        if hasattr(filter_params, 'languages') and filter_params.languages:
            lang_should: List[dict] = []
            for lang in filter_params.languages:
                lang_should.extend(self._language_queries(lang))

            if lang_should:
                must_conditions.append({
                    "bool": {
                        "should": lang_should,
                        "minimum_should_match": 1,
                    }
                })

        # Tags filter
        tag_field = 'session_analysis.tags'
        if filter_params.tags:
            must_conditions.append({
                "terms": {
                    tag_field: filter_params.tags
                }
            })

        # Human transcript filter
        has_human_transcript = getattr(filter_params, 'has_human_transcript', None)
        if has_human_transcript is True:
            must_conditions.append({"exists": {"field": "human_transcript"}})
        elif has_human_transcript is False:
            must_conditions.append({"bool": {"must_not": {"exists": {"field": "human_transcript"}}}})

        # Custom fields filter (nested under session_analysis.custom_fields)
        if filter_params.custom_fields:
            for custom_field_id, selected_values in filter_params.custom_fields.items():
                if not selected_values:
                    continue
                try:
                    cf_def = CustomFieldDefinition.objects.get(id=custom_field_id)
                except Exception:
                    continue
                cf_filter = cf_build_nested_filter(cf_def, selected_values)
                if cf_filter:
                    must_conditions.append(cf_filter)

        # SMS success filter
        if filter_params.sms_success:
            sms_filters = []
            for success_status in filter_params.sms_success:
                sms_filters.append({
                    "nested": {
                        "path": "tool_logs_v2",
                        "query": {
                            "bool": {
                                "must": [
                                    {"term": {"tool_logs_v2.name": "send_sms"}},
                                    {"term": {"tool_logs_v2.success": True if success_status.lower() == "true" else False }}
                                ]
                            }
                        }
                    }
                })
            
            if sms_filters:
                must_conditions.append({
                    "bool": {
                        "should": sms_filters,
                        "minimum_should_match": 1
                    }
                })

        # Add API names filter
        if filter_params.api_names:
            api_name_filters = []
            for api_name in filter_params.api_names:
                api_name_filters.append({
                    "nested": {
                        "path": "api_metrics",
                        "query": {
                            "term": {
                                "api_metrics.name": api_name
                            }
                        }
                    }
                })
            if api_name_filters:
                must_conditions.append({"bool": {"should": api_name_filters}})

        # Add API statuses filter
        if filter_params.api_statuses:
            api_status_filters = []
            for api_status in filter_params.api_statuses:
                api_status_filters.append({
                    "nested": {
                        "path": "api_metrics",
                        "query": {
                            "term": {
                                "api_metrics.status": api_status
                            }
                        }
                    }
                })
            if api_status_filters:
                must_conditions.append({"bool": {"should": api_status_filters}})

        # Add API duration bucket filter
        if filter_params.api_duration_bucket:
            duration_filters = []
            for bucket in filter_params.api_duration_bucket:
                if bucket == APIDurationBucket.LESS_THAN_200MS:
                    duration_filters.append({
                        "nested": {
                            "path": "api_metrics",
                            "query": {
                                "range": {
                                    "api_metrics.duration_ms": {
                                        "lt": 200
                                    }
                                }
                            }
                        }
                    })
                elif bucket == APIDurationBucket.GREATER_THAN_1000MS:
                    duration_filters.append({
                        "nested": {
                            "path": "api_metrics",
                            "query": {
                                "range": {
                                    "api_metrics.duration_ms": {
                                        "gte": 1000
                                    }
                                }
                            }
                        }
                    })
                else:
                    # Parse the range from the bucket name (e.g., "100-200ms")
                    start, end = bucket.split("-")
                    start = int(start)
                    end = int(end.replace("ms", ""))
                    duration_filters.append({
                        "nested": {
                            "path": "api_metrics",
                            "query": {
                                "range": {
                                    "api_metrics.duration_ms": {
                                        "gte": start,
                                        "lt": end
                                    }
                                }
                            }
                        }
                    })
            if duration_filters:
                must_conditions.append({"bool": {"should": duration_filters}})

        # Team scoping: if team_id provided, constrain to agents belonging to templates in that team
        constrained_agent_ids: Optional[set[str]] = None
        if getattr(filter_params, 'team_id', None):
            try:
                team_template_agent_ids = Agent.objects.filter(
                    agent_template__org_id=org_id,
                    agent_template__team__id=filter_params.team_id
                ).values_list('id', flat=True)
                constrained_agent_ids = set(str(aid) for aid in team_template_agent_ids)
            except Exception as e:
                Backend.error(f"Error constraining by team_id in tickets query: {str(e)}")

        # Agent filtering - handle both agent_ids and agents parameters
        agent_ids_to_filter = set()
        
        # Add any directly specified agent_ids
        if filter_params.agent_ids:
            agent_ids_to_filter.update(filter_params.agent_ids)
        
        # Add agent_ids from agents parameter (which now contains template IDs)
        if filter_params.agents:
            template_ids = []
            for agent in filter_params.agents:
                if isinstance(agent, dict) and 'agent_id' in agent:
                    template_ids.append(agent['agent_id'])
                elif hasattr(agent, 'agent_id'):
                    template_ids.append(agent.agent_id)
            
            if template_ids:
                agents = Agent.objects.filter(
                    agent_template_id__in=template_ids,
                    agent_template__org_id=org_id
                )
                agent_ids_to_filter.update(agent.id for agent in agents)
        
        # Intersect with team constraint if present
        if constrained_agent_ids is not None:
            if not agent_ids_to_filter:
                agent_ids_to_filter = constrained_agent_ids
            else:
                agent_ids_to_filter = agent_ids_to_filter.intersection(constrained_agent_ids)

        # Build agent constraint when team scoping is present: include unassigned tickets for all teams
        if constrained_agent_ids is not None:
            should_clauses = []
            if agent_ids_to_filter:
                should_clauses.append({"terms": {"agent_id": list(agent_ids_to_filter)}})
            # Also include tickets where agent_id is missing or null
            should_clauses.append({
                "bool": {
                    "must_not": {"exists": {"field": "agent_id"}}
                }
            })
            must_conditions.append({
                "bool": {
                    "should": should_clauses,
                    "minimum_should_match": 1
                }
            })
        else:
            # No team scoping; if explicit agent_ids filter provided, apply directly
            if agent_ids_to_filter:
                must_conditions.append({"terms": {"agent_id": list(agent_ids_to_filter)}})

        # Experiment filtering - find agents that are part of the specified experiments
        experiment_id_field = 'experiment_id'
        if filter_params.experiment_ids:
            must_conditions.append({
                "terms": {
                    experiment_id_field: filter_params.experiment_ids
                }
            })

        # Keep conversation_ids as exact match search
        if filter_params.conversation_ids:
            if filter_params.ticket_medium == TicketMedium.VOICE:
                # Allow searching by either call_id or external_conversation_id
                must_conditions.append({
                    "bool": {
                        "should": [
                            {"terms": {"call_id": filter_params.conversation_ids}},
                            {"terms": {"external_conversation_id": filter_params.conversation_ids}},
                        ],
                        "minimum_should_match": 1,
                    }
                })
            else:
                # email ticket conversation_ids are numbers, convert them to integers
                conversation_ids = []
                for conversation_id in filter_params.conversation_ids:
                    if conversation_id.isdigit():
                        conversation_ids.append(int(conversation_id))
                    else:
                        conversation_ids.append(conversation_id)
                must_conditions.append({"terms": {"conversation_id": conversation_ids}})
        
        # --- 3) Collect SHOULD filters for keywords (nested) ---
        if filter_params.keywords:
            keywords_should_conditions = []
            for keyword in filter_params.keywords:
                if filter_params.ticket_medium == TicketMedium.EMAIL:
                    # Search in message content for email tickets
                    keywords_should_conditions.extend([
                        {
                            "nested": {
                                "path": "messages",
                                "query": {
                                    "bool": {
                                        "should": [
                                            # Support both legacy Zendesk body payloads and newer text payloads.
                                            {"match_phrase_prefix": {"messages.content.text": str(keyword).lower()}},
                                            {"match_phrase_prefix": {"messages.content.body": str(keyword).lower()}},
                                        ]
                                    }
                                }
                            }
                        },
                        # Also search non-nested fields
                        {"wildcard": {"subject": f"*{keyword}*"}},
                    ])
                elif filter_params.ticket_medium == TicketMedium.CHAT:
                    # Search in message content for chat tickets
                    keywords_should_conditions.append({
                        "nested": {
                            "path": "messages",
                            "query": {
                                "match_phrase_prefix": {
                                    "messages.content.text": keyword
                                }
                            }
                        }
                    })
                elif filter_params.ticket_medium == TicketMedium.VOICE:
                    # Search in message content for voice tickets
                    keywords_should_conditions.append({
                        "nested": {
                            "path": "messages",
                            "query": {
                                "match_phrase_prefix": {
                                    "messages.content.text": keyword
                                }
                            }
                        }
                    })
                    # If keyword starts with "+", also search in from_number and to_number
                    if str(keyword).startswith("+"):
                        keywords_should_conditions.extend([
                            {"wildcard": {"from_number": {"value": f"*{keyword}*"}}},
                            {"wildcard": {"to_number": {"value": f"*{keyword}*"}}}
                        ])
            # Add the combined keyword conditions to must_conditions
            if keywords_should_conditions:
                must_conditions.append({
                    "bool": {
                        "should": keywords_should_conditions,
                        "minimum_should_match": 1
                    }
                })

        if filter_params.status:
            must_conditions.append({"terms": {"status": expand_status_values(filter_params.status)}})

        # Note: reasons filter is handled earlier with sentiment OR logic support

        # Add hallucination severity filter
        if filter_params.hallucination_severity and len(filter_params.hallucination_severity) > 0:
            hallucination_field = "hallucination_beta.severity"
            must_conditions.append({
                "terms": {
                    hallucination_field: filter_params.hallucination_severity
                }
            })

        # Add environment filter
        if filter_params.environments:
            must_conditions.append({
                "terms": {
                    "environment": filter_params.environments
                }
            })

        # Add range filters for call quality metrics
        self._add_direct_range_filters(must_conditions, filter_params, org_id)

        if not filter_params.ticket_set_id and (filter_params.ticket_medium == TicketMedium.CHAT or filter_params.ticket_medium == TicketMedium.VOICE):
            # Ensure the document has at least one message (any role)
            must_conditions.append({
                "nested": {
                    "path": "messages",
                    "query": {"exists": {"field": "messages.timestamp"}}
                }
            })

        # Add high latency filter if provided
        if hasattr(filter_params, 'high_latency') and filter_params.high_latency:
            must_conditions.append({"script": {"script": HIGH_LATENCY_SCRIPT}})

        # --- 2) Collect SHOULD filters for notes ---
        notes_should_conditions = []
        if filter_params.notes:
            for note in filter_params.notes:
                notes_should_conditions.append({"match_phrase": {"notes": note}})
                notes_should_conditions.append({"match": {"notes": note}})

        # --- 3) Build final bool query with must/should ---
        bool_query = {}

        if must_conditions:
            bool_query["must"] = must_conditions

        # If we have notes, add them as top-level should
        # so we need "minimum_should_match": 1 across them.
        # We can also combine them with other shoulds if needed.
        should_conditions = []

        # 4a) Add the notes-based should conditions if any
        if notes_should_conditions:
            should_conditions.extend(notes_should_conditions)

        if should_conditions:
            bool_query["should"] = should_conditions
            bool_query["minimum_should_match"] = 1

        # --- 5) Handle keyword searches separately from time range filtering ---
        if filter_params.keywords:
            # Create a query that searches keywords without time constraints
            # but still applies other filters (like time range) to the results
            keyword_query = {
                "bool": {
                    "should": []
                }
            }
            
            # Add keyword conditions for non-message fields (not constrained by time)
            for keyword in filter_params.keywords:
                if filter_params.ticket_medium == TicketMedium.VOICE:
                    # Search call_id and external_conversation_id without time constraints
                    keyword_query["bool"]["should"].extend([
                        {"wildcard": {"call_id": {"value": f"*{keyword}*"}}},
                        {"wildcard": {"external_conversation_id": {"value": f"*{keyword}*"}}}
                    ])
                    # If keyword starts with "+", also search in from_number and to_number
                    if str(keyword).startswith("+"):
                        keyword_query["bool"]["should"].extend([
                            {"wildcard": {"from_number": {"value": f"*{keyword}*"}}},
                            {"wildcard": {"to_number": {"value": f"*{keyword}*"}}}
                        ])
                elif filter_params.ticket_medium == TicketMedium.EMAIL:
                    # Search non-message fields without time constraints
                    keyword_query["bool"]["should"].extend([
                        {"wildcard": {"conversation_id": f"*{keyword}*"}}
                    ])
                else:
                    # Search conversation_id without time constraints
                    keyword_query["bool"]["should"].append({
                        "wildcard": {"conversation_id": {"value": f"*{keyword}*"}}
                    })
            
            # If we have other conditions, combine them
            if bool_query:
                final_query = {
                    "bool": {
                        "should": [
                            {"bool": bool_query},  # All existing conditions including time range
                            keyword_query  # Keyword search without time constraints
                        ],
                        "minimum_should_match": 1
                    }
                }
            else:
                final_query = keyword_query
        else:
            # No keywords, use the existing query structure
            if not bool_query:
                final_query = {"match_all": {}}
            else:
                final_query = {"bool": bool_query}

        # --- 6) Construct final top-level query with pagination/sort ---
        sort_config = []
        sort_field = filter_params.sort_by

        if sort_field == "random":
            sort_config.append({
                "_script": {
                    "type": "number",
                    "script": "Math.random()",
                    "order": "asc"
                }
            })

        elif sort_field == "session_analysis.sentiment":
            sentiment_sort_field = 'session_analysis.sentiment'
            sort_config.append({
                sentiment_sort_field: {"order": filter_params.sort_order}
            })
        elif sort_field in ["group", "session_analysis.resolution_status"]:
            sort_config.append({
                sort_field: {"order": filter_params.sort_order}
            })
        else:
            sort_config.append({
                sort_field: {"order": filter_params.sort_order}
            })

        # --- 6) Construct final top-level query with pagination/sort ---
        query = {
            "from": (filter_params.page - 1) * filter_params.items_per_page,
            "size": filter_params.items_per_page,
            "sort": sort_config,
            "query": final_query,
        } 
        return query
    
    def _add_direct_range_filters(self, must_conditions: list, filter_params: TicketFilter, org_id: str) -> None:
        """
        Handle direct range filters that might be passed in the filter_params.
        This handles cases where table view filters are converted to TicketFilter parameters.
        """
        # Check if any call quality metrics fields are present in the filter_params
        # Map underscore field names to actual Elasticsearch field names
        call_quality_field_mapping = {
            'call_quality_metrics_e2e_avg_e2e': 'call_quality_metrics.e2e.avg_e2e',
            'call_quality_metrics_e2e_p95_e2e': 'call_quality_metrics.e2e.p95_e2e',
            'call_quality_metrics_llm_avg_ttft': 'call_quality_metrics.llm.avg_ttft',
            'call_quality_metrics_llm_p95_ttft': 'call_quality_metrics.llm.p95_ttft',
            'call_quality_metrics_llm_avg_ttlt': 'call_quality_metrics.llm.avg_ttlt',
            'call_quality_metrics_llm_avg_tps': 'call_quality_metrics.llm.avg_tps',
            'call_quality_metrics_llm_avg_tts': 'call_quality_metrics.llm.avg_tts',
        }
                
        for underscore_field, es_field in call_quality_field_mapping.items():
            # Check if this field exists as an attribute on filter_params
            if hasattr(filter_params, underscore_field):
                field_values = getattr(filter_params, underscore_field, [])
                if field_values and len(field_values) > 0:
                    range_conditions = []
                    
                    for value in field_values:
                        if isinstance(value, str) and ':' in value:
                            operator, val = value.split(':', 1)
                            try:
                                numeric_val = float(val)
                                
                                if operator == 'lte':
                                    range_condition = {"range": {es_field: {"lte": numeric_val}}}
                                    range_conditions.append(range_condition)
                                elif operator == 'gte':
                                    range_condition = {"range": {es_field: {"gte": numeric_val}}}
                                    range_conditions.append(range_condition)
                                elif operator == 'lt':
                                    range_condition = {"range": {es_field: {"lt": numeric_val}}}
                                    range_conditions.append(range_condition)
                                elif operator == 'gt':
                                    range_condition = {"range": {es_field: {"gt": numeric_val}}}
                                    range_conditions.append(range_condition)
                                else:
                                    Backend.warning(f"Unknown range operator: {operator} for field {es_field}", api="get_voice_tickets")
                            except ValueError:
                                Backend.warning(f"Invalid numeric value: {val} for field {es_field}", api="get_voice_tickets")
                        else:
                            # If it's not a range operator, treat as exact match
                            term_condition = {"term": {es_field: value}}
                            range_conditions.append(term_condition)
                    
                    if range_conditions:
                        if len(range_conditions) == 1:
                            must_conditions.append(range_conditions[0])
                        else:
                            # Multiple conditions for the same field - use AND semantics
                            # Append each condition directly to must_conditions so all bounds must be satisfied
                            must_conditions.extend(range_conditions)
    
    def _build_zepto_ticket_query(self, filter_params: TicketFilter, org_id: str) -> dict:
        """
        Builds an Elasticsearch query for the 'prod-zepto-tickets' index
        based on the given TicketFilter.
        """
        must_conditions = []

        if filter_params.duration_range is not None and filter_params.duration_range.max != 0:
            min_duration = filter_params.duration_range.min
            max_duration = filter_params.duration_range.max
            
            # Get field name once
            duration_field = self._get_field_name(org_id, "duration_seconds", filter_params.ticket_medium)
            
            range_query = {"range": {duration_field: {}}}
            
            # Only add min if it's valid
            if min_duration is not None and min_duration != float('inf'):
                range_query["range"][duration_field]["gte"] = int(min_duration * 60)
            
            # Only add max if it's valid    
            if max_duration is not None and max_duration != float('inf'):
                range_query["range"][duration_field]["lte"] = int(max_duration * 60)
            
            # Only add the query if we have either min or max
            if range_query["range"][duration_field]:
                must_conditions.append(range_query)

        if filter_params.time_range:
            must_conditions.append({
                "range": {
                    "created_time": {
                        "gte": filter_params.time_range.start_time,
                        "lte": filter_params.time_range.end_time
                    }
                }
            })

        if filter_params.ticket_types:
            must_conditions.append({"terms": {"ticket_type": filter_params.ticket_types}})

        if filter_params.versions:
            must_conditions.append({"terms": {"agent_version": [to_legacy_es_agent_version(v) for v in filter_params.versions]}})

        # Keep conversation_ids as exact match search
        if filter_params.conversation_ids:
            if filter_params.ticket_medium == TicketMedium.VOICE:
                # Allow searching by either call_id or external_conversation_id
                must_conditions.append({
                    "bool": {
                        "should": [
                            {"terms": {"call_id": filter_params.conversation_ids}},
                            {"terms": {"external_conversation_id": filter_params.conversation_ids}},
                        ],
                        "minimum_should_match": 1,
                    }
                })
            else:
                must_conditions.append({"terms": {"ticket_id": filter_params.conversation_ids}})

        # --- Add keyword search for message content ---
        if filter_params.keywords:
            keywords_should_conditions = []
            for keyword in filter_params.keywords:
                # Search in conversation history message field directly (not nested)
                keywords_should_conditions.extend([
                    # Use match_phrase_prefix for text fields (title, content)
                    # This allows partial phrase matching like "new t" matching "new test"
                    {"match_phrase_prefix": {"conversation_history.message": keyword.lower()}}
                ])
                    
                # Also search ticket_id
                keywords_should_conditions.append({
                    "wildcard": {
                        "ticket_id": {
                            "value": f"*{keyword}*"
                        }
                    }
                })

            # Add the combined keyword conditions to must_conditions
            must_conditions.append({
                "bool": {
                    "should": keywords_should_conditions,
                    "minimum_should_match": 1
                }
            })

        if filter_params.agent_ids:
            # Not used in zepto index
            pass

        if filter_params.status:
            must_conditions.append({"terms": {"status": filter_params.status}})

        # Signals filter removed

        # Add reasons filter (zepto doesn't use sentiment/reasons OR logic)
        if filter_params.reasons:
            must_conditions.append({"terms": {"reason": filter_params.reasons}})

        if filter_params.ticket_medium == 'chat':
            must_conditions.append({
                "bool": {
                    "must": [
                        {
                            "exists": {
                                "field": "conversation_history.message"
                            }
                        },
                        {
                            "bool": {
                                "must_not": {
                                "term": {
                                    "conversation_history.message": ""
                                }
                                }
                            }
                        }
                    ]
                }
            })

        if filter_params.notes:
            should_conditions = []
            for note in filter_params.notes:
                # A match_phrase query for "hello world" would only match documents containing exactly "...hello world..." 
                # in that order.
                should_conditions.append({
                    "match_phrase": {"remark": note}
                })
                # A match query for "hello world" would find any document containing both "hello" and "world," 
                # even if they aren't adjacent (like "...hello there, world...").
                should_conditions.append({
                    "match": {"remark": note}
                })

            if filter_params.notes:
                must_conditions.append({
                    "bool": {
                        "should": should_conditions,
                        "minimum_should_match": 1
                    }
                })
                
        sort_config = []

        sort_field = self._get_field_name(org_id, filter_params.sort_by, filter_params.ticket_medium)
        sort_config.append({
            sort_field: {"order": filter_params.sort_order}
        })


        query = {
            "from": (filter_params.page - 1) * filter_params.items_per_page,
            "size": filter_params.items_per_page,
            "sort": sort_config
        }

        # Construct the final query
        if must_conditions:
            query["query"] = {"bool": {"must": must_conditions}}
        else:
            query["query"] = {"match_all": {}}

        #must not conditions - for zepto tickets
        must_not_conditions = [
            {"term": {"reason": reason}} for reason in ZEPTO_NON_TICKET_REASONS
        ]
        if must_not_conditions:
            query["query"]["bool"]["must_not"] = must_not_conditions

        return query


    def _zepto_ticket_to_normal_ticket(self, hit: dict) -> ChatTicket:
        """
        Convert a zepto ticket to a normal ticket.
        """
        
        # Get the first hit from the response
        source = hit['_source']
        ticket_id: int = source['ticket_id'] # maps to conversation_id
        created_time: int = source['created_time'] # maps to created_at
        finished_time: int = source.get('finished_time', 0) # maps to finished_at
        reason: str = source.get('reason', '') # same in new index
        remark: str = source.get('remark', '') # maps to notes
        status: str = source.get('status', '') # same in new index
        # signals removed
        ticket_type: str = source.get('ticket_type', '') # same in new index
        resolution_time: int = source.get('resolution_time', 0) # maps to duration_seconds
        conversation_history: list[dict] = source.get('conversation_history', []) # maps to messages
        agent_id: str = source.get('support_agent_id', '') # maps to agent_id

        if len(conversation_history) > 0:
            customer_id: int = conversation_history[0]['cmId']
            customer_name: str = conversation_history[0]['senderName']
        else:
            customer_id: int = 0
            customer_name: str = ''

        _formatted_messages: List[OpenAIMessage] = []

        for raw_message in conversation_history:
            if 'url' in raw_message and 'mime' in raw_message:
                #changed the view here
                try:
                    valid_json = json.loads(raw_message['message'])
                    raw_message['message'] = [{'url': message['url']} for message in valid_json]
                except:
                    #we are preprocessing images in modal before pushing it (temp patch for old tickets)
                    raw_message['message'] = [{'url': raw_message['url']}]
            role, content, images = self._get_role_and_content(
                sender_name=raw_message['senderName'],
                customer_name=customer_name,
                message=raw_message['message']
            )
            #when initializing chat history, we will not have any tool calls
            if images:
                #user message contains only images in this case
                content = images
            _formatted_messages.append(OpenAIMessage(role=role, content=content).model_dump())


        # Create Ticket object
        ticket = ChatTicket(
            agent_id=agent_id,
            agent_config={},  # Not implemented for zepto
            agent_version=0.0,  # Not implemented for zepto
            created_at=created_time,
            conversation_id=ticket_id,
            ticket_type=ticket_type,
            messages=_formatted_messages,
            finished_at=finished_time,
            duration_seconds=resolution_time,
            status=status,
            reason=reason,
            notes=remark,
        )
        
        return ticket


    def _get_role_and_content(self, sender_name: str, customer_name: str, message: Union[str, List[Dict[str, Any]]]) -> Tuple[str, str, Optional[List[ImageInput]]]:
        images: List[OpenAIUrl] = []
        content = message if isinstance(message, str) else ""
        # Determine the role based on sender's name
        if sender_name.lower() == customer_name.lower():
            role = "user"
            if type(message) == list:
                images = [
                    ImageInput(
                        type="image_url",
                        image_url=OpenAIUrl(url=(image_dict['url']))
                    )
                    for image_dict in message
                ]

        elif sender_name.lower() in ['chatbot', 'zepto support', 'website']:
            role = "assistant"

        else:
            role = "assistant"
        return role, content, images

       
    def __test_only_create_ticket(self, org_id: str, ticket_input: ChatTicket) -> _TicketCreationResponse:
        """
        Create a new ticket in Elasticsearch.

        Args:
            org_id: Organization ID
            ticket_input: Validated TicketInput model

        Returns:
            TicketCreationResponse: Response containing creation result or error
        """

        # mapping = {
        #     "mappings": {
        #         "properties": {
        #             "agent_id": { "type": "keyword" },
        #             "agent_config": { "type": "text"},
        #             "agent_version": { "type": "float" },
        #             "conversation_id": { "type": "keyword" },
        #             "created_at": { "type": "date", "format": "epoch_millis" },
        #             "finished_at": { "type": "date", "format": "epoch_millis" },
        #             "duration_seconds": { "type": "float" },
        #             "ticket_type": { "type": "keyword" },
        #             "reason": { "type": "keyword" },
        #             "notes": { "type": "keyword" },
        #             "status": { "type": "keyword" },
        #             "messages": {
        #                 "type": "nested",  # Nested type for a list of messages
        #                 "properties": {
        #                     "content": { "type": "object", "dynamic": True },  # Accept any type of content without indexing
        #                     "role": { "type": "keyword" },
        #                     "tool_call_id": { "type": "keyword" },  # Tool call ID
        #                     # IMPORTANT: Elastic can only store 1000 unique schemas in dynamic fields
        #                     # so we need to be careful about what we put in 'tool_calls'
        #                     "tool_calls": { "type": "object", "dynamic": True }, # Dynamic can store any object or list
        #                     "timestamp": { "type": "date", "format": "epoch_millis" }  # Timestamp
        #                 }
        #             }
        #         }
        #     }
        # } 
        # # elastic_client.create_index(org_id, ElasticIndexPrefix.TICKETS, mapping)

        index = self.elastic_client.get_ticket_index(org_id)
        document_payload = ticket_input.model_dump()
        if document_payload.get("agent_config") is None:
            document_payload["agent_config"] = {}
        if document_payload.get("agent_version") is not None:
            document_payload["agent_version"] = to_legacy_es_agent_version(document_payload["agent_version"])

        response = self.elastic_client.client.index(
            index=index,
            document=document_payload,
            id=ticket_input.conversation_id,
            refresh=True
        )
        return _TicketCreationResponse(
            id=response["_id"],
            result=response["result"]
        )

    def get_ticket_types(self, org_id: str, ticket_medium: TicketMedium, time_range: Optional[TimeRange] = None) -> List[AggregationItem]:
        index = self.elastic_client.get_read_index_by_ticket_medium(org_id, ticket_medium)

        SIX_MONTHS_AGO_IN_MS = get_current_timestamp_ms() - 6 * 30 * 24 * 60 * 60 * 1000

        # Use 6 months as default time range
        default_time_range = TimeRange(
            start_time=SIX_MONTHS_AGO_IN_MS,
            end_time=get_current_timestamp_ms()
        )

        time_range = time_range or default_time_range

        query = {
            "size": 0,
            "query": {
                "bool": {
                    "must": [
                        {
                            "range": {
                                self._get_field_name(org_id, "created_at", ticket_medium): {
                                    "gte": time_range.start_time,
                                    "lte": time_range.end_time
                                }
                            }
                        }
                    ], 
                    "must_not": [   
                        {"term": {"reason": reason}} for reason in self._get_non_ticket_reasons(org_id)
                    ]
                }
            }
        }

        # Add aggregations based on ticket medium
        query["aggs"] = {
            "ticket_types": {
                "terms": {
                    "field": "ticket_type",
                    "size": 100
                }
            }
        }


        response = self.elastic_client.client.search(index=index, body=query)
        buckets = response.get("aggregations", {}).get("ticket_types", {}).get("buckets", [])
        return [AggregationItem(name=str(bucket["key"]), value=bucket["doc_count"]) for bucket in buckets]

    def _get_ticket_counts_by_agent(
        self, 
        org_id: str, 
        agent_ids: List[str], 
        ticket_medium: Optional[TicketMedium] = None
    ) -> Dict[str, int]:
        """
        Get ticket counts grouped by agent_id.
        
        Args:
            org_id: Organization ID
            agent_ids: List of agent IDs to get counts for
            ticket_medium: Optional ticket medium (CHAT, VOICE, EMAIL). If None, queries both CHAT and VOICE.
        
        Returns:
            Dict mapping agent_id to ticket count
        """
        if not agent_ids:
            return {}
        
        # Build aggregation query - reusing pattern from get_ticket_count
        query = {
            "size": 0,
            "query": {
                "bool": {
                    "must": [
                        {"terms": {"agent_id": agent_ids}}
                    ],
                    "must_not": [
                        {"term": {"reason": reason}} for reason in self._get_non_ticket_reasons(org_id)
                    ]
                }
            },
            "aggs": {
                "agent_counts": {
                    "terms": {
                        "field": "agent_id",
                        "size": len(agent_ids)
                    }
                }
            }
        }
        
        # Determine which indices to query
        if ticket_medium:
            indices = [self.elastic_client.get_read_index_by_ticket_medium(org_id, ticket_medium)]
        else:
            # Query both CHAT and VOICE if ticket_medium is not specified
            indices = [
                self.elastic_client.get_read_index_by_ticket_medium(org_id, TicketMedium.CHAT),
                self.elastic_client.get_read_index_by_ticket_medium(org_id, TicketMedium.VOICE)
            ]
        
        # Query all indices in a single call (Elasticsearch supports multi-index search)
        try:
            index_str = ",".join(indices)
            response = self.elastic_client.client.search(index=index_str, body=query)
            buckets = response.get("aggregations", {}).get("agent_counts", {}).get("buckets", [])
            
            # Build result dict
            agent_counts = {str(bucket["key"]): bucket["doc_count"] for bucket in buckets}
        except Exception as e:
            Backend.error(f"Error querying ticket counts from indices {indices}: {str(e)}, traceback: {traceback.format_exc()}")
            agent_counts = {}
        
        # Ensure all agent_ids are in the result (with 0 if not found)
        return {agent_id: agent_counts.get(agent_id, 0) for agent_id in agent_ids}

    def _get_unique_agent_ids_and_names(self, org_id: str, ticket_medium: TicketMedium, team_id: Optional[str] = None) -> List[Dict[str, str]]:
        """
        Get unique agent template IDs and names from the ticket index.
        First gets all agent IDs from tickets, then maps them to their templates.

        Args:
            org_id: Organization ID
            ticket_medium: Type of ticket (chat, voice, email)
            team_id: Optional team ID to filter agents by team

        Returns:
            List[Dict[str, str]]: List of dicts with agent_id (template ID) and agent_name (template name)
        """
        index = self.elastic_client.get_read_index_by_ticket_medium(org_id, ticket_medium)

        # Get unique agent IDs from tickets
        agent_ids_query = {
            "size": 0,
            "aggs": {
                "unique_agent_ids": {
                    "terms": {
                        "field": "agent_id",
                        "size": 1000
                    }
                }
            }
        }

        # Apply team filter to ES query if team_id provided
        if team_id:
            try:
                team_agent_ids = list(Agent.objects.filter(
                    agent_template__org_id=org_id,
                    agent_template__team__id=team_id
                ).values_list('id', flat=True))

                if team_agent_ids:
                    # Add query filter to only get agent IDs that belong to this team
                    agent_ids_query["query"] = {
                        "terms": {"agent_id": [str(aid) for aid in team_agent_ids]}
                    }
                else:
                    # Team has no agents, return empty list
                    return []
            except Exception as e:
                Backend.error(f"Error applying team filter in _get_unique_agent_ids_and_names: {str(e)}")

        agent_ids_response = self.elastic_client.client.search(index=index, body=agent_ids_query)
        
        # Extract agent IDs from tickets
        agent_ids = [b["key"] for b in agent_ids_response.get('aggregations', {}).get('unique_agent_ids', {}).get('buckets', [])]
        
        
        # Get all agents that appear in tickets and their templates
        agent_filters = {
            'id__in': agent_ids,
            'agent_template__org_id': org_id,
        }
        if team_id:
            agent_filters['agent_template__team__id'] = team_id

        agents = Agent.objects.filter(**agent_filters).select_related('agent_template').distinct('agent_template')

        # Map to unique template IDs and names
        unique_templates = [
            {
                "agent_id": agent.agent_template.id,  # Use template ID
                "agent_name": agent.agent_template.name  # Use template name
            }
            for agent in agents
        ]

        return unique_templates

    def get_chat_ticket_attributes(self, org_id: str, team_id: Optional[str] = None) -> GetChatTicketAttributesResponse:
        """
        Get chat ticket attributes.

        Returns:
            GetChatTicketAttributesResponse: List of ticket attributes
        """
        index: str = self.elastic_client.get_read_index_by_ticket_medium(org_id, TicketMedium.CHAT)
        
        query: dict = self._build_chat_ticket_attributes_query(org_id)
        # If team_id provided, restrict aggregations to tickets from agents in that team
        if team_id:
            try:
                team_agent_ids = list(Agent.objects.filter(
                    agent_template__org_id=org_id,
                    agent_template__team__id=team_id
                ).values_list('id', flat=True))
                should_clauses = []
                if team_agent_ids:
                    should_clauses.append({"terms": {"agent_id": team_agent_ids}})
                # Include tickets with no attached agent
                should_clauses.append({
                    "bool": {
                        "must_not": {"exists": {"field": "agent_id"}}
                    }
                })
                query = {
                    **query,
                    "query": {
                        "bool": {
                            "should": should_clauses,
                            "minimum_should_match": 1
                        }
                    }
                }
            except Exception as e:
                Backend.error(f"Error applying team filter to chat attributes: {str(e)}")
        response: dict = self.elastic_client.client.search(index=index, body=query)

        # Get unique agent IDs and names
        unique_agents = self._get_unique_agent_ids_and_names(org_id, TicketMedium.CHAT, team_id)
        
        aggregations = response.get('aggregations', {})

        # Gather custom fields available for filtering (ORG/TEAM/TEMPLATE/AGENT visible)
        start_time = time.perf_counter()
        custom_fields_options = self._get_custom_field_filter_options(org_id, team_id)
        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
        Backend.info(
            f"_get_custom_field_filter_options completed in {duration_ms}ms (org_id={org_id}, team_id={team_id}, custom_fields_count={len(custom_fields_options)})"
        )

        return GetChatTicketAttributesResponse(
            unique_status=[convert_status_value(b["key"]) for b in aggregations.get('unique_status', {}).get('buckets', [])],
            unique_versions = sorted([v for v in (decimal_to_integer_version(b["key"]) for b in aggregations.get('unique_versions', {}).get('buckets', [])) if v is not None], reverse=True),
            unique_reason=[b["key"] for b in aggregations.get('unique_reason', {}).get('buckets', [])],
            unique_ticket_type=[b["key"] for b in aggregations.get('unique_ticket_type', {}).get('buckets', [])],
            
            unique_agents=unique_agents,
            unique_sentiments=[b["key"] for b in aggregations.get('unique_sentiments', {}).get('buckets', [])],
            unique_intents=[b["key"] for b in aggregations.get('unique_intents', {}).get('buckets', [])],
            unique_environments=[b["key"] for b in aggregations.get('unique_environments', {}).get('buckets', [])],
            unique_tags=[b["key"] for b in aggregations.get('unique_tags', {}).get('buckets', [])],
            unique_resolution_statuses=list({convert_resolution_status_value(b["key"], ResolutionStatusConversionMode.TICKETS) for b in aggregations.get('unique_resolution_statuses', {}).get('buckets', [])}),
            custom_fields=custom_fields_options,
        )

    def get_voice_ticket_attributes(self, org_id: str, team_id: Optional[str] = None) -> GetVoiceTicketAttributesResponse:
        """
        Get voice ticket attributes.

        Returns:
            GetVoiceTicketAttributesResponse: List of ticket attributes
        """
        # TODO Comment it back out before merging
        # org_id = "b9e7b5e3-33da-4b9f-9c08-a68e7c801ba0"
        # team_id = None
        index: str = self.elastic_client.get_read_index_by_ticket_medium(org_id, TicketMedium.VOICE)
        
        query: dict = self._build_voice_ticket_attributes_query(org_id)
        # If team_id provided, restrict aggregations to tickets from agents in that team
        if team_id:
            try:
                team_agent_ids = list(Agent.objects.filter(
                    agent_template__org_id=org_id,
                    agent_template__team__id=team_id
                ).values_list('id', flat=True))
                should_clauses = []
                if team_agent_ids:
                    should_clauses.append({"terms": {"agent_id": team_agent_ids}})
                # Include tickets with no attached agent
                should_clauses.append({
                    "bool": {
                        "must_not": {"exists": {"field": "agent_id"}}
                    }
                })
                query = {
                    **query,
                    "query": {
                        "bool": {
                            "should": should_clauses,
                            "minimum_should_match": 1
                        }
                    }
                }
            except Exception as e:
                Backend.error(f"Error applying team filter to voice attributes: {str(e)}")

        response: dict = self.elastic_client.client.search(index=index, body=query)

        # Start timing for all post-ES operations
        total_start_time = time.perf_counter()

        # Get unique agent IDs and names using the reusable method
        start_time = time.perf_counter()
        unique_agents = self._get_unique_agent_ids_and_names(org_id, TicketMedium.VOICE, team_id)
        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
        Backend.info(f"_get_unique_agent_ids_and_names completed in {duration_ms}ms (org_id={org_id}, team_id={team_id}, count={len(unique_agents)})")

        # Get active experiments for the specific ticket medium
        start_time = time.perf_counter()

        # Single query to get all active experiments (both in groups and as control)
        # Uses Q objects to combine both conditions efficiently
        experiments_query = Experiment.objects.filter(
            Q(
                # Experiments where agents are in experiment groups
                experiment_groups__agent__agent_template__org_id=org_id,
                experiment_groups__agent__agent_template__agent_type=TicketMedium.VOICE.upper()
            ) | Q(
                # Experiments where agent is the control
                control__agent_template__org_id=org_id,
                control__agent_template__agent_type=TicketMedium.VOICE.upper()
            ),
            status__in=[ExperimentStatus.RUNNING, ExperimentStatus.INACTIVE]
        ).distinct().only('id', 'name')  # Only fetch needed fields

        # If team filter is provided, narrow down to experiments for that team
        if team_id:
            experiments_query = experiments_query.filter(
                Q(experiment_groups__agent__agent_template__team_id=team_id) |
                Q(control__agent_template__team_id=team_id)
            )

        # Build experiment list directly from query (no intermediate set needed)
        unique_experiments = [
            {
                'experiment_id': exp.id,
                'experiment_name': exp.name
            }
            for exp in experiments_query
        ]

        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
        Backend.info(f"Fetched and built unique_experiments (optimized) in {duration_ms}ms (org_id={org_id}, team_id={team_id}, count={len(unique_experiments)})")
        
        # Extract buckets from aggregations
        aggregations = response.get('aggregations', {})

        # Gather custom fields available for filtering (ORG/TEAM/TEMPLATE/AGENT visible)
        start_time = time.perf_counter()
        custom_fields_options = self._get_custom_field_filter_options(org_id, team_id)
        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
        Backend.info(
            f"_get_custom_field_filter_options completed in {duration_ms}ms (org_id={org_id}, team_id={team_id}, custom_fields_count={len(custom_fields_options)})"
        )

        # Log total time for all post-ES operations
        total_duration_ms = round((time.perf_counter() - total_start_time) * 1000, 2)
        Backend.info(f"Total post-ES operations completed in {total_duration_ms}ms (org_id={org_id}, team_id={team_id})")

        return GetVoiceTicketAttributesResponse(
            unique_status=list({convert_status_value(b["key"]) for b in aggregations.get('unique_status', {}).get('buckets', [])}),
            unique_versions = sorted([v for v in (decimal_to_integer_version(b["key"]) for b in aggregations.get('unique_versions', {}).get('buckets', [])) if v is not None], reverse=True),
            unique_reason=[b["key"] for b in aggregations.get('unique_reason', {}).get('buckets', [])],
            
            unique_sentiments=[b["key"] for b in aggregations.get('unique_sentiments', {}).get('buckets', [])],
            unique_intents=[b["key"] for b in aggregations.get('unique_intents', {}).get('buckets', [])],
            unique_sub_intents=[b["key"] for b in aggregations.get('unique_sub_intents', {}).get('buckets', [])],
            unique_tags=[b["key"] for b in aggregations.get('unique_tags', {}).get('buckets', [])],
            unique_to_numbers=[b["key"] for b in aggregations.get('unique_to_numbers', {}).get('buckets', [])],
            unique_api_names=[b["key"] for b in aggregations.get('unique_api_names', {}).get('names', {}).get('buckets', [])],
            unique_api_statuses=[b["key"] for b in aggregations.get('unique_api_statuses', {}).get('statuses', {}).get('buckets', [])],
            unique_repeat_sessions=["True", "False"],
            unique_call_mediums=[b["key"] for b in aggregations.get('unique_call_mediums', {}).get('buckets', [])],
            unique_resolution_statuses=list({convert_resolution_status_value(b["key"], ResolutionStatusConversionMode.TICKETS) for b in aggregations.get('unique_resolution_statuses', {}).get('buckets', [])}),
            unique_languages=[lang for lang, bucket in aggregations.get('unique_languages', {}).get('buckets', {}).items() if bucket.get('doc_count',0) > 0],
            unique_experiments=unique_experiments,
            unique_agents=unique_agents,
            unique_sms_success=["True", "False"],
            unique_amazon_connects=["True", "False"] if any(
                bucket.get('doc_count', 0) > 0 
                for bucket in aggregations.get('unique_amazon_connects', {}).get('buckets', {}).values()
            ) else [],
            unique_environments=[b["key"] for b in aggregations.get('unique_environments', {}).get('buckets', [])],
            # Convert lowercase DWR results from ES to uppercase for frontend
            unique_dwr_results=[b["key"].upper() if b["key"] and isinstance(b["key"], str) else b["key"] for b in aggregations.get('unique_dwr_results', {}).get('buckets', [])],
            unique_dwr_capture_methods=[b["key"] for b in aggregations.get('unique_dwr_capture_methods', {}).get('buckets', [])],
            custom_fields=custom_fields_options,
        )

    def get_email_ticket_attributes(self, org_id: str, team_id: Optional[str] = None) -> GetEmailTicketAttributesResponse:
        """
        Get email ticket attributes.

        Returns:
            GetEmailTicketAttributesResponse: List of email ticket attributes
        """
        # TODO comment out before merging
        # org_id = "c76962a7-0ccb-4921-921d-47308d379166"
        index: str = self.elastic_client.get_read_index_by_ticket_medium(org_id, TicketMedium.EMAIL)
        query: dict = self._build_email_ticket_attributes_query()
        # If team_id provided, restrict aggregations to tickets from agents in that team
        if team_id:
            try:
                team_agent_ids = list(Agent.objects.filter(
                    agent_template__org_id=org_id,
                    agent_template__team__id=team_id
                ).values_list('id', flat=True))
                should_clauses = []
                if team_agent_ids:
                    should_clauses.append({"terms": {"agent_id": team_agent_ids}})
                # Include tickets with no attached agent
                should_clauses.append({
                    "bool": {
                        "must_not": {"exists": {"field": "agent_id"}}
                    }
                })
                query = {
                    **query,
                    "query": {
                        "bool": {
                            "should": should_clauses,
                            "minimum_should_match": 1
                        }
                    }
                }
            except Exception as e:
                Backend.error(f"Error applying team filter to email attributes: {str(e)}")
        response: dict = self.elastic_client.client.search(index=index, body=query)

        # Get unique agent names using the reusable method
        unique_agents = self._get_unique_agent_ids_and_names(org_id, TicketMedium.EMAIL, team_id)
        
        # Extract buckets from aggregations
        aggregations = response.get('aggregations', {})
        return GetEmailTicketAttributesResponse(
            unique_status=[b["key"] for b in aggregations.get('unique_status', {}).get('buckets', [])],
            unique_versions = sorted([v for v in (decimal_to_integer_version(b["key"]) for b in aggregations.get('unique_versions', {}).get('buckets', [])) if v is not None], reverse=True),
            unique_reason=[b["key"] for b in aggregations.get('unique_reason', {}).get('buckets', [])],
            unique_ticket_type=[b["key"] for b in aggregations.get('unique_ticket_type', {}).get('buckets', [])],
            
            unique_groups=[b["key"] for b in aggregations.get('unique_groups', {}).get('buckets', [])],
            unique_agents=unique_agents
        )


    def _get_custom_field_filter_options(self, org_id: str, team_id: Optional[str] = None) -> List:
        """Return filterable custom fields visible to the user based on scope (ORG/TEAM/TEMPLATE/AGENT)."""
        try:
            attachments = CustomFieldAttachment.objects.filter(
                org_id=org_id,
                enabled=True,
                custom_field__is_archived=False,
            ).select_related('custom_field')

            if team_id:
                team_agent_ids = list(Agent.objects.filter(
                    agent_template__org_id=org_id,
                    agent_template__team__id=team_id,
                ).values_list('id', flat=True))
                team_template_ids = list(Agent.objects.filter(
                    agent_template__org_id=org_id,
                    agent_template__team__id=team_id,
                ).values_list('agent_template_id', flat=True).distinct())

                attachments = attachments.filter(
                    Q(team_id__isnull=True, agent_template_id__isnull=True, agent_id__isnull=True)
                    | Q(team_id=team_id)
                    | Q(agent_template_id__in=team_template_ids)
                    | Q(agent_id__in=team_agent_ids)
                )

            seen: set[str] = set()
            results: List[CustomFieldFilterOption] = []
            for att in attachments:
                cf = att.custom_field
                if cf.id in seen:
                    continue
                if cf.field_type not in [
                    CustomFieldType.SELECTOR.value,
                    CustomFieldType.BOOLEAN.value,
                    CustomFieldType.STRING.value,
                    CustomFieldType.NUMBER.value,
                    CustomFieldType.OBJECT.value,
                ]:
                    continue
                seen.add(cf.id)
                results.append(CustomFieldFilterOption(
                    id=cf.id,
                    name=cf.name,
                    field_type=CustomFieldType(cf.field_type),
                    options=cf.options if cf.field_type == CustomFieldType.SELECTOR.value else None,
                ))
            return results
        except Exception as e:
            Backend.error(f"Error getting custom field filter options: {str(e)}", org_id=org_id, team_id=team_id)
            return []


    def _build_chat_ticket_attributes_query(self, org_id: str) -> dict:
        sentiment_field = 'session_analysis.sentiment'
        tag_field = 'session_analysis.tags'
        experiment_id_field = 'experiment_id'
        resolution_status_field = 'session_analysis.resolution_status'
        intent_field = 'intent'

        query = {
            "size": 0,
            "aggs": {
                "unique_status": {
                    "terms": {
                        "field": "status",
                        "size": 100
                    }
                },
                "unique_versions": {
                    "terms": {
                        "field": "agent_version",
                        "size": 100
                    }
                },
                "unique_reason": {
                    "terms": {
                        "field": "reason",
                        "size": 100
                    }
                },
                "unique_ticket_type": {
                    "terms": {
                        "field": "ticket_type",
                        "size": 100
                    }
                },
                "unique_sentiments": {
                    "terms": {
                        "field": sentiment_field,
                        "size": 100
                    }
                },
                "unique_intents": {
                    "terms": {
                        "field": intent_field,
                        "size": 100
                    }
                },
                "unique_tags": {
                    "terms": {
                        "field": tag_field,
                        "size": 100
                    }
                },
                "unique_resolution_statuses": {
                    "terms": {
                        "field": resolution_status_field,
                        "size": 100
                    }
                },
                "unique_environments": {
                    "terms": {
                        "field": "environment",
                        "size": 10
                    }
                }
            }
        }
                
        return query
    
    def _build_voice_ticket_attributes_query(self, org_id: str) -> dict:
        sentiment_field = 'session_analysis.sentiment'
        tag_field = 'session_analysis.tags'
        experiment_id_field = 'experiment_id'
        resolution_status_field = 'session_analysis.resolution_status'
        intent_field = 'intent'

        # Define the languages we want to support for filtering
        # These are stored as full names in ES (e.g., "English", "Spanish")
        supported_languages = [
            'spanish', 'english', 'french', 'portuguese', 'german', 'italian',
            'chinese', 'japanese', 'korean', 'arabic', 'russian', 'dutch',
            'hindi', 'polish'
        ]
        
        # Dynamically generate language filters using language names directly
        # (no need to convert to codes anymore since ES stores full names)
        language_filters = {}
        for lang in supported_languages:
            language_filters[lang] = {
                "bool": {
                    "should": self._language_queries(lang),
                    "minimum_should_match": 1,
                }
            }

        return {
            "size": 0,
            "aggs": {
                "unique_status": {
                    "terms": {
                        "field": "status",
                        "size": 100
                    }
                },
                "unique_versions": {
                    "terms": {
                        "field": "agent_version",
                        "size": 100
                    }
                },
                "unique_reason": {
                    "terms": {
                        "field": "reason",
                        "size": 100
                    }
                },
                "unique_sentiments": {
                    "terms": {
                        "field": sentiment_field,
                        "size": 100
                    }
                },
                "unique_intents": {
                    "terms": {
                        "field": intent_field,
                        "size": 100
                    }
                },
                "unique_sub_intents": {
                    "terms": {
                        "field": "sub_intents",
                        "size": 250
                    }
                },
                "unique_tags": {
                    "terms": {
                        "field": tag_field,
                        "size": 100
                    }
                },
                "unique_resolution_statuses": {
                    "terms": {
                        "field": resolution_status_field,
                        "size": 100
                    }
                },
                "unique_to_numbers": {
                    "terms": {
                        "field": "to_number",
                        "size": 100
                    }
                },
                "unique_api_names": {
                    "nested": {
                        "path": "api_metrics"
                    },
                    "aggs": {
                        "names": {
                            "terms": {
                                "field": "api_metrics.name",
                                "size": 100
                            }
                        }
                    }
                },
                "unique_api_statuses": {
                    "nested": {
                        "path": "api_metrics"
                    },
                    "aggs": {
                        "statuses": {
                            "terms": {
                                "field": "api_metrics.status",
                                "size": 100
                            }
                        }
                    }
                },
                "unique_repeat_sessions": {
                    "terms": {
                        "field": "repeat_session",
                        "size": 10
                    }
                },
                "unique_call_mediums": {
                    "terms": {
                        "field": "call_medium",
                        "size": 10
                    }
                },
                "unique_experiments": {
                    "terms": {
                        "field": experiment_id_field,
                        "size": 100
                    }
                },
                "unique_environments": {
                    "terms": {
                        "field": "environment",
                        "size": 10
                    }
                },
                "unique_languages": {
                    "filters": {
                        "filters": language_filters
                    }
                },
                        "unique_amazon_connects": {
                            "filters": {
                                "filters": {
                                    "amazon_connect_true": {"term": {"initialization_values.is_amazon_connect": "true"}},
                                    "amazon_connect_false": {"bool": {"must_not": {"term": {"initialization_values.is_amazon_connect": "true"}}}},
                                }
                            }
                        },
                "unique_dwr_results": {
                    "terms": {
                        "field": "dwr.result",
                        "size": 10
                    }
                },
                "unique_dwr_capture_methods": {
                    "terms": {
                        "field": "dwr.capture_method",
                        "size": 10
                    }
                },
                "dwr_existence": {
                    "filter": {
                        "exists": {
                            "field": "dwr"
                        }
                    }
                }
            }
        }
    
    def _build_email_ticket_attributes_query(self) -> dict:
        return {
            "size": 0,
            "aggs": {
                "unique_status": {
                    "terms": {
                        "field": "status",
                        "size": 100
                    }
                },
                "unique_versions": {
                    "terms": {
                        "field": "agent_version",
                        "size": 100
                    }
                },
                "unique_reason": {
                    "terms": {
                        "field": "reason",
                        "size": 100
                    }
                },
                "unique_ticket_type": {
                    "terms": {
                        "field": "ticket_type",
                        "size": 100
                    }
                },
                "unique_groups": {
                    "terms": {
                        "field": "group.keyword",
                        "size": 100
                    }
                }
            }
        }

    def get_ticket_avg(
        self,
        org_id: str,
        ticket_medium: TicketMedium,
        time_range: Optional[TimeRange] = None,
        count_of_field: CountOfField = CountOfField.TotalTickets,
        field_to_avg: Optional[str] = None,
        ticket_types: List[str] = None,
        status: Optional[List[str]] = None,
        agent_ids: Optional[List[str]] = None,
        intents: Optional[List[str]] = None,
        tags: Optional[List[str]] = None,
        sentiments: Optional[List[str]] = None,
        duration_range: Optional[DurationRange] = None,
        api_names: Optional[List[str]] = None,
        api_statuses: Optional[List[str]] = None,
        repeat_sessions: Optional[List[bool]] = None,
        amazon_connects: Optional[List[bool]] = None,
        call_mediums: Optional[List[str]] = None,
        resolution_statuses: Optional[List[str]] = None,
        experiment_ids: Optional[List[str]] = None,
        agent_versions: Optional[List[float]] = None,
        languages: Optional[List[str]] = None,
        sms_success: Optional[List[str]] = None,
        **kwargs
    ) -> float:
        """
        Get the average value for a field across tickets in the specified time range.
        
        Args:
            org_id: Organization ID
            ticket_medium: Type of ticket (chat, voice, email)
            time_range: Optional time range to filter tickets
            count_of_field: Type of tickets to count (total, live, resolved, etc)
            field_to_avg: Field to average (e.g. duration_seconds)
            ticket_types: Optional list of ticket types to filter
            status: Optional list of statuses to filter
            agent_ids: Optional list of agent IDs to filter
            intents: Optional list of intents to filter
            tags: Optional list of tags to filter
            sentiments: Optional list of sentiments to filter
            duration_range: Optional duration range to filter
            api_names: Optional list of API names to filter
            api_statuses: Optional list of API statuses to filter
            repeat_sessions: Optional list of repeat session values to filter
            amazon_connects: Optional list of Amazon Connect values to filter
            call_mediums: Optional list of call mediums to filter
            resolution_statuses: Optional list of resolution statuses to filter
            experiment_ids: Optional list of experiment IDs to filter
            agent_versions: Optional list of agent versions to filter
            languages: Optional list of languages to filter
            
        Returns:
            float: Average value for the field
        """
        index = self.elastic_client.get_read_index_by_ticket_medium(org_id, ticket_medium)
        time_range = time_range or DEFAULT_TIME_RANGE

        must_conditions = [
            {
                "range": {
                    self._get_field_name(org_id, "created_at", ticket_medium): {
                        "gte": time_range.start_time,
                        "lte": time_range.end_time
                    }
                }
            }
        ]

        # If we're averaging a specific field, add existence check
        if field_to_avg:
            field_name = self._get_field_name(org_id, field_to_avg, ticket_medium)
            must_conditions.append({
                "exists": {
                    "field": field_name
                }
            })

        if ticket_types:
            must_conditions.append({"terms": {"ticket_type": ticket_types}})

        if status:
            must_conditions.append({"terms": {"status": expand_status_values(status)}})

        if agent_ids:
            must_conditions.append({"terms": {"agent_id": agent_ids}})

        if intents:
            intent_field = 'intent'
            must_conditions.append({"terms": {intent_field: intents}})

        if experiment_ids:
            experiment_id_field = 'experiment_id'
            must_conditions.append({"terms": {experiment_id_field: experiment_ids}})

        if agent_versions:
            must_conditions.append({"terms": {"agent_version": [to_legacy_es_agent_version(v) for v in agent_versions]}})

        if tags:
            tag_field = 'session_analysis.tags'
            must_conditions.append({"terms": {tag_field: tags}})

        if sentiments:
            sentiment_field = 'session_analysis.sentiment'
            must_conditions.append({"terms": {sentiment_field: sentiments}})

        if duration_range and duration_range.max != 0:
            duration_field = self._get_field_name(org_id, "duration_seconds", ticket_medium)
            range_query = {"range": {duration_field: {}}}
            
            if duration_range.min is not None and duration_range.min != float('inf'):
                range_query["range"][duration_field]["gte"] = int(duration_range.min * 60)
            
            if duration_range.max is not None and duration_range.max != float('inf'):
                range_query["range"][duration_field]["lte"] = int(duration_range.max * 60)
            
            if range_query["range"][duration_field]:
                must_conditions.append(range_query)

        if api_names:
            must_conditions.append({
                "nested": {
                    "path": "api_metrics",
                    "query": {
                        "terms": {"api_metrics.name": api_names}
                    }
                }
            })

        if api_statuses:
            must_conditions.append({
                "nested": {
                    "path": "api_metrics",
                    "query": {
                        "terms": {"api_metrics.status": api_statuses}
                    }
                }
            })

        if repeat_sessions:
            # Ensure all values are strings before calling .lower()
            bool_values = [v.lower() == 'true' for v in repeat_sessions]
            if bool_values:
                must_conditions.append({"terms": {"repeat_session": bool_values}})

        if amazon_connects:
            truthy = any(str(v).lower() == "true" for v in amazon_connects)
            falsy = any(str(v).lower() == "false" for v in amazon_connects)
            if truthy:
                must_conditions.append({"term": {"initialization_values.is_amazon_connect": "true"}})
            if falsy:
                must_conditions.append({"bool": {"must_not": {"term": {"initialization_values.is_amazon_connect": "true"}}}})

        if call_mediums:
            must_conditions.append({"terms": {"call_medium": call_mediums}})

        if resolution_statuses:
            resolution_status_field = 'session_analysis.resolution_status'
            must_conditions.append({
                "terms": {
                    resolution_status_field: expand_resolution_status_values(resolution_statuses, ResolutionStatusConversionMode.CHARTS)
                }
            })

        # Language filter        
        languages_filter = languages or kwargs.get('languages')
        if languages_filter:
            should_lang: List[dict] = []
            for lang in languages_filter:
                should_lang.extend(self._language_queries(lang))
            if should_lang:
                must_conditions.append({
                    "bool": {
                        "should": should_lang,
                        "minimum_should_match": 1,
                    }
                })

        # SMS success filter
        if sms_success:
            sms_filters = []
            for success_status in sms_success:
                sms_filters.append({
                    "nested": {
                        "path": "tool_logs_v2",
                        "query": {
                            "bool": {
                                "must": [
                                    {"term": {"tool_logs_v2.name": "send_sms"}},
                                    {"term": {"tool_logs_v2.success": True if success_status.lower() == "true" else False }}
                                ]
                            }
                        }
                    }
                })
            
            if sms_filters:
                must_conditions.append({
                    "bool": {
                        "should": sms_filters,
                        "minimum_should_match": 1
                    }
                })

        query = {
            "size": 0,
            "query": {
                "bool": {
                    "must": must_conditions,
                    "must_not": [
                        {"term": {"reason": reason}} for reason in self._get_non_ticket_reasons(org_id)
                    ]
                }
            },
            "aggs": {
                "avg_value": {
                    "avg": {
                        "field": field_name if field_to_avg else "conversation_id"
                    }
                }
            }
        }

        # Add status filtering based on count_of_field
        if count_of_field == CountOfField.LiveTickets:
            statuses = self._get_status_set(org_id, "live")
            query["query"]["bool"]["should"] = [{"match": {"status": status.value}} for status in statuses]
            query["query"]["bool"]["minimum_should_match"] = 1
        elif count_of_field == CountOfField.ResolvedTickets:
            statuses = self._get_status_set(org_id, "resolved") 
            query["query"]["bool"]["should"] = [{"match": {"status": status.value}} for status in statuses]
            query["query"]["bool"]["minimum_should_match"] = 1
        elif count_of_field == CountOfField.TransferredTickets:
            should_conditions = [{"match": {"status": status.value}} for status in self._get_status_set(org_id, "transferred")]
            if ticket_medium == 'voice':
                should_conditions.append({
                    "bool": {
                        "must": [
                            {"exists": {"field": "transfer_to"}},
                            {"bool": {"must_not": {"term": {"transfer_to": ""}}}}
                        ]
                    }
                })
            query["query"]["bool"]["should"] = should_conditions
            query["query"]["bool"]["minimum_should_match"] = 1
        elif count_of_field == CountOfField.FailedTickets:
            query["query"]["bool"]["should"] = [{"match": {"reason": "error"}}]
            query["query"]["bool"]["minimum_should_match"] = 1

        response = self.elastic_client.client.search(index=index, body=query)
        return response['aggregations']['avg_value']['value'] or 0

    def get_ticket_percentage_and_previous_percentage(
        self,
        org_id: str,
        ticket_medium: TicketMedium,
        time_range: Optional[TimeRange] = None,
        ticket_types: List[str] = None,
        status: Optional[List[str]] = None,
        agent_ids: Optional[List[str]] = None,
        tags: Optional[List[str]] = None,
        sentiments: Optional[List[str]] = None,
        duration_range: Optional[DurationRange] = None,
        api_names: Optional[List[str]] = None,
        api_statuses: Optional[List[str]] = None,
        call_mediums: Optional[List[str]] = None,
        resolution_statuses: Optional[List[str]] = None,
        experiment_ids: Optional[List[str]] = None,
        agent_versions: Optional[List[float]] = None,
        sms_success: Optional[List[str]] = None,
        **kwargs
    ) -> Tuple[float, float]:
        """
        Get the percentage of tickets matching specific values for a field, along with the previous period's percentage.
        For example: percentage of tickets with status 'user_ended' out of all tickets.
        """
        time_range = time_range or DEFAULT_TIME_RANGE

        # Calculate previous time range
        duration_ms = time_range.end_time - time_range.start_time
        previous_time_range = TimeRange(
            start_time=time_range.start_time - duration_ms,
            end_time=time_range.start_time
        )

        # Get current period counts
        filtered_count = self.get_ticket_count(
            org_id=org_id,
            ticket_medium=ticket_medium,
            time_range=time_range,
            ticket_types=ticket_types,
            status=status,
            agent_ids=agent_ids,
            tags=tags,
            sentiments=sentiments,
            duration_range=duration_range,
            api_names=api_names,
            api_statuses=api_statuses,
            call_mediums=call_mediums,
            resolution_statuses=resolution_statuses,
            experiment_ids=experiment_ids,
            agent_versions=agent_versions,
            sms_success=sms_success,
            **kwargs
        )
        # For denominator, only pass team_id from kwargs to maintain team scoping
        # but avoid other filters that would incorrectly narrow the total
        denominator_kwargs = {}
        if 'team_id' in kwargs:
            denominator_kwargs['team_id'] = kwargs['team_id']
        
        total_count = self.get_ticket_count(
            org_id=org_id,
            ticket_medium=ticket_medium,
            time_range=time_range,
            ticket_types=ticket_types,  # Only keep ticket_types filter for total
            experiment_ids=experiment_ids,
            agent_versions=agent_versions,
            **denominator_kwargs
        )
        current_percentage = (filtered_count / total_count * 100) if total_count > 0 else 0

        # Get previous period counts
        previous_filtered_count = self.get_ticket_count(
            org_id=org_id,
            ticket_medium=ticket_medium,
            time_range=previous_time_range,
            ticket_types=ticket_types,
            status=status,
            agent_ids=agent_ids,
            tags=tags,
            sentiments=sentiments,
            duration_range=duration_range,
            api_names=api_names,
            api_statuses=api_statuses,
            call_mediums=call_mediums,
            resolution_statuses=resolution_statuses,
            experiment_ids=experiment_ids,
            agent_versions=agent_versions,
            sms_success=sms_success,
            **kwargs
        )
        previous_total_count = self.get_ticket_count(
            org_id=org_id,
            ticket_medium=ticket_medium,
            time_range=previous_time_range,
            experiment_ids=experiment_ids,
            ticket_types=ticket_types,  # Only keep ticket_types filter for total
            agent_versions=agent_versions,
            **denominator_kwargs
        )
        previous_percentage = (previous_filtered_count / previous_total_count * 100) if previous_total_count > 0 else 0

        return current_percentage, previous_percentage

    def get_ticket_percentile_and_previous_percentile(
        self,
        org_id: str,
        ticket_medium: TicketMedium,
        time_range: Optional[TimeRange] = None,
        percentile: float = 50.0,
        ticket_types: List[str] = None,
        field_to_percentile: str = None,
        status: Optional[List[str]] = None,
        agent_ids: Optional[List[str]] = None,
        intents: Optional[List[str]] = None,
        tags: Optional[List[str]] = None,
        sentiments: Optional[List[str]] = None,
        duration_range: Optional[DurationRange] = None,
        api_names: Optional[List[str]] = None,
        api_statuses: Optional[List[str]] = None,
        repeat_sessions: Optional[List[bool]] = None,
        amazon_connects: Optional[List[bool]] = None,
        call_mediums: Optional[List[str]] = None,
        resolution_statuses: Optional[List[str]] = None,
        experiment_ids: Optional[List[str]] = None,
        agent_versions: Optional[List[float]] = None,
        sms_success: Optional[List[str]] = None,
        **kwargs
    ) -> Tuple[float, float]:
        """
        Get the current and previous period percentile latency for tickets.
        
        Args:
            org_id: Organization ID
            ticket_medium: Type of ticket medium
            time_range: Time range to query
            percentile: Percentile to calculate (50, 90, or 95)
            ticket_types: List of ticket types to filter by
            status: List of statuses to filter by
            agent_ids: List of agent IDs to filter by
            intents: List of intents to filter by
            tags: List of tags to filter by
            sentiments: List of sentiments to filter by
            duration_range: Duration range to filter by
            api_names: List of API names to filter by
            api_statuses: List of API statuses to filter by
            call_mediums: List of call mediums to filter by
            experiment_ids: List of experiment IDs to filter by
            agent_versions: List of agent vesions to filter by
            **kwargs: Additional filter parameters
            
        Returns:
            Tuple[float, float]: Current and previous period percentile values
        """
        # Get current period percentile
        current_percentile = self.get_ticket_percentile(
            org_id=org_id,
            ticket_medium=ticket_medium,
            time_range=time_range,
            percentile=percentile,
            ticket_types=ticket_types,
            field_to_percentile=field_to_percentile,
            status=status,
            agent_ids=agent_ids,
            intents=intents,
            tags=tags,
            sentiments=sentiments,
            duration_range=duration_range,
            api_names=api_names,
            api_statuses=api_statuses,
            repeat_sessions=repeat_sessions,
            amazon_connects=amazon_connects,
            call_mediums=call_mediums,
            resolution_statuses=resolution_statuses,
            experiment_ids=experiment_ids,
            agent_versions=agent_versions,
            sms_success=sms_success,
            **kwargs
        )
        
        # Calculate previous period time range
        if time_range:
            duration = time_range.end_time - time_range.start_time
            previous_time_range = TimeRange(
                start_time=time_range.start_time - duration,
                end_time=time_range.start_time,
                timezone=time_range.timezone
            )
        else:
            previous_time_range = None
        
        # Get previous period percentile
        previous_percentile = self.get_ticket_percentile(
            org_id=org_id,
            ticket_medium=ticket_medium,
            time_range=previous_time_range,
            percentile=percentile,
            ticket_types=ticket_types,
            field_to_percentile=field_to_percentile,
            status=status,
            agent_ids=agent_ids,
            intents=intents,
            tags=tags,
            sentiments=sentiments,
            duration_range=duration_range,
            api_names=api_names,
            api_statuses=api_statuses,
            repeat_sessions=repeat_sessions,
            amazon_connects=amazon_connects,
            call_mediums=call_mediums,
            resolution_statuses=resolution_statuses,
            experiment_ids=experiment_ids,
            agent_versions=agent_versions,
            sms_success=sms_success,
            **kwargs
        )
        
        return current_percentile, previous_percentile

    def get_ticket_percentile(
        self,
        org_id: str,
        ticket_medium: TicketMedium,
        time_range: Optional[TimeRange] = None,
        percentile: float = 50.0,
        ticket_types: List[str] = None,
        field_to_percentile: str = None,
        status: Optional[List[str]] = None,
        agent_ids: Optional[List[str]] = None,
        intents: Optional[List[str]] = None,
        tags: Optional[List[str]] = None,
        sentiments: Optional[List[str]] = None,
        duration_range: Optional[DurationRange] = None,
        api_names: Optional[List[str]] = None,
        api_statuses: Optional[List[str]] = None,
        repeat_sessions: Optional[List[bool]] = None,
        amazon_connects: Optional[List[bool]] = None,
        call_mediums: Optional[List[str]] = None,
        resolution_statuses: Optional[List[str]] = None,
        experiment_ids: Optional[List[str]] = None,
        agent_versions: Optional[List[float]] = None,
        sms_success: Optional[List[str]] = None,
        **kwargs
    ) -> float:
        """
        Get the percentile latency for tickets.
        
        Args:
            org_id: Organization ID
            ticket_medium: Type of ticket medium
            time_range: Time range to query
            percentile: Percentile to calculate (50, 90, or 95)
            ticket_types: List of ticket types to filter by
            status: List of statuses to filter by
            agent_ids: List of agent IDs to filter by
            intents: List of intents to filter by
            tags: List of tags to filter by
            sentiments: List of sentiments to filter by
            duration_range: Duration range to filter by
            api_names: List of API names to filter by
            api_statuses: List of API statuses to filter by
            repeat_sesisons: List of unique sessions (true or false)
            call_mediums: List of unique call mediums
            experiment_ids: List of unique experiment IDs
            agent_versions: List of agent versions
            **kwargs: Additional filter parameters
            
        Returns:
            float: Percentile value
        """

        sentiment_field = 'session_analysis.sentiment'
        tag_field = 'session_analysis.tags'
        experiment_id_field = 'experiment_id'
        resolution_status_field = 'session_analysis.resolution_status'

        # Build base query
        query = {
            "size": 0,
            "query": {
                "bool": {
                    "must": []
                }
            }
        }

        # Build aggregation based on field type
        if field_to_percentile.startswith("api_metrics."):
            # Nested aggregation for API metrics (existing behavior)
            query["aggs"] = {
                "api_metrics": {
                    "nested": {
                        "path": "api_metrics"
                    },
                    "aggs": {
                        "latency_percentile": {
                            "percentiles": {
                                "field": field_to_percentile,
                                "percents": [percentile]
                            }
                        }
                    }
                }
            }

            # If api_names is provided, add filter aggregation
            if api_names:
                query["aggs"]["api_metrics"]["aggs"] = {
                    "filter_by_name": {
                        "filter": {
                            "bool": {
                                "should": [
                                    {"term": {"api_metrics.name": name}} for name in api_names
                                ]
                            }
                        },
                        "aggs": {
                            "latency_percentile": {
                                "percentiles": {
                                    "field": field_to_percentile,
                                    "percents": [percentile]
                                }
                            }
                        }
                    }
                }
        else:
            # Top-level aggregation for call duration (new behavior)
            query["aggs"] = {
                "duration_percentile": {
                    "percentiles": {
                        "field": field_to_percentile,
                        "percents": [percentile]
                    }
                }
            }
        
        # Add time range filter
        if time_range:
            query["query"]["bool"]["must"].append({
                "range": {
                    "created_at": {
                        "gte": time_range.start_time,
                        "lte": time_range.end_time
                    }
                }
            })
        
        # Add ticket type filter
        if ticket_types:
            query["query"]["bool"]["must"].append({
                "terms": {
                    "ticket_type": ticket_types
                }
            })
        
        # Add status filter
        if status:
            query["query"]["bool"]["must"].append({
                "terms": {
                    "status": expand_status_values(status)
                }
            })

        # Add call medium
        if call_mediums:
            query["query"]["bool"]["must"].append({
                "terms": {
                    "call_medium": call_mediums
                }
            })
        
        # Add agent filter
        if agent_ids:
            query["query"]["bool"]["must"].append({
                "terms": {
                    "agent_id": agent_ids
                }
            })

        # Add experiment IDs filter
        if experiment_ids:
            query["query"]["bool"]["must"].append({
                "terms": {
                    experiment_id_field: experiment_ids
                }
            })

        # Add agent versions filter
        if agent_versions:
            query["query"]["bool"]["must"].append({
                "terms": {
                    "agent_version": [to_legacy_es_agent_version(v) for v in agent_versions]
                }
            })

        # Add repeat sessions
        if repeat_sessions:
            query["query"]["bool"]["must"].append({
                "terms": {
                    "repeat_session": repeat_sessions
                }
            })

        # Add amazon connects
        if amazon_connects:
            truthy = any(str(v).lower() == "true" for v in amazon_connects)
            falsy  = any(str(v).lower() == "false" for v in amazon_connects)
            if truthy:
                query["query"]["bool"]["must"].append({"term": {"initialization_values.is_amazon_connect": "true"}})
            if falsy:
                query["query"]["bool"]["must"].append({"bool": {"must_not": {"term": {"initialization_values.is_amazon_connect": "true"}}}})

        # Add intents filter
        if intents:
            query["query"]["bool"]["must"].append({
                "terms": {
                    "intent": intents
                }
            })

        # Add tags filter
        if tags:
            query["query"]["bool"]["must"].append({
                "terms": {
                    tag_field: tags
                }
            })
        
        # Add sentiment filter
        if sentiments:
            query["query"]["bool"]["must"].append({
                "terms": {
                    sentiment_field: sentiments
                }
            })

        # Add resolution_status filter
        if resolution_statuses:
            query["query"]["bool"]["must"].append({
                "terms": {
                    resolution_status_field: expand_resolution_status_values(resolution_statuses, ResolutionStatusConversionMode.CHARTS)
                }
            })

        # Language filter        
        languages = kwargs.get('languages')
        if languages:
            should_lang: List[dict] = []
            for lang in languages:
                should_lang.extend(self._language_queries(lang))
            if should_lang:
                query["query"]["bool"]["must"].append({
                    "bool": {
                        "should": should_lang,
                        "minimum_should_match": 1,
                    }
                })
        
        # Add duration range filter
        if duration_range:
            query["query"]["bool"]["must"].append({
                "range": {
                    "duration_seconds": {
                        "gte": duration_range.min,
                        "lte": duration_range.max
                    }
                }
            })
        
        # Add API statuses filter
        if api_statuses:
            api_status_filters = []
            for api_status in api_statuses:
                api_status_filters.append({
                    "nested": {
                        "path": "api_metrics",
                        "query": {
                            "term": {
                                "api_metrics.status": api_status
                            }
                        }
                    }
                })
            if api_status_filters:
                query["query"]["bool"]["must"].append({"bool": {"should": api_status_filters}})

        # SMS success filter
        # sms_success = kwargs.get('sms_success')
        if sms_success:
            sms_filters = []
            for success_status in sms_success:
                sms_filters.append({
                    "nested": {
                        "path": "tool_logs_v2",
                        "query": {
                            "bool": {
                                "must": [
                                    {"term": {"tool_logs_v2.name": "send_sms"}},
                                    {"term": {"tool_logs_v2.success": True if success_status.lower() == "true" else False }}
                                ]
                            }
                        }
                    }
                })
            
            if sms_filters:
                query["query"]["bool"]["must"].append({
                    "bool": {
                        "should": sms_filters,
                        "minimum_should_match": 1
                    }
                })
        
        # Execute query
        response = self.elastic_client.client.search(
            index=self.elastic_client.get_voice_ticket_read_index(org_id),
            body=query
        )

        # Extract percentile value based on aggregation type
        try:
            if field_to_percentile.startswith("api_metrics."):
                # Extract from nested aggregation (existing behavior)
                if api_names:
                    percentile_value = response["aggregations"]["api_metrics"]["filter_by_name"]["latency_percentile"]["values"][str(percentile)]
                else:
                    percentile_value = response["aggregations"]["api_metrics"]["latency_percentile"]["values"][str(percentile)]
            else:
                # Extract from top-level aggregation (new behavior for call duration)
                percentile_value = response["aggregations"]["duration_percentile"]["values"][str(percentile)]
            return float(percentile_value)
        except (KeyError, TypeError):
            return 0.0

    def get_voice_ticket_history(
        self,
        org_id: str,
        from_number: str,
        anchor_created_at: Optional[int] = None,
        limit: int = 5,
    ) -> List["HistoryTicket"]:
        """
        Retrieve recent voice tickets for a caller, optionally centred around
        an *anchor* call.

        Behaviour:
        • When ``anchor_created_at`` is provided the method tries to return
          ``limit`` tickets such that roughly half were created **before** the
          anchor timestamp and half **after** it.
        • If no anchor is supplied (or there are not enough tickets on one
          side of the anchor) the newest tickets are returned instead.

        Args:
            org_id: Organisation identifier whose voice-ticket index will be
                queried.
            from_number: The caller's phone number (matches the ``from_number``
                field in Elasticsearch).
            anchor_created_at: Epoch-millisecond timestamp of the anchor call
                around which to centre the results.  Pass ``None`` to disable
                anchoring (default).
            limit: Maximum number of tickets to return. Defaults to ``5``.

        Returns:
            List[HistoryTicket]: A list of history tickets ordered newest →
            oldest, providing temporal context for the caller.
        """

        index = self.elastic_client.get_voice_ticket_read_index(org_id)

        # ------------------------------------------------------------------
        # Helper for running searches
        # ------------------------------------------------------------------
        def _search(size: int, range_filter: Optional[dict] = None, asc: bool = False, offset: int = 0) -> List[dict]:
            """Run an ES search for this caller.

            Args:
                size:  max number of results to return.
                range_filter:  `{ "lt" | "gt": timestamp }` to fetch calls before or after `anchor_created_at`.
                asc:  whether to sort ascending (oldest→newest) instead of descending.
                offset: how many matching docs to skip (for pagination).

            Returns a list of raw ES hits.
            """
            must: List[dict] = [{"term": {"from_number": from_number}}]
            if range_filter:
                must.append({"range": {"created_at": range_filter}})

            must_not: List[dict] = []
            if anchor_created_at is not None:
                must_not.append({"term": {"created_at": anchor_created_at}})

            body = {
                "from": offset,  # paginate to avoid re-fetching the same hits
                "size": size,
                "sort": [{"created_at": {"order": "asc" if asc else "desc"}}],
                "_source": [
                    "call_id",
                    "created_at",
                    "duration_seconds",
                    "reason",
                    "ticket_type",
                    "status",
                    "agent_name",
                    "session_analysis.resolution_status",
                    "session_analysis.summary",
                ],
                "query": {
                    "bool": {
                        "must": must,
                        "must_not": must_not,
                    }
                },
            }

            res = self.elastic_client.client.search(index=index, body=body)
            return res.get("hits", {}).get("hits", [])

        # ------------------------------------------------------------------
        # Step 2 – fetch tickets
        # ------------------------------------------------------------------
        if anchor_created_at is None:
            # No anchor or anchor not found – simply return the newest tickets
            hits = _search(limit)
            return self._hits_to_history_tickets(hits)

        # We have an anchor timestamp, split the quota
        before_quota = limit // 2
        after_quota = limit - before_quota

        # Older tickets (created_at < anchor)
        hits_before = _search(before_quota, {"lt": anchor_created_at}, asc=False)
        tickets_before = self._hits_to_history_tickets(hits_before)

        # Newer tickets (created_at > anchor)
        hits_after = _search(after_quota, {"gt": anchor_created_at}, asc=True)
        tickets_after = self._hits_to_history_tickets(hits_after)

        # If we didn't fill the quota on one side, top-up from the other
        combined_tickets = tickets_after + tickets_before
        missing = limit - len(combined_tickets)

        if missing > 0:
            if len(tickets_after) < after_quota:
                # Try to fetch more *newer* tickets first (skip already fetched hits)
                extra_hits_after = _search(
                    missing,
                    {"gt": anchor_created_at},
                    asc=True,
                    offset=len(hits_after),
                )
                combined_tickets += self._hits_to_history_tickets(extra_hits_after)
                missing = limit - len(combined_tickets)

            if missing > 0:
                # Fill any remaining slots with *older* tickets (skip already fetched hits)
                extra_hits_before = _search(
                    missing,
                    {"lt": anchor_created_at},
                    asc=False,
                    offset=len(hits_before),
                )
                combined_tickets += self._hits_to_history_tickets(extra_hits_before)

        # Final – sort newest first so UI ordering stays consistent
        combined_tickets.sort(key=lambda t: t.created_at or 0, reverse=True)
        return combined_tickets

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _hits_to_history_tickets(hits: List[dict]) -> List["HistoryTicket"]:
        """Convert ES hits into HistoryTicket models."""
        tickets: List[HistoryTicket] = []
        for hit in hits:
            src = hit.get("_source", {})
            session_analysis = src.get("session_analysis", {})
            created_at: int = src.get("created_at") or 0  # default to epoch 0 if missing
            status: str = src.get("status") or "unknown"  # fallback label

            # Build the HistoryTicket ensuring all required fields are non-null
            tickets.append(
                HistoryTicket(
                    call_id=src.get("call_id", ""),
                    created_at=created_at,
                    duration_seconds=src.get("duration_seconds"),
                    reason=src.get("reason"),
                    ticket_type=src.get("ticket_type"),
                    summary=session_analysis.get("summary"),
                    status=status,
                    agent_name=src.get("agent_name"),
                    resolution_status=session_analysis.get("resolution_status"),
                )
            )
        return tickets


tickets_service = TicketsService()
