import copy
import traceback
from typing import Any, Dict, List, Optional

from django.db import transaction

from agents.models import Agent, AgentTemplate
from analytics.constants import (
    BAR_CHART_Y_AXIS_FIELDS,
    INTENTS_DRILLDOWN_VIEW_NAME,
    LINE_CHART_Y_AXIS_FIELDS,
)
from analytics.models import ChartFilter as ChartFilterModel
from analytics.models import DashboardChart, DashboardView, InsightRun
from analytics.types import (
    ChartFieldConfig,
    ChartFieldsAndDataResponse,
    DashboardChartType,
    DashboardViewChart,
    DashboardViewChartResponse,
    FilterField,
    MetricType,
    ResolutionStatusConversionMode,
)
from analytics.types import ChartFilter as ChartFilterType
from analytics.utils import (
    cf_build_nested_filter,
    convert_resolution_status_value,
    convert_status_value,
    convert_status_values,
    expand_resolution_status_values,
    get_language_code_prefix
)
from clients.elastic import elastic_client
from constants import DEFAULT_TIMEZONE
from logger import Backend
from qa.constants import HIGH_LATENCY_SCRIPT
from qa.services.qa_dashboard_service import QA_DASHBOARD_VIEW_NAME
from services.health_service import get_monitors_health_summary
from services.tickets_service import tickets_service
from services.types import (
    GetVoiceTicketAttributesResponse,
    ResolutionStatus,
    TicketMedium,
    TicketStatus,
    TimeRange,
)
from custom_fields.models import CustomFieldDefinition, CustomFieldAttachment
from custom_fields.types import CustomFieldType

def _language_queries(language_name: str) -> List[dict]:
    raw = (language_name or "").strip()
    if not raw:
        return []

    return [{"term": {"language": v}} for v in get_language_code_prefix(raw.lower())]


class ChartsService:
    def __init__(self):
        self.elastic_client = elastic_client
        # Internal sentinel key for combined series to avoid string collisions
        self.COMBINED_SERIES_KEY = "__combined__"

        # Initialize chart processors
        from services.chart_processors import (
            BarChartProcessor,
            LineChartProcessor,
            ColumnChartProcessor,
            PieChartProcessor,
            DistributionTableProcessor,
            MetricChartProcessor,
            HealthStatusChartProcessor,
            InsightsChartProcessor,
        )
        self.bar_chart_processor = BarChartProcessor(self)
        self.line_chart_processor = LineChartProcessor(self)
        self.column_chart_processor = ColumnChartProcessor(self)
        self.pie_chart_processor = PieChartProcessor(self)
        self.distribution_table_processor = DistributionTableProcessor(self)
        self.metric_chart_processor = MetricChartProcessor(self)
        self.health_status_chart_processor = HealthStatusChartProcessor(self)
        self.insights_chart_processor = InsightsChartProcessor(self)

    def _get_agent_ids_from_template_ids(self, org_id: str, agent_template_ids: List[str]) -> List[str]:
        """
        Utility function to get agent IDs associated with agent template IDs.

        Args:
            org_id: Organization ID
            agent_template_ids: List of agent template IDs

        Returns:
            List[str]: List of agent IDs associated with the provided template IDs
        """
        try:
            # Get all agents that belong to the specified templates and org
            agents = Agent.objects.filter(
                agent_template__id__in=agent_template_ids,
                agent_template__org_id=org_id
            ).values_list('id', flat=True)

            return list(agents)
        except Exception as e:
            Backend.error(f"Error getting agent IDs from template IDs: {str(e)}")
            return []

    def _merge_cf_into_available_fields(self, available_fields: dict, tickets_response: Any) -> List[str]:
        core_keys = set([
            "status","versions","reason","sentiment","tag","to_numbers","api_name","api_status",
            "repeat_session","is_amazon_connect","call_medium","resolution_status","agent","agent_id",
            "agent_names","duration_seconds","average_latency","p95_latency","api_duration_ms",
            "call_duration_percentile","created_at","health_status","language","intent",
            "api_duration_buckets","sms_success","agent_template","dwr_result","dwr_capture_method",
            "dwr_exists","dwr_question_asked"
        ])
        try:
            for cf in (getattr(tickets_response, 'custom_fields', None) or []):
                name = getattr(cf, 'name', None)
                field_type = getattr(cf, 'field_type', None)
                if not name or not field_type:
                    continue
                ft = str(field_type).lower()
                if ft == 'selector':
                    options = list(getattr(cf, 'options', None) or [])
                    if options:
                        available_fields[name] = options
                elif ft == 'boolean':
                    available_fields[name] = ["True", "False"]
        except Exception:
            pass
        return [k for k in available_fields.keys() if k not in core_keys]

    def _get_team_agent_ids(self, org_id: str, team_id: str) -> Optional[set[str]]:
        """
        Get all agent IDs that belong to a specific team.

        Args:
            org_id: Organization ID
            team_id: Team ID to filter agents by

        Returns:
            Optional[set[str]]: Set of agent IDs belonging to the team, or None if error occurs
        """
        try:
            team_agent_ids = Agent.objects.filter(
                agent_template__org_id=org_id,
                agent_template__team__id=team_id
            ).values_list('id', flat=True)
            return set(str(aid) for aid in team_agent_ids)
        except Exception as e:
            Backend.error(f"Error getting team agent IDs for team {team_id}: {str(e)}")
            return None

    def _apply_team_scoping_to_agent_filters(
        self,
        org_id: str,
        filter_params: ChartFilterType,
        team_id: Optional[str],
        constrained_agent_ids: Optional[set[str]] = None
    ) -> List[str]:
        """
        Apply team scoping to dashboard-level agent filters.

        This helper consolidates the common pattern of:
        1. Collecting dashboard-level agent filters (agent_ids or agent_template_ids)
        2. Intersecting with team's constrained agents if team scoping is active
        3. Returning appropriate agent IDs or impossible filter for empty teams

        Args:
            org_id: Organization ID
            filter_params: Filter parameters containing agent_ids/agent_template_ids
            team_id: Optional team ID for team scoping
            constrained_agent_ids: Pre-computed team agent IDs (if None, will fetch if team_id provided)

        Returns:
            List[str]: List of agent IDs to filter by (may include "__no_agents_in_team__" sentinel)
        """
        # Get team constraint if not provided
        if team_id and constrained_agent_ids is None:
            constrained_agent_ids = self._get_team_agent_ids(org_id, team_id)

        # Collect dashboard-level agent filters
        dashboard_agent_ids = []
        if filter_params.agent_ids:
            dashboard_agent_ids = list(filter_params.agent_ids)
        elif filter_params.agent_template_ids:
            template_agent_ids = self._get_agent_ids_from_template_ids(org_id, filter_params.agent_template_ids)
            if template_agent_ids:
                dashboard_agent_ids = template_agent_ids

        # Apply team constraint if present
        if constrained_agent_ids is not None:
            if dashboard_agent_ids:
                # Only keep agents that are both in the filter AND in the team
                dashboard_agent_ids = [aid for aid in dashboard_agent_ids if aid in constrained_agent_ids]
            else:
                # No specific agent filters, so use all team agents
                dashboard_agent_ids = list(constrained_agent_ids)

            # CRITICAL: If team has no agents, add impossible filter to return zero results
            if not dashboard_agent_ids:
                return ["__no_agents_in_team__"]

        return dashboard_agent_ids

    def _constrain_agent_ids_to_team(
        self,
        org_id: str,
        agent_ids: Optional[List[str]],
        team_id: Optional[str],
        constrained_agent_ids: Optional[set[str]] = None
    ) -> List[str]:
        """
        Constrain a list of agent IDs to only include those belonging to a team.

        This is used when you already have a list of agent IDs (from chart or dashboard filters)
        and need to apply team scoping as a final constraint.

        Args:
            org_id: Organization ID
            agent_ids: List of agent IDs to constrain
            team_id: Optional team ID for team scoping
            constrained_agent_ids: Pre-computed team agent IDs (if None, will fetch if team_id provided)

        Returns:
            List[str]: Constrained agent IDs (may include "__no_agents_in_team__" sentinel)
        """
        if not team_id:
            return agent_ids or []

        # Get team constraint if not provided
        if constrained_agent_ids is None:
            constrained_agent_ids = self._get_team_agent_ids(org_id, team_id)

        if constrained_agent_ids is None:
            # Error occurred fetching team agents
            return agent_ids or []

        # Apply team constraint
        if agent_ids:
            # Filter existing agent IDs to only those in the team
            constrained = [aid for aid in agent_ids if aid in constrained_agent_ids]
        else:
            # No explicit agent filters, use all team agents
            constrained = list(constrained_agent_ids)

        # CRITICAL: If team has no agents or filtering resulted in empty list, use impossible filter
        if not constrained:
            return ["__no_agents_in_team__"]

        return constrained

    def _build_base_filters(self, org_id: str, filter_params: ChartFilterType, team_id: Optional[str] = None) -> list:
        """
        Build base filter conditions that apply to all charts.
        Returns a list of ES must conditions.

        This is the SINGLE SOURCE OF TRUTH for:
        - Time range
        - Experiment IDs
        - Agent versions
        - Team scoping (agent filters)
        - Languages
        - Intent filters

        Args:
            org_id: Organization ID
            filter_params: Filter parameters from the request
            team_id: Optional team ID for team scoping

        Returns:
            List of Elasticsearch must conditions
        """
        must_conditions = []

        # 1. Time range filter
        if filter_params.time_range:
            # Ensure time range is first so downstream code can safely access must[0]
            must_conditions.insert(0, {
                "range": {
                    "created_at": {
                        "gte": filter_params.time_range.start_time,
                        "lte": filter_params.time_range.end_time
                    }
                }
            })

        # 2. Experiment IDs filter
        experiment_id_field = 'experiment_id'
        if filter_params.experiment_ids:
            must_conditions.append({
                "terms": {
                    experiment_id_field: filter_params.experiment_ids
                }
            })

        # 3. Agent versions filter
        if filter_params.agent_versions:
            from shared.utils.agent_version import to_legacy_es_agent_version
            must_conditions.append({
                "terms": {
                    "agent_version": [to_legacy_es_agent_version(v) for v in filter_params.agent_versions]
                }
            })

        # 4. Team scoping and dashboard-level agent filters
        if team_id:
            # Get team's agent IDs
            constrained_agent_ids = self._get_team_agent_ids(org_id, team_id)

            # Apply team scoping to dashboard-level agent filters
            dashboard_agent_ids = self._apply_team_scoping_to_agent_filters(
                org_id=org_id,
                filter_params=filter_params,
                team_id=team_id,
                constrained_agent_ids=constrained_agent_ids
            )

            if dashboard_agent_ids:
                # Check if explicit agent filters exist (not just team scoping)
                has_explicit_agent_filter = bool(filter_params.agent_ids) or bool(filter_params.agent_template_ids)

                if has_explicit_agent_filter:
                    # Explicit agent filters: exclude tickets without agent_id
                    must_conditions.append({"terms": {"agent_id": dashboard_agent_ids}})
                else:
                    # Only team scoping (no explicit filters): include tickets without agent_id
                    # This allows email tickets and other agent-less tickets to appear in team-scoped views
                    should_clauses = []
                    should_clauses.append({"terms": {"agent_id": dashboard_agent_ids}})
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
            # No team scoping - apply dashboard-level agent filters normally
            dashboard_agent_ids = []
            if filter_params.agent_ids:
                dashboard_agent_ids = list(filter_params.agent_ids)
            elif filter_params.agent_template_ids:
                dashboard_agent_ids = self._get_agent_ids_from_template_ids(org_id, filter_params.agent_template_ids)

            if dashboard_agent_ids:
                # Explicit dashboard filters: exclude tickets without agent_id
                must_conditions.append({"terms": {"agent_id": dashboard_agent_ids}})

        # 5. Languages filter
        if hasattr(filter_params, 'languages') and filter_params.languages:
            pl_clauses = []
            for lang in filter_params.languages:
                pl_clauses.extend(_language_queries(lang))
            if pl_clauses:
                must_conditions.append({
                    "bool": {
                        "should": pl_clauses,
                        "minimum_should_match": 1
                    }
                })

        # 6. Intent/sub-intent filters (for drilldown support)
        self._append_intent_filters_to_must(must_conditions, filter_params)

        return must_conditions

    def _get_agent_template_mapping(self, org_id: str, agent_template_ids: List[str]) -> dict:
        """
        Helper method to get agent template mapping for given template IDs.
        
        Args:
            org_id: Organization ID
            agent_template_ids: List of agent template IDs
            
        Returns:
            dict: Mapping of template ID to template info
        """
        template_mapping = {}
        try:
            templates = AgentTemplate.objects.filter(
                org_id=org_id,
                id__in=agent_template_ids
            )
            
            for template in templates:
                template_mapping[template.id] = {
                    'agent_name': template.name,
                    'agent_id': template.id
                }
                                
        except Exception as e:
            Backend.error(f"Error fetching agent template mapping: {str(e)}")
            
        return template_mapping

    def _build_chart_query(self, org_id: str, filter_params: ChartFilterType, chart: Optional[DashboardViewChartResponse] = None, team_id: Optional[str] = None) -> dict:
        must_conditions = []

        # Team scoping: Get constrained agent IDs for this team FIRST
        constrained_agent_ids: Optional[set[str]] = None
        if team_id:
            constrained_agent_ids = self._get_team_agent_ids(org_id, team_id)
        
        # Add chart-specific filters if a chart is provided
        chart_has_agent_filter = False  # Track if we process any agent filters
        if chart and chart.chart_filters.exists():
            # Preload chart filters and gather field set for conflict checks
            _chart_filters = list(chart.chart_filters.all())
            _chart_filter_fields = {cf.field for cf in _chart_filters}

            normalize_dwr = self._normalize_dwr_result_value

            for filter_config in _chart_filters:
                field = filter_config.field
                values = filter_config.values or []

                # Skip empty filters EXCEPT for agent filters when team scoping is active
                # Empty agent filters need team scoping applied
                if not values and field not in (FilterField.AGENT.value, FilterField.AGENT_ID.value, FilterField.AGENT_TEMPLATE.value):
                    continue

                # Handle different filter fields
                if field == FilterField.STATUS.value:
                    # Convert any 'expired' status to 'agent_ended'
                    converted_values = convert_status_values(values)
                    must_conditions.append({"terms": {"status": converted_values}})
                elif field == FilterField.AGENT.value:
                    chart_has_agent_filter = True  # Mark that we're processing an agent filter
                    # Constrain to team: Only include agents that belong to this team
                    if constrained_agent_ids is not None:
                        constrained_set = set(constrained_agent_ids)
                        # If values provided, intersect; otherwise use all constrained agents
                        values = list(set(values) & constrained_set if values else constrained_set)
                        
                        # CRITICAL: If team scoping results in empty agent list, add impossible filter
                        if not values:
                            must_conditions.append({"match_none": {}})
                            continue
                    if values:
                        must_conditions.append({"terms": {"agent_id": values}})
                elif field == FilterField.AGENT_ID.value:
                    chart_has_agent_filter = True  # Mark that we're processing an agent filter
                    # Constrain to team: Only include agents that belong to this team
                    if constrained_agent_ids is not None:
                        constrained_set = set(constrained_agent_ids)
                        # If values provided, intersect; otherwise use all constrained agents
                        values = list(set(values) & constrained_set if values else constrained_set)
                        
                        # CRITICAL: If team scoping results in empty agent list, add impossible filter
                        if not values:
                            must_conditions.append({"match_none": {}})
                            continue
                    if values:
                        must_conditions.append({"terms": {"agent_id": values}})
                elif field == FilterField.AGENT_TEMPLATE.value:
                    chart_has_agent_filter = True  # Mark that we're processing an agent filter
                    agent_ids = self._get_agent_ids_from_template_ids(org_id, values) if values else []
                    # Constrain to team: Only include agents that belong to this team
                    if constrained_agent_ids is not None:
                        constrained_set = set(constrained_agent_ids)
                        # If agent_ids provided, intersect; otherwise use all constrained agents
                        agent_ids = list(set(agent_ids) & constrained_set if agent_ids else constrained_set)
                        
                        # CRITICAL: If team scoping results in empty agent list, add impossible filter
                        if not agent_ids:
                            must_conditions.append({"match_none": {}})
                            continue
                    if agent_ids:
                        must_conditions.append({"terms": {"agent_id": agent_ids}})
                elif field == FilterField.TAG.value:
                    must_conditions.append({"terms": {"session_analysis.tags": values}})
                elif field == FilterField.TICKET_TYPE.value:
                    must_conditions.append({"terms": {"ticket_type": values}})
                elif field == FilterField.SENTIMENT.value:
                    must_conditions.append({"terms": {"session_analysis.sentiment": values}})
                elif field == FilterField.CREATED_AT.value:
                    must_conditions.append({
                        "range": {
                            "created_at": {
                                "gte": values[0] if len(values) > 0 else None,
                                "lte": values[1] if len(values) > 1 else None
                            }
                        }
                    })
                elif field == FilterField.API_NAME.value:
                    must_conditions.append({
                        "nested": {
                            "path": "api_metrics",
                            "query": {
                                "terms": {"api_metrics.name": values}
                            }
                        }
                    })
                elif field == FilterField.API_STATUS.value:
                    must_conditions.append({
                        "nested": {
                            "path": "api_metrics",
                            "query": {
                                "terms": {"api_metrics.status": values}
                            }
                        }
                    })
                elif field == FilterField.REPEAT_SESSION.value:
                    # Convert values to boolean for repeat_session field
                    bool_values = [bool(v) for v in values]
                    must_conditions.append({"terms": {"repeat_session": bool_values}})
                elif field == FilterField.IS_AMAZON_CONNECT.value:
                    truthy = any(str(v).lower() == "true" for v in values)
                    falsy = any(str(v).lower() == "false" for v in values)
                    if truthy:
                        must_conditions.append({"term": {"initialization_values.is_amazon_connect": "true"}})
                    if falsy:
                        must_conditions.append({"bool": {"must_not": {"term": {"initialization_values.is_amazon_connect": "true"}}}})

                elif field == FilterField.CALL_MEDIUM.value:
                    must_conditions.append({"terms": {"call_medium": values}})
                elif field == FilterField.RESOLUTION_STATUS.value:
                    expanded_resolution_values = expand_resolution_status_values(values, ResolutionStatusConversionMode.CHARTS)
                    must_conditions.append({"terms": {"session_analysis.resolution_status": expanded_resolution_values}})
                elif field == FilterField.INTENT.value:
                    must_conditions.append({"terms": {"intent": values}})
                elif field == FilterField.LANGUAGE.value:
                    pl_clauses = []
                    for lang in values:
                        pl_clauses.extend(_language_queries(lang))
                    if pl_clauses:
                        must_conditions.append({
                            "bool": {
                                "should": pl_clauses,
                                "minimum_should_match": 1
                            }
                        })
                elif field == FilterField.DWR_RESULT.value:
                    # Normalize to ES stored form: yes|no|unclear
                    normalized_values = []
                    for v in values:
                        nv = normalize_dwr(v)
                        if nv:
                            normalized_values.append(nv)
                    if normalized_values:
                        must_conditions.append({"terms": {"dwr.result": normalized_values}})
                elif field == FilterField.DWR_CAPTURE_METHOD.value:
                    # Only allow known capture methods
                    allowed_methods = []
                    for v in values:
                        s = str(v).strip().lower()
                        if s in ("voice", "sms"):
                            allowed_methods.append(s)
                    if allowed_methods:
                        must_conditions.append({"terms": {"dwr.capture_method": allowed_methods}})
                elif field == FilterField.DWR_QUESTION_ASKED.value:
                    # Filter for DWR question asked using direct field access
                    truthy = any(str(v).strip().lower() == "true" for v in values)
                    falsy = any(str(v).strip().lower() == "false" for v in values)

                    if truthy and not falsy:
                        # Only True: must have dwr.question_asked = true
                        must_conditions.append({"term": {"dwr.question_asked": True}})
                    elif falsy and not truthy:
                        # Only False: include calls where dwr.question_asked is False OR dwr field doesn't exist
                        must_conditions.append({
                            "bool": {
                                "should": [
                                    {"term": {"dwr.question_asked": False}},
                                    {"bool": {"must_not": {"exists": {"field": "dwr"}}}}
                                ]
                            }
                        })
                    # If both true and false, don't add any filter (show all)
                elif field == FilterField.DWR_EXISTS.value:
                    # Avoid contradictory filters like exists + must_not exists
                    truthy = any(str(v).strip().lower() == "true" for v in values)
                    falsy = any(str(v).strip().lower() == "false" for v in values)
                    # If both true and false are requested, skip this filter entirely (no-op)
                    if truthy and falsy:
                        continue
                    # If requesting "no DWR" while also filtering on DWR-specific fields, skip must_not to avoid contradictions
                    if falsy and (FilterField.DWR_RESULT.value in _chart_filter_fields or FilterField.DWR_CAPTURE_METHOD.value in _chart_filter_fields):
                        continue
                    if truthy:
                        must_conditions.append({"exists": {"field": "dwr"}})
                    elif falsy:
                        must_conditions.append({"bool": {"must_not": {"exists": {"field": "dwr"}}}})
                elif field == FilterField.HALLUCINATION_SEVERITY.value:
                    # Filter by hallucination severity (High, Low, None)
                    if values:
                        must_conditions.append({"terms": {"hallucination_beta.severity": values}})
                elif field == FilterField.HALLUCINATION_TYPE.value:
                    # Filter by hallucination type (tool_mismatch, false_information, resolution_fabrication, other)
                    if values:
                        must_conditions.append({"terms": {"hallucination_beta.type": values}})
                elif field == FilterField.HIGH_LATENCY.value:
                    # Filter by high latency (llm_ttft + tts_ttfb > 2s)
                    # For percentage charts, we want to show both True and False categories
                    # So we only apply the script filter if specific values are requested
                    if values:
                        # If specific boolean values are requested (e.g., [True] or [False])
                        if True in values or 'true' in [str(v).lower() for v in values]:
                            must_conditions.append({"script": {"script": HIGH_LATENCY_SCRIPT}})

        if filter_params.time_range:
            # Place time range first to satisfy code that expects must[0] to be created_at range
            must_conditions.insert(0, {
                "range": {
                    "created_at": {
                        "gte": filter_params.time_range.start_time,
                        "lte": filter_params.time_range.end_time
                    }
                }
            })

        # Add experiment_ids filter if provided
        experiment_id_field = 'experiment_id'
        if filter_params.experiment_ids:
            must_conditions.append({
                "terms": {
                    experiment_id_field: filter_params.experiment_ids
                }
            })

        # Add agent_versions filter if provided
        if filter_params.agent_versions:
            from shared.utils.agent_version import to_legacy_es_agent_version
            must_conditions.append({
                "terms": {
                    "agent_version": [to_legacy_es_agent_version(v) for v in filter_params.agent_versions]
                }
            })

        # Apply dashboard-level agent filters only if NO chart-level agent filters were processed
        # Use the flag we set earlier instead of re-querying
        if not chart_has_agent_filter:
            dashboard_agent_ids = self._apply_team_scoping_to_agent_filters(
                org_id=org_id,
                filter_params=filter_params,
                team_id=team_id,
                constrained_agent_ids=constrained_agent_ids
            )

            if dashboard_agent_ids:
                # Check if explicit agent filters exist (not just team scoping)
                has_explicit_agent_filter = bool(filter_params.agent_ids) or bool(filter_params.agent_template_ids)

                if has_explicit_agent_filter:
                    # Explicit agent filters: exclude tickets without agent_id
                    must_conditions.append({"terms": {"agent_id": dashboard_agent_ids}})
                else:
                    # Only team scoping (no explicit filters): include tickets without agent_id
                    # This allows email tickets and other agent-less tickets to appear in team-scoped views
                    should_clauses = []
                    should_clauses.append({"terms": {"agent_id": dashboard_agent_ids}})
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

        # Add languages filter if provided
        if hasattr(filter_params, 'languages') and filter_params.languages:
            pl_clauses = []
            for lang in filter_params.languages:
                pl_clauses.extend(_language_queries(lang))
            if pl_clauses:
                must_conditions.append({
                    "bool": {
                        "should": pl_clauses,
                        "minimum_should_match": 1
                    }
                })

        # 7. Custom fields filter (nested under session_analysis.custom_fields)
        self._append_custom_fields_filters_to_must(must_conditions, getattr(filter_params, 'custom_fields', None))

        # Add intents/sub_intents from global filter if provided (drilldown support)
        self._append_intent_filters_to_must(must_conditions, filter_params)

        # Build final bool query with must conditions
        bool_query = {}
        if must_conditions:
            bool_query["must"] = must_conditions

        # If we have no conditions at all, just match_all
        if not bool_query:
            final_query = {"match_all": {}}
        else:
            final_query = {"bool": bool_query}

        # Construct final top-level query
        query = {
            "query": final_query
        }

        return query

    def _get_on_click_data(self, filter_params: ChartFilterType, **filters) -> Optional[dict]:
        """
        Helper function to generate consistent on_click data based on field type.
        Can handle both single and multiple filters.
        
        Args:
            filter_params: ChartFilter object containing time range and other filter parameters
            **filters: Keyword arguments with field names and values
                Examples:
                - Single filter: field_name='status', value='completed'
                - Multiple filters: status='completed', tag='payment'
                - Time-based: timestamp=1234567890, interval='1h'
            
        Returns:
            Dictionary with on_click data formatted consistently for filtering
        """
        on_click = {}

        # Create TimeRange with the timestamp as the center point
        on_click['time_range'] = {
            'start_time': filter_params.time_range.start_time,
            'end_time': filter_params.time_range.end_time,
            'timezone': filter_params.time_range.timezone
        }
        
        # Add experiment_ids and agent_versions from filter_params
        if filter_params.experiment_ids:
            on_click['experiment_ids'] = filter_params.experiment_ids
        if filter_params.agent_versions:
            on_click['versions'] = filter_params.agent_versions
        
        # Handle field-specific data
        field_mapping = {
            'status': 'status',
            'agent': 'agents',
            'agent_name': 'agents',
            'agent_id': 'agents',
            'tag': 'tags',
            'sentiment': 'sentiments',
            'ticket_type': 'ticket_types',
            'reason': 'reasons',
            'intent': 'intents'
        }
        
        # Process field_name and value if provided
        if 'field_name' in filters and 'value' in filters:
            field = filters['field_name']
            value = filters['value']
            
            # Map the field to the correct filter key
            if field == 'session_analysis.tags':
                if 'tags' in on_click:
                    on_click['tags'] = list(set(on_click['tags'] + [value]))
                else:
                    on_click['tags'] = [value]
            elif field == 'session_analysis.sentiment':
                if 'sentiments' in on_click:
                    on_click['sentiments'] = list(set(on_click['sentiments'] + [value]))
                else:
                    on_click['sentiments'] = [value]
            elif field == 'status':
                if 'status' in on_click:
                    on_click['status'] = list(set(on_click['status'] + [value]))
                else:
                    on_click['status'] = [value]
            elif field == 'agent_id':
                if 'agents' in on_click:
                    on_click['agents'] = list(set(on_click['agents'] + [value]))
                else:
                    on_click['agents'] = [value]
            elif field == 'ticket_type':
                if 'ticket_types' in on_click:
                    on_click['ticket_types'] = list(set(on_click['ticket_types'] + [value]))
                else:
                    on_click['ticket_types'] = [value]
            elif field == 'reason':
                if 'reasons' in on_click:
                    on_click['reasons'] = list(set(on_click['reasons'] + [value]))
                else:
                    on_click['reasons'] = [value]
            elif field == 'api_metrics.name':
                if 'api_names' in on_click:
                    on_click['api_names'] = list(set(on_click['api_names'] + [value]))
                else:
                    on_click['api_names'] = [value]
            elif field == 'api_metrics.status':
                if 'api_statuses' in on_click:
                    on_click['api_statuses'] = list(set(on_click['api_statuses'] + [value]))
                else:
                    on_click['api_statuses'] = [value]
            elif field == 'repeat_session':
                if 'repeat_sessions' in on_click:
                    on_click['repeat_sessions'] = list(set(on_click['repeat_sessions'] + [value]))
                else:
                    on_click['repeat_sessions'] = [value]
            elif field == 'call_medium':
                if 'call_mediums' in on_click:
                    on_click['call_mediums'] = list(set(on_click['call_mediums'] + [value]))
                else:
                    on_click['call_mediums'] = [value]
            elif field == 'session_analysis.resolution_status':
                if 'resolution_statuses' in on_click:
                    on_click['resolution_statuses'] = list(set(on_click['resolution_statuses'] + [value]))
                else:
                    on_click['resolution_statuses'] = [value]
            elif field == 'intent':
                if 'intents' in on_click:
                    on_click['intents'] = list(set(on_click['intents'] + [value]))
                else:
                    on_click['intents'] = [value]
            elif field == 'language':
                if 'languages' in on_click:
                    on_click['languages'] = list(set(on_click['languages'] + [value]))
                else:
                    on_click['languages'] = [value]
            elif field == 'dwr.result':
                if 'dwr_results' in on_click:
                    on_click['dwr_results'] = list(set(on_click['dwr_results'] + [value]))
                else:
                    on_click['dwr_results'] = [value]
            elif field == 'dwr.capture_method':
                if 'dwr_capture_methods' in on_click:
                    on_click['dwr_capture_methods'] = list(set(on_click['dwr_capture_methods'] + [value]))
                else:
                    on_click['dwr_capture_methods'] = [value]
        
        # Process each filter
        for field, value in filters.items():
            if field in field_mapping:
                target_field = field_mapping[field]
                # Convert single value to list for consistency
                if not isinstance(value, list):
                    value = [value]
                on_click[target_field] = value
            elif field in ['field_name', 'value', 'timestamp', 'interval']:
                # Skip special parameters
                continue
            elif field in ['status', 'agents', 'tags', 'sentiments', 'ticket_types', 'reasons', 'api_names', 'api_statuses', 'repeat_sessions', 'call_mediums', 'resolution_statuses', 'intents', 'languages', 'dwr_results', 'dwr_capture_methods']:
                # Handle direct field names
                if not isinstance(value, list):
                    value = [value]
                on_click[field] = value
                
        return on_click

    def _get_trend(self, current_value: float, previous_value: float) -> str:
        """
        Helper method to determine trend based on current and previous values.
        
        Args:
            current_value: The current value to compare
            previous_value: The previous value to compare against
            
        Returns:
            str: 'up' if current > previous, 'down' if current < previous, 'constant' if equal
        """
        if current_value > previous_value:
            return 'up'
        elif current_value < previous_value:
            return 'down'
        return 'constant'

    def _get_chart_metrics(self, chart, org_id, filter_params, unique_labels=None, team_id: Optional[str] = None):
        """
        Helper function to build metrics array based on chart.metric_types
        
        Args:
            chart: The chart configuration object
            org_id: Organization ID
            filter_params: Current filter parameters
            team_id: Optional team ID for team scoping
            
        Returns:
            List of metric objects to include in the chart response
        """
        metrics = []
        
        ticket_medium = filter_params.ticket_medium

        # Skip if no metric_types defined
        if not hasattr(chart, 'metric_types') or not chart.metric_types:
            return metrics
                
        # Convert agent template IDs to agent IDs for metrics
        if filter_params.agent_template_ids:
            agent_ids = self._get_agent_ids_from_template_ids(org_id, filter_params.agent_template_ids)
            if agent_ids:
                filter_params.agent_ids = agent_ids
                filter_params.agents = agent_ids
        
        # Create filter values from chart filters
        filter_values = {}
        chart_filters = chart.chart_filters.all()
        for chart_filter in chart_filters:
            if hasattr(chart_filter, 'field'):
                if chart_filter.field == FilterField.STATUS.value:
                    filter_values['status'] = chart_filter.values
                elif chart_filter.field == FilterField.AGENT.value:
                    filter_values['agents'] = chart_filter.values
                elif chart_filter.field == FilterField.AGENT_ID.value:
                    filter_values['agent_ids'] = chart_filter.values
                elif chart_filter.field == FilterField.AGENT_TEMPLATE.value:
                    agent_ids = self._get_agent_ids_from_template_ids(org_id, chart_filter.values)
                    if agent_ids:
                        filter_values['agents'] = agent_ids
                elif chart_filter.field == FilterField.TAG.value:
                    filter_values['tags'] = chart_filter.values
                elif chart_filter.field == FilterField.TICKET_TYPE.value:
                    filter_values['ticket_types'] = chart_filter.values
                elif chart_filter.field == FilterField.SENTIMENT.value:
                    filter_values['sentiments'] = chart_filter.values
                elif chart_filter.field == FilterField.API_NAME.value:
                    filter_values['api_names'] = chart_filter.values
                elif chart_filter.field == FilterField.API_STATUS.value:
                    filter_values['api_statuses'] = chart_filter.values
                elif chart_filter.field == FilterField.REPEAT_SESSION.value:
                    filter_values['repeat_sessions'] = chart_filter.values
                elif chart_filter.field == FilterField.IS_AMAZON_CONNECT.value:
                    filter_values['amazon_connects'] = chart_filter.values
                elif chart_filter.field == FilterField.CALL_MEDIUM.value:
                    filter_values['call_mediums'] = chart_filter.values
                elif chart_filter.field == FilterField.RESOLUTION_STATUS.value:
                    filter_values['resolution_statuses'] = chart_filter.values
                elif chart_filter.field == FilterField.INTENT.value:
                    filter_values['intents'] = chart_filter.values
                elif chart_filter.field == FilterField.LANGUAGE.value:
                    filter_values['languages'] = chart_filter.values
                elif chart_filter.field == FilterField.SMS_SUCCESS.value:
                    filter_values['sms_success'] = chart_filter.values
        
        # Merge dashboard-level filters so totals reflect drill-down
        filter_values = self._merge_intents_and_subintents(filter_values, filter_params)

        # Chart-level agent filters override dashboard-level filters
        # Remove from filter_values to avoid duplicate argument error
        chart_agent_ids = filter_values.pop('agent_ids', None)
        chart_agents = filter_values.pop('agents', None)

        # Determine final agent_ids: chart filters take precedence
        final_agent_ids = chart_agent_ids or chart_agents or filter_params.agent_ids

        # Check if we have explicit agent filtering (not just team scoping)
        has_explicit_agent_filter = bool(chart_agent_ids) or bool(chart_agents) or bool(filter_params.agent_ids) or bool(filter_params.agent_template_ids)

        # TEAM SCOPING: Apply team constraint to agent filters in metrics
        final_agent_ids = self._constrain_agent_ids_to_team(
            org_id=org_id,
            agent_ids=final_agent_ids,
            team_id=team_id
        )

        # For metrics: When team scoping without explicit filters, don't pass agent_ids
        # This ensures tickets without agent_id (email/chat) are included in the count
        if team_id and not has_explicit_agent_filter:
            # Team-only scoping: pass None to include tickets without agent_id
            final_agent_ids = None

        # Get current and previous period total counts
        current_total, previous_total = tickets_service.get_ticket_count_and_previous_count(
            org_id=org_id,
            ticket_medium=filter_params.ticket_medium,
            time_range=filter_params.time_range,
            ticket_types=filter_params.ticket_types,
            experiment_ids=filter_params.experiment_ids,
            agent_versions=filter_params.agent_versions,
            agent_ids=final_agent_ids,  # None for team-only scoping to include tickets without agents
            sms_success=filter_params.sms_success,
            **filter_values
        )
        
        # Calculate change percentage for total
        change_percentage = ((current_total - previous_total) / previous_total * 100) if previous_total > 0 else 0
        trend = self._get_trend(current_value=current_total, previous_value=previous_total)
        
        # Add requested metrics
        for metric_type in chart.metric_types:
            if metric_type == MetricType.TOTAL:
                metrics.append({
                    'label': 'Total',
                    'value': current_total,
                    'previous_value': previous_total,
                    'change': round(change_percentage, 1),
                    'trend': trend,
                    'unit': 'count',
                    'versions': filter_params.agent_versions if filter_params.agent_versions else []
                })
            elif metric_type == MetricType.AVERAGE and unique_labels:
                # For previous period, we need to get the data to calculate proper average
                previous_time_range = TimeRange(
                    start_time=filter_params.time_range.start_time - (filter_params.time_range.end_time - filter_params.time_range.start_time),
                    end_time=filter_params.time_range.start_time
                )
                
                # Make a similar query with previous time range to get period-specific data
                previous_query = self._build_chart_query(org_id, filter_params, chart, team_id=team_id)
                previous_query["query"]["bool"]["must"][0]["range"]["created_at"] = {
                    "gte": previous_time_range.start_time,
                    "lte": previous_time_range.end_time
                }
                
                # Get previous period data points
                if ticket_medium == TicketMedium.CHAT:
                    previous_response = self.elastic_client.client.search(index=self.elastic_client.get_ticket_index(org_id), body=previous_query)
                elif ticket_medium == TicketMedium.EMAIL:
                    previous_response = self.elastic_client.client.search(index=self.elastic_client.get_email_ticket_index(org_id), body=previous_query)
                else:
                    previous_response = self.elastic_client.client.search(index=self.elastic_client.get_voice_ticket_read_index(org_id), body=previous_query)

                previous_data = previous_response['hits']['hits']
                
                # Count distinct days/periods in previous data
                previous_unique_labels = set()
                for hit in previous_data:
                    label = hit['_source'].get('created_at')
                    if label:
                        previous_unique_labels.add(label)
                
                # Calculate averages with period-specific counts
                current_avg = round(current_total / len(unique_labels), 1) if unique_labels else 0
                previous_avg = round(previous_total / len(previous_unique_labels), 1) if previous_unique_labels else 0
                
                # Calculate percentage change for average specifically
                avg_change_percentage = ((current_avg - previous_avg) / previous_avg * 100) if previous_avg > 0 else 0
                avg_trend = self._get_trend(current_value=current_avg, previous_value=previous_avg)
                
                metrics.append({
                    'label': 'Average',
                    'value': current_avg,
                    'previous_value': previous_avg,
                    'change': round(avg_change_percentage, 1),
                    'trend': avg_trend,
                    'unit': 'count',
                    'versions': filter_params.agent_versions if filter_params.agent_versions else []
                })
            elif metric_type == MetricType.TRANSFERRED:
                # Get transferred ticket counts
                transferred_filter = filter_values.copy()
                transferred_filter['resolution_statuses'] = [ResolutionStatus.TRANSFERRED]
                current_transferred, previous_transferred = tickets_service.get_ticket_count_and_previous_count(
                    org_id=org_id,
                    ticket_medium=filter_params.ticket_medium,
                    time_range=filter_params.time_range,
                    ticket_types=filter_params.ticket_types,
                    experiment_ids=filter_params.experiment_ids,
                    agent_versions=filter_params.agent_versions,
                    agent_ids=final_agent_ids,  # Use metrics-specific agent filtering
                    sms_success=filter_params.sms_success,
                    **transferred_filter
                )
                
                # Calculate change percentage
                transfer_change = ((current_transferred - previous_transferred) / previous_transferred * 100) if previous_transferred > 0 else 0
                transfer_trend = self._get_trend(current_value=current_transferred, previous_value=previous_transferred)
                
                metrics.append({
                    'label': 'Transferred',
                    'value': current_transferred,
                    'previous_value': previous_transferred,
                    'change': round(transfer_change, 1),
                    'trend': transfer_trend,
                    'unit': 'count',
                    'versions': filter_params.agent_versions if filter_params.agent_versions else []
                })
            elif metric_type == MetricType.TRANSFER_RATE:
                # For denominator: all tickets (no filters unless special ones)
                # Get total tickets for the period
                denominator_filters = {}
                if 'amazon_connects' in filter_values:
                    denominator_filters['amazon_connects'] = filter_values['amazon_connects']

                if 'intents' in filter_values:
                    denominator_filters['intents'] = filter_values['intents']

                current_total, previous_total = tickets_service.get_ticket_count_and_previous_count(
                    org_id=org_id,
                    ticket_medium=filter_params.ticket_medium,
                    time_range=filter_params.time_range,
                    ticket_types=filter_params.ticket_types,
                    experiment_ids=filter_params.experiment_ids,
                    agent_versions=filter_params.agent_versions,
                    agent_ids=final_agent_ids,  # Use metrics-specific agent filtering
                    languages=filter_params.languages,
                    sms_success=filter_params.sms_success,
                    **denominator_filters
                )

                # For numerator: all filters + status=transferred
                numerator_filters = filter_values.copy()
                numerator_filters['resolution_statuses'] = [ResolutionStatus.TRANSFERRED]
                current_transferred, previous_transferred = tickets_service.get_ticket_count_and_previous_count(
                    org_id=org_id,
                    ticket_medium=filter_params.ticket_medium,
                    time_range=filter_params.time_range,
                    ticket_types=filter_params.ticket_types,
                    experiment_ids=filter_params.experiment_ids,
                    agent_versions=filter_params.agent_versions,
                    agent_ids=final_agent_ids,  # Use metrics-specific agent filtering
                    sms_success=filter_params.sms_success,
                    **numerator_filters
                )

                # Calculate rates
                current_rate = (current_transferred / current_total * 100) if current_total > 0 else 0
                previous_rate = (previous_transferred / previous_total * 100) if previous_total > 0 else 0
                rate_change = current_rate - previous_rate
                rate_trend = self._get_trend(current_value=current_rate, previous_value=previous_rate)
                
                metrics.append({
                    'label': 'Transfer Rate',
                    'value': round(current_rate, 1),
                    'previous_value': round(previous_rate, 1),
                    'change': round(rate_change, 1),
                    'trend': rate_trend,
                    'unit': 'percentage',
                    'versions': filter_params.agent_versions if filter_params.agent_versions else []
                })
            elif metric_type == MetricType.RESOLVED:
                # Get resolved ticket counts (user_ended + agent_ended)
                resolved_filter = filter_values.copy()
                resolved_filter['resolution_statuses'] = [ResolutionStatus.RESOLVED]
                current_resolved, previous_resolved = tickets_service.get_ticket_count_and_previous_count(
                    org_id=org_id,
                    ticket_medium=filter_params.ticket_medium,
                    time_range=filter_params.time_range,
                    ticket_types=filter_params.ticket_types,
                    experiment_ids=filter_params.experiment_ids,
                    agent_versions=filter_params.agent_versions,
                    agent_ids=final_agent_ids,  # Use metrics-specific agent filtering
                    sms_success=filter_params.sms_success,
                    **resolved_filter
                )
                
                # Calculate change percentage
                resolved_change = ((current_resolved - previous_resolved) / previous_resolved * 100) if previous_resolved > 0 else 0
                resolved_trend = self._get_trend(current_value=current_resolved, previous_value=previous_resolved)
                
                metrics.append({
                    'label': 'Resolved',
                    'value': current_resolved,
                    'previous_value': previous_resolved,
                    'change': round(resolved_change, 1),
                    'trend': resolved_trend,
                    'unit': 'count',
                    'versions': filter_params.agent_versions if filter_params.agent_versions else []
                })
            elif metric_type == MetricType.RESOLUTION_RATE:
                # For denominator: all tickets (no filters unless special)
                denominator_filters = {}
                if 'amazon_connects' in filter_values:
                    denominator_filters['amazon_connects'] = filter_values['amazon_connects']

                if 'intents' in filter_values:
                    denominator_filters['intents'] = filter_values['intents']

                current_total, previous_total = tickets_service.get_ticket_count_and_previous_count(
                    org_id=org_id,
                    ticket_medium=filter_params.ticket_medium,
                    time_range=filter_params.time_range,
                    ticket_types=filter_params.ticket_types,
                    experiment_ids=filter_params.experiment_ids,
                    agent_versions=filter_params.agent_versions,
                    agent_ids=final_agent_ids,  # Use metrics-specific agent filtering
                    languages=filter_params.languages,
                    sms_success=filter_params.sms_success,
                    **denominator_filters
                )

                # For numerator: all filters + status=resolved
                numerator_filters = filter_values.copy()
                numerator_filters['resolution_statuses'] = [ResolutionStatus.RESOLVED]
                current_resolved, previous_resolved = tickets_service.get_ticket_count_and_previous_count(
                    org_id=org_id,
                    ticket_medium=filter_params.ticket_medium,
                    time_range=filter_params.time_range,
                    ticket_types=filter_params.ticket_types,
                    experiment_ids=filter_params.experiment_ids,
                    agent_versions=filter_params.agent_versions,
                    agent_ids=final_agent_ids,  # Use metrics-specific agent filtering
                    sms_success=filter_params.sms_success,
                    **numerator_filters
                )
                
                # Calculate rates
                current_rate = (current_resolved / current_total * 100) if current_total > 0 else 0
                previous_rate = (previous_resolved / previous_total * 100) if previous_total > 0 else 0
                rate_change = current_rate - previous_rate
                rate_trend = self._get_trend(current_value=current_rate, previous_value=previous_rate)
                
                metrics.append({
                    'label': 'Resolution Rate',
                    'value': round(current_rate, 1),
                    'previous_value': round(previous_rate, 1),
                    'change': round(rate_change, 1),
                    'trend': rate_trend,
                    'unit': 'percentage',
                    'versions': filter_params.agent_versions if filter_params.agent_versions else []
                })
        
        return metrics 

    def _build_chart_response(self, chart, chart_data, prior_chart_data=None, metrics=None, extra_data=None, is_show_legend=None, filter_params=None, y_axis=None):
        """
        Helper function to build a consistent chart response object

                
        Args:
            chart: The chart configuration object
            chart_data: Data specific to the chart
            prior_chart_data: Data specific to the prior period of the chart
            metrics: Optional metrics array
            extra_data: Optional additional data to include
            is_show_legend: Whether to show legend, defaults to chart setting
            filter_params: Filter parameters that may contain timezone info
            
        Returns:
            Formatted chart response object
        """
        # Set defaults
        if is_show_legend is None and hasattr(chart, 'is_show_legend'):
            is_show_legend = chart.is_show_legend
        
        # Build basic response
        response = {
            'id': chart.id,
            'title': chart.title,
            'type': chart.chart_type,
            'position': {
                'xPos': chart.position_x,
                'yPos': chart.position_y,
                'xSpan': chart.width,
                'ySpan': chart.height
            }
        }        

        # Add legend setting if applicable
        if is_show_legend is not None:
            response['is_show_legend'] = is_show_legend
            
        # Add data section
        response['data'] = {}
        
        # Add chart data if provided
        if chart_data is not None:
            response['data']['chart_data'] = chart_data
        
        # Add prior period chart data if provided
        if prior_chart_data is not None:
            response['data']['prior_period_chart_data'] = prior_chart_data
            
        # Add metrics if provided
        if metrics is not None:
            response['data']['metrics'] = metrics

        # Add y_axis if provided
        if y_axis is not None:
            response['data']['y_axis'] = y_axis
            
        # Add timezone from filter_params if available, otherwise use UTC
        timezone = DEFAULT_TIMEZONE
        if filter_params and hasattr(filter_params, 'time_range') and hasattr(filter_params.time_range, 'timezone'):
            timezone = filter_params.time_range.timezone
        response['data']['timezone'] = timezone
            
        # Add any extra data
        if extra_data:
            response['data'].update(extra_data)
            
        return response

    def _get_agent_name_mapping(self, agent_ids: list) -> dict:
        """Helper method to get agent names from IDs"""
        agent_mapping = {}
        if agent_ids:
            agents = Agent.objects.filter(id__in=agent_ids)
            for agent in agents:
                agent_mapping[agent.id] = agent.name
        return agent_mapping

    def _format_agent_value(self, value: str, agent_mapping: dict) -> str:
        """Helper method to format agent value, returns agent template name if available"""
        if value in agent_mapping:
            return agent_mapping[value]
        return value

    def _get_agent_mapping(self, org_id: str, filter_params: ChartFilterType, chart: DashboardViewChart, index: str, team_id: Optional[str] = None) -> dict:
        """
        Helper method to get agent name mapping for a given query.
        
        Args:
            org_id: Organization ID
            filter_params: Filter parameters
            chart: Chart configuration
            index: Elasticsearch index
            team_id: Optional team ID for team scoping
            
        Returns:
            dict: Mapping of agent IDs to template names
        """
        agent_mapping = {}
        agent_query = self._build_chart_query(org_id, filter_params, chart, team_id=team_id)
        agent_query.update({
            "size": 0,
            "aggs": {
                "unique_agents": {
                    "terms": {
                        "field": "agent_id",
                        "size": 1000
                    }
                }
            }
        })
        
        try:
            agent_response = self.elastic_client.client.search(index=index, body=agent_query)
            if 'aggregations' in agent_response:
                agent_ids = [bucket['key'] for bucket in agent_response['aggregations']['unique_agents']['buckets']]

                agent_templates = AgentTemplate.objects.filter(
                    org_id=org_id,
                    agents__id__in=agent_ids
                ).prefetch_related('agents').distinct()
                                
                # Create a mapping of agent ID to template name
                for template in agent_templates:
                    for agent in template.agents.all():
                        if agent.id in agent_ids:
                            agent_mapping[agent.id] = {
                                'agent_name': template.name,
                                'agent_id': template.id
                            }
                                
        except Exception as e:
            Backend.error(f"Error fetching agent IDs: {str(e)}")
            
        return agent_mapping

    def _get_previous_time_range(self, time_range: TimeRange) -> TimeRange:
        """
        Helper method to get previous time range based on current time range.
        
        Args:
            time_range: Current time range
            
        Returns:
            TimeRange: Previous time range of same duration
        """
        duration = time_range.end_time - time_range.start_time
        return TimeRange(
            start_time=time_range.start_time - duration,
            end_time=time_range.start_time
        )

    def _normalize_dwr_result_value(self, v: Any) -> Optional[str]:
        """Normalize various DWR result inputs to ES-stored lowercase values.

        Accepts enum-like values (YES/NO/UNCLEAR) and human labels (Resolved/Unresolved/Unclear).
        Returns one of: 'yes' | 'no' | 'unclear' or None if unrecognized.
        """
        try:
            s = str(v).strip().lower()
        except Exception:
            return None
        if s in ("yes", "resolved"):
            return "yes"
        if s in ("no", "unresolved"):
            return "no"
        if s in ("unclear", "unknown"):
            return "unclear"
        return None

    def _format_dwr_label(self, v: Any) -> str:
        try:
            s = str(v).strip().lower()
        except Exception:
            return str(v)
        if s in ("yes", "resolved"):
            return "Resolved"
        if s in ("no", "unresolved"):
            return "Unresolved"
        if s in ("unclear", "unknown"):
            return "Unclear"
        return str(v).title()

    def _get_filter_values_from_chart_filters(self, chart_filters, org_id: Optional[str] = None) -> tuple:
        """
        Helper method to extract filter values from chart filters.
        
        Args:
            chart_filters: QuerySet of chart filters
            org_id: Organization ID to scope custom field lookups (required for custom field filtering)
            
        Returns:
            tuple: (filter_values dict, all_filter_values list)
        """
        filter_values = {}
        all_filter_values = []
        field_to_values = {}
        
        for chart_filter in chart_filters:
            field = chart_filter.field
            if field not in field_to_values:
                field_to_values[field] = []
            
            values = chart_filter.values or []
            field_to_values[field].extend(values)
            all_filter_values.extend(values)
        
        normalize_dwr = self._normalize_dwr_result_value

        for field, values in field_to_values.items():
            if not values:
                continue
                
            if field == FilterField.STATUS.value:
                filter_values['status'] = values
            elif field == FilterField.AGENT.value:
                filter_values['agents'] = values
            elif field == FilterField.AGENT_ID.value:
                filter_values['agent_ids'] = values
            elif field == FilterField.AGENT_TEMPLATE.value:
                filter_values['agent_templates'] = values
            elif field == FilterField.TAG.value:
                filter_values['tags'] = values
            elif field == FilterField.TICKET_TYPE.value:
                filter_values['ticket_types'] = values
            elif field == FilterField.SENTIMENT.value:
                filter_values['sentiments'] = values
            elif field == FilterField.API_NAME.value:
                filter_values['api_names'] = values
            elif field == FilterField.API_STATUS.value:
                filter_values['api_statuses'] = values
            elif field == FilterField.REPEAT_SESSION.value:
                filter_values['repeat_sessions'] = values
            elif field == FilterField.IS_AMAZON_CONNECT.value:
                filter_values['amazon_connects'] = values
            elif field == FilterField.CALL_MEDIUM.value:
                filter_values['call_mediums'] = values
            elif field == FilterField.RESOLUTION_STATUS.value:
                filter_values['resolution_statuses'] = values
            elif field == FilterField.INTENT.value:
                filter_values['intents'] = values
            elif field == FilterField.LANGUAGE.value:
                filter_values['languages'] = values
            elif field == FilterField.SMS_SUCCESS.value:
                filter_values['sms_success'] = values
            elif field == FilterField.DWR_RESULT.value:
                normalized = []
                for v in values:
                    nv = normalize_dwr(v)
                    if nv:
                        normalized.append(nv)
                if normalized:
                    filter_values['dwr_results'] = normalized
            elif field == FilterField.DWR_CAPTURE_METHOD.value:
                methods = []
                for v in values:
                    s = str(v).strip().lower()
                    if s in ("voice", "sms"):
                        methods.append(s)
                if methods:
                    filter_values['dwr_capture_methods'] = methods
            elif field == FilterField.DWR_EXISTS.value:
                filter_values['dwr_exists'] = values
            elif field == FilterField.DWR_QUESTION_ASKED.value:
                filter_values['dwr_question_asked'] = values
            else:
                # Attempt to interpret unknown field as a Custom Field by NAME
                # and collect into filter_values.custom_fields for metric charts
                # Must scope by org_id to prevent cross-tenant data leakage
                cf_def = None
                try:
                    if CustomFieldDefinition is not None and org_id:
                        # Scope custom field lookup to organization via attachments
                        # Find custom field definition by name that has an attachment in this org
                        cf_attachment = CustomFieldAttachment.objects.filter(
                            org_id=org_id,
                            custom_field__name=field,
                            enabled=True
                        ).select_related('custom_field').first()
                        if cf_attachment:
                            cf_def = cf_attachment.custom_field
                except Exception:
                    cf_def = None

                if cf_def and values:
                    if 'custom_fields' not in filter_values or filter_values.get('custom_fields') is None:
                        filter_values['custom_fields'] = {}

                    # Normalize booleans for BOOLEAN CFs; pass through for others
                    selected_values = list(values)
                    try:
                        if CustomFieldType and getattr(cf_def, 'field_type', None) == CustomFieldType.BOOLEAN.value:
                            selected_values = [v if isinstance(v, bool) else str(v).strip().lower() == 'true' for v in selected_values]
                    except Exception:
                        # Non-fatal; use original values
                        selected_values = list(values)

                    # Map by CF ID so tickets_service can resolve the definition once
                    filter_values['custom_fields'][cf_def.id] = selected_values

        return {k: v for k, v in filter_values.items() if v}, all_filter_values

    def _get_on_click_filter(self, ticket_medium: TicketMedium, filter_values: dict, filter_params: ChartFilterType = None) -> Optional[dict]:
        """
        Helper method to create on_click filter from filter values.
        
        Args:
            ticket_medium: The ticket medium
            filter_values: Dictionary of filter values
            filter_params: ChartFilter object containing experiment_ids and agent_versions
            
        Returns:
            Optional[dict]: On click filter or None if special case
        """
        on_click_filter = {}
        
        # Add experiment_ids and agent_versions from filter_params if available
        if filter_params:
            if filter_params.experiment_ids:
                on_click_filter['experiment_ids'] = filter_params.experiment_ids
            if filter_params.agent_versions:
                on_click_filter['versions'] = filter_params.agent_versions
        
        for key, values in filter_values.items():
            if (
                key == 'status'
                and any(
                    status == TicketStatus.STARTED
                    or (
                        ticket_medium == TicketMedium.EMAIL
                        and status in (TicketStatus.PROCESSING, TicketStatus.PENDING)
                    )
                    for status in values
                )
            ):
                return None
            on_click_filter[key] = values
        return on_click_filter

    # helpers for intents/sub-intents handling
    def _merge_intents_and_subintents(self, filter_values: dict, filter_params: ChartFilterType) -> dict:
        """Merge global drilldown intents/sub_intents into chart-level filter values.

        Ensures stats and on_click use both dashboard-level and chart-level selections.
        """
        try:
            if getattr(filter_params, 'intents', None):
                if 'intents' in filter_values and filter_values['intents']:
                    filter_values['intents'] = list({*filter_values['intents'], *filter_params.intents})
                else:
                    filter_values['intents'] = list(filter_params.intents)

            if getattr(filter_params, 'sub_intents', None):
                if 'sub_intents' in filter_values and filter_values['sub_intents']:
                    filter_values['sub_intents'] = list({*filter_values['sub_intents'], *filter_params.sub_intents})
                else:
                    filter_values['sub_intents'] = list(filter_params.sub_intents)
        except Exception:
            pass
        return filter_values

    def _append_intent_filters_to_must(self, must_conditions: list, filter_params: ChartFilterType) -> None:
        """Append intents/sub_intents filters to an ES bool.must list.

        - intents: regular terms filter
        - sub_intents: map positional path to subintent_levels.l{n} terms
        """
        try:
            if hasattr(filter_params, 'intents') and getattr(filter_params, 'intents'):
                must_conditions.append({
                    "terms": {"intent": getattr(filter_params, 'intents')}
                })

            if hasattr(filter_params, 'sub_intents') and getattr(filter_params, 'sub_intents'):
                for position, sub_intent in enumerate(getattr(filter_params, 'sub_intents') or []):
                    level_field = f"subintent_levels.l{position + 1}"
                    must_conditions.append({"term": {level_field: sub_intent}})
        except Exception:
            pass

    def _append_custom_fields_filters_to_must(self, must_conditions: list, custom_fields_map: Optional[dict]) -> None:
        """Append custom fields filters (selectors/booleans/numbers/strings) as nested queries.

        Reuses the same semantics as tickets table filtering, matching on:
        - session_analysis.custom_fields.name == CustomFieldDefinition.name
        - ...string_val / boolean_val / number_val based on field type
        - presence via "__presence__"
        """
        if not custom_fields_map:
            return
        for custom_field_id, selected_values in (custom_fields_map or {}).items():
            if not selected_values:
                continue
            try:
                cf_def = CustomFieldDefinition.objects.get(id=custom_field_id)
            except Exception:
                continue
            cf_filter = cf_build_nested_filter(cf_def, selected_values)
            if cf_filter:
                must_conditions.append(cf_filter)

    def _build_group_terms_agg(self, group_field: str, next_position: int) -> dict:
        """Return a terms aggregation config for grouping by group_field.

        For sub_intents drilldown, select the next subintent level field.
        """
        if group_field == 'sub_intents':
            level_field = f"subintent_levels.l{next_position + 1}"
            return {
                "terms": {
                    "field": level_field,
                    "size": 100,
                    "min_doc_count": 0
                }
            }
        else:
            return {
                "terms": {
                    "field": group_field,
                    "size": 100,
                    "min_doc_count": 0,
                    "missing": False if group_field == "repeat_session" else "unknown"
                }
            }

    def _get_group_field_and_y_axis(self, chart, field_mapping):
        """Helper to determine group field and y-axis label from chart filters."""
        chart_filters = chart.chart_filters.all()
        filter_fields = []
        for chart_filter in chart_filters:
            field = field_mapping.get(chart_filter.field)
            if field:
                filter_fields.append(field)
        
        group_field = filter_fields[0] if filter_fields else None
        y_axis = BAR_CHART_Y_AXIS_FIELDS.get(group_field)
        return group_field, y_axis

    def _process_column_chart(self, org_id: str, chart: DashboardViewChart, filter_params: ChartFilterType, query: dict, field_mapping: dict, index: str, team_id: Optional[str] = None) -> Optional[DashboardViewChartResponse]:
        """Delegate to column_chart_processor.process()"""
        return self.column_chart_processor.process(org_id, chart, filter_params, query, field_mapping, index, team_id)

    def _process_pie_chart(self, org_id: str, chart: DashboardViewChart, filter_params: ChartFilterType, query: dict, field_mapping: dict, index: str, team_id: Optional[str] = None) -> Optional[DashboardViewChartResponse]:
        """Delegate to pie_chart_processor.process()"""
        return self.pie_chart_processor.process(org_id, chart, filter_params, query, field_mapping, index, team_id)

    def get_voice_chart_tickets(self, org_id: str, chart: DashboardViewChart, filter_params: ChartFilterType, team_id: Optional[str] = None) -> DashboardViewChartResponse:
        """
        Get voice tickets based on filter parameters. This is the main method for retrieving tickets

        Returns:
            DashboardViewChartResponse: Formatted chart data
        """
        try:
            # TODO Comment it back out before merging
            # org_id = "da5f987a-59ad-42b6-95bd-483c80256ff4"

            index: str = self.elastic_client.get_voice_ticket_read_index(org_id)   

            if chart.chart_type == DashboardChartType.INSIGHTS: #TODO: filter by experiment IDs somehow / figure this out 
                # TODO Comment it back out before merging
                # org_id = "da0364c3-44e9-4421-947f-e314f5246e12"
                return self._process_insights_chart(org_id, chart=chart, filter_params=filter_params, team_id=team_id)

            # For charts that don't need query building
            if chart.chart_type in (DashboardChartType.TOTAL,
                                    DashboardChartType.PERCENTAGE,
                                    DashboardChartType.AVERAGE,
                                    DashboardChartType.P50,
                                    DashboardChartType.P90,
                                    DashboardChartType.P95):
                return self._process_metric_chart(org_id, chart, filter_params, team_id=team_id)

            # Build query with chart filters
            query: dict = self._build_chart_query(org_id, filter_params, chart, team_id=team_id)

            # Map filter fields to source field names
            field_mapping = {
                FilterField.STATUS.value: 'status',
                FilterField.AGENT_TEMPLATE.value: 'agent_template_id',
                FilterField.AGENT.value: 'agent_id',
                FilterField.AGENT_ID.value: 'agent_id',
                FilterField.TAG.value: 'session_analysis.tags',
                FilterField.SENTIMENT.value: 'session_analysis.sentiment',
                FilterField.DURATION_SECONDS.value: 'duration_seconds',
                FilterField.CALL_DURATION_PERCENTILE.value: 'duration_seconds',
                FilterField.API_DURATION_MS.value: 'api_metrics.duration_ms',
                FilterField.REASON.value: self._get_reason_field(filter_params.ticket_medium),
                FilterField.API_NAME.value: 'api_metrics.name',
                FilterField.API_STATUS.value: 'api_metrics.status',
                FilterField.API_DURATION_BUCKETS.value: 'api_metrics.duration_ms',
                FilterField.REPEAT_SESSION.value: 'repeat_session',
                FilterField.IS_AMAZON_CONNECT.value: 'is_amazon_connect',
                FilterField.CALL_MEDIUM.value: 'call_medium',
                FilterField.INTENT.value: 'intent',
                FilterField.RESOLUTION_STATUS.value: 'session_analysis.resolution_status',
                FilterField.CREATED_AT.value: 'created_at',
                FilterField.LANGUAGE.value: 'language',
                FilterField.SMS_SUCCESS.value: 'tool_logs_v2.success',
                FilterField.DWR_RESULT.value: 'dwr.result',
                FilterField.DWR_CAPTURE_METHOD.value: 'dwr.capture_method',
                FilterField.DWR_EXISTS.value: 'dwr',  # For existence checks
                FilterField.DWR_QUESTION_ASKED.value: 'dwr.question_asked',
                FilterField.AVERAGE_LATENCY.value: 'average_latency',
                FilterField.HALLUCINATION_SEVERITY.value: 'hallucination_beta.severity',
                FilterField.HALLUCINATION_TYPE.value: 'hallucination_beta.type',
                FilterField.HIGH_LATENCY.value: FilterField.HIGH_LATENCY.value,  # Special computed field
            }

            # Process based on chart type
            if chart.chart_type == DashboardChartType.COLUMN:
                return self._process_column_chart(org_id, chart, filter_params, query, field_mapping, index, team_id=team_id)
            elif chart.chart_type == DashboardChartType.PIE:
                return self._process_pie_chart(org_id, chart, filter_params, query, field_mapping, index, team_id=team_id)
            elif chart.chart_type == DashboardChartType.DISTRIBUTION_TABLE:
                return self._process_distribution_table(org_id, chart, filter_params, query, field_mapping, index, team_id=team_id)
            elif chart.chart_type == DashboardChartType.LINE:
                return self._process_line_chart(org_id, chart, filter_params, query, field_mapping, index, team_id=team_id)
            elif chart.chart_type == DashboardChartType.BAR:
                return self._process_bar_chart(org_id, chart, filter_params, query, field_mapping, index, team_id=team_id)

            return None

        except Exception as e:
            Backend.error(f"Error in get_voice_tickets: {str(e)}, traceback: {traceback.format_exc()}")
            # Return empty response instead of raising an exception
            return None
        
    def get_chat_chart_tickets(self, org_id: str, chart: DashboardViewChart, filter_params: ChartFilterType, team_id: Optional[str] = None) -> DashboardViewChartResponse:
        """
        Get chat tickets based on filter parameters. This is the main method for retrieving tickets

        Returns:
            DashboardViewChartResponse: Formatted chart data
        """
        try:
            # org_id = 'ffd8583a-5fa8-4d1d-bcfb-ba01e64a04db'
            index: str = self.elastic_client.get_ticket_index(org_id)
            # print("--> Index is: ", index)

            # For charts that don't need query building
            if chart.chart_type in (DashboardChartType.TOTAL,
                                    DashboardChartType.PERCENTAGE,
                                    DashboardChartType.AVERAGE):
                return self._process_metric_chart(org_id, chart, filter_params, team_id=team_id)

            # Build query with chart filters
            query: dict = self._build_chart_query(org_id, filter_params, chart, team_id=team_id)

            # Map filter fields to source field names
            field_mapping = {
                FilterField.STATUS.value: 'status',
                FilterField.AGENT_TEMPLATE.value: 'agent_template_id',
                FilterField.AGENT.value: 'agent_id',
                FilterField.AGENT_ID.value: 'agent_id',
                FilterField.TAG.value: 'session_analysis.tags',
                FilterField.SENTIMENT.value: 'session_analysis.sentiment',
                FilterField.RESOLUTION_STATUS.value: 'session_analysis.resolution_status',
                FilterField.DURATION_SECONDS.value: 'duration_seconds',
                FilterField.REASON.value: self._get_reason_field(filter_params.ticket_medium),
                FilterField.CREATED_AT.value: 'created_at',
                FilterField.LANGUAGE.value: 'language',
                FilterField.AVERAGE_LATENCY.value: 'average_latency',
            }

            # Process based on chart type
            if chart.chart_type == DashboardChartType.COLUMN:
                return self._process_column_chart(org_id, chart, filter_params, query, field_mapping, index, team_id=team_id)
            elif chart.chart_type == DashboardChartType.PIE:
                return self._process_pie_chart(org_id, chart, filter_params, query, field_mapping, index, team_id=team_id)
            elif chart.chart_type == DashboardChartType.DISTRIBUTION_TABLE:
                return self._process_distribution_table(org_id, chart, filter_params, query, field_mapping, index, team_id=team_id)
            elif chart.chart_type == DashboardChartType.LINE:
                return self._process_line_chart(org_id, chart, filter_params, query, field_mapping, index, team_id=team_id)
            elif chart.chart_type == DashboardChartType.BAR:
                return self._process_bar_chart(org_id, chart, filter_params, query, field_mapping, index, team_id=team_id)
            elif chart.chart_type == DashboardChartType.DISTRIBUTION_TABLE:
                return self._process_distribution_table(org_id, chart, filter_params, query, field_mapping, index, team_id=team_id)

            return None

        except Exception as e:
            Backend.error(f"Error in get_chat_tickets: {str(e)}, traceback: {traceback.format_exc()}")
            # Return empty response instead of raising an exception
            return None
        
    def get_email_chart_tickets(self, org_id: str, chart: DashboardViewChart, filter_params: ChartFilterType, team_id: Optional[str] = None) -> DashboardViewChartResponse:
        """
        Get email tickets based on filter parameters. This is the main method for retrieving tickets

        Returns:
            DashboardViewChartResponse: Formatted chart data
        """
        try:
            # org_id = 'c76962a7-0ccb-4921-921d-47308d379166'
            index: str = self.elastic_client.get_email_ticket_index(org_id)
            # print("--> Index is: ", index)

            # For charts that don't need query building
            if chart.chart_type in (DashboardChartType.TOTAL,
                                    DashboardChartType.PERCENTAGE,
                                    DashboardChartType.AVERAGE):
                return self._process_metric_chart(org_id, chart, filter_params, team_id=team_id)

            # Build query with chart filters
            query: dict = self._build_chart_query(org_id, filter_params, chart, team_id=team_id)

            # Map filter fields to source field names
            field_mapping = {
                FilterField.STATUS.value: 'status',
                FilterField.AGENT_TEMPLATE.value: 'agent_template_id',
                FilterField.TICKET_TYPE.value: 'ticket_type',
                FilterField.DURATION_SECONDS.value: 'duration_seconds',
                FilterField.GROUP.value: 'group',
                FilterField.REASON.value: self._get_reason_field(filter_params.ticket_medium),
                FilterField.CREATED_AT.value: 'created_at',
                FilterField.LANGUAGE.value: 'language',
                FilterField.AVERAGE_LATENCY.value: 'average_latency',
            }

            # Process based on chart type
            if chart.chart_type == DashboardChartType.COLUMN:
                return self._process_column_chart(org_id, chart, filter_params, query, field_mapping, index, team_id=team_id)
            elif chart.chart_type == DashboardChartType.PIE:
                return self._process_pie_chart(org_id, chart, filter_params, query, field_mapping, index, team_id=team_id)
            elif chart.chart_type == DashboardChartType.DISTRIBUTION_TABLE:
                return self._process_distribution_table(org_id, chart, filter_params, query, field_mapping, index, team_id=team_id)
            if chart.chart_type == DashboardChartType.LINE:
                return self._process_line_chart(org_id, chart, filter_params, query, field_mapping, index, team_id=team_id)
            elif chart.chart_type == DashboardChartType.BAR:
                return self._process_bar_chart(org_id, chart, filter_params, query, field_mapping, index, team_id=team_id)
            elif chart.chart_type == DashboardChartType.DISTRIBUTION_TABLE:
                return self._process_distribution_table(org_id, chart, filter_params, query, field_mapping, index, team_id=team_id)

            return None

        # Return empty response instead of raising an exception
        except Exception as e:
            Backend.error(f"Error in get_email_tickets: {str(e)}, traceback: {traceback.format_exc()}")
            return None
        
    def _get_field_values(self, source: dict, field: str) -> list:
        """
        Helper method to extract field values from a document source, handling nested and special fields.
        
        Args:
            source: The document source from Elasticsearch
            field: The field name to extract
            
        Returns:
            List of values for the field (multiple for tags, single value wrapped in list for others)
        """
        values = []
        
        if field == 'session_analysis.tags':
            # Handle tags which can be multiple per document
            session_analysis = source.get('session_analysis', {})
            tags = session_analysis.get('tags', [])
            values.extend([tag for tag in tags if tag])
        elif field == 'session_analysis.sentiment':
            # Handle sentiment which is nested but single-valued
            session_analysis = source.get('session_analysis', {})
            value = session_analysis.get('sentiment')
            if value and value != 'unknown':
                values.append(value)
        # 'signals' field has been removed from the product; no special handling needed
        else:
            # Handle regular fields
            value = source.get(field)
            if value and value != 'unknown':
                values.append(value)
                
        return values
    

    def _get_reason_field(self, ticket_medium: TicketMedium) -> str:
        if ticket_medium == TicketMedium.EMAIL or ticket_medium == TicketMedium.VOICE:
            return "reason"
        else:
            return "reason"

    def _process_distribution_table(self, org_id: str, chart: DashboardViewChart, filter_params: ChartFilterType, query: dict, field_mapping: dict, index: str, team_id: Optional[str] = None) -> Optional[DashboardViewChartResponse]:
        """Delegate to distribution_table_processor.process()"""
        return self.distribution_table_processor.process(org_id, chart, filter_params, query, field_mapping, index, team_id)

    def _process_line_chart(self, org_id: str, chart: DashboardViewChart, filter_params: ChartFilterType, query: dict, field_mapping: dict, index: str, team_id: Optional[str] = None) -> Optional[DashboardViewChartResponse]:
        """Delegate to line_chart_processor.process()"""
        return self.line_chart_processor.process(org_id, chart, filter_params, query, field_mapping, index, team_id)

    def _process_bar_chart(self, org_id: str, chart: DashboardViewChart, filter_params: ChartFilterType, query: dict, field_mapping: dict, index: str, team_id: Optional[str] = None) -> Optional[DashboardViewChartResponse]:
        """Delegate to bar_chart_processor.process()"""
        return self.bar_chart_processor.process(org_id, chart, filter_params, query, field_mapping, index, team_id)

    def _process_metric_chart(self, org_id: str, chart: DashboardViewChart, filter_params: ChartFilterType, team_id: Optional[str] = None) -> Optional[DashboardViewChartResponse]:
        """Delegate to metric_chart_processor.process()"""
        return self.metric_chart_processor.process(org_id, chart, filter_params, team_id)

    def _get_interval_duration_ms(self, interval: str) -> int:
        """
        Helper method to calculate interval duration in milliseconds.
        
        Args:
            interval: String representing the interval (e.g. '1h', '1d', '30m', '60s')
            
        Returns:
            int: Duration in milliseconds
        """
        if interval.endswith('h'):
            return int(interval[:-1]) * 60 * 60 * 1000  # hours to ms
        elif interval.endswith('d'):
            return int(interval[:-1]) * 24 * 60 * 60 * 1000  # days to ms
        elif interval.endswith('m'):
            return int(interval[:-1]) * 60 * 1000  # minutes to ms
        elif interval.endswith('s'):
            return int(interval[:-1]) * 1000  # seconds to ms
        return 0


    def _process_health_status_chart(self, org_id: str, chart: DashboardViewChart, filter_params: ChartFilterType, team_id: Optional[str] = None) -> Optional[DashboardViewChartResponse]:
        """Delegate to health_status_chart_processor.process()"""
        return self.health_status_chart_processor.process(org_id, chart, filter_params, team_id)

    def get_health_status_chart_tickets(self, org_id: str, chart: DashboardViewChart, filter_params: ChartFilterType, team_id: Optional[str] = None) -> DashboardViewChartResponse:
        """
        Get health status data for monitors. This is the main method for retrieving health status data.
        
        Returns:
            DashboardViewChartResponse: Formatted chart data
        """
        try:
            # Process health status chart
            return self._process_health_status_chart(org_id, chart, filter_params, team_id=team_id)
            
        except Exception as e:
            Backend.error(f"Error in get_health_status_chart_tickets: {str(e)}, traceback: {traceback.format_exc()}")
            return None
        
    def _process_insights_chart(self, org_id: str, chart: DashboardViewChart, filter_params: ChartFilterType, team_id: Optional[str] = None) -> DashboardViewChartResponse:
        """Delegate to insights_chart_processor.process()"""
        return self.insights_chart_processor.process(org_id, chart, filter_params, team_id)

    @staticmethod
    @transaction.atomic
    def create_or_update_chart(
        org_id: str,
        view_id: str,
        title: str,
        chart_type: DashboardChartType,
        position_x: int,
        position_y: int,
        width: int,
        height: int,
        chart_id: Optional[str] = None,
        is_show_legend: Optional[bool] = None,
        is_show_prior_period: Optional[bool] = None,
        metric_types: Optional[List[MetricType]] = None,
        optional: Optional[Dict[str, Any]] = None,
        filters: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """
        Create a new chart or update an existing one.

        Args:
            org_id: Organization ID
            view_id: Dashboard view ID
            title: Chart title
            chart_type: Type of chart
            position_x: X position in the grid
            position_y: Y position in the grid
            width: Width of the chart
            height: Height of the chart
            chart_id: Optional chart ID for updates
            is_show_legend: Whether to show the legend (defaults to False)
            is_show_prior_period: Whether to show prior period data (defaults to False)
            metric_types: List of metric types (defaults to empty list)
            optional: Optional generic config dict (e.g., {"percentile": "p95"})
            filters: List of filter configurations

        Returns:
            Dictionary containing the created/updated chart data
        """
        # Get the dashboard view
        view = DashboardView.objects.get(id=view_id, org_id=org_id)
        
        if chart_id:
            # Update existing chart
            chart = DashboardChart.objects.get(id=chart_id, view=view)

            # Update allowed fields
            chart.title = title
            chart.chart_type = chart_type
            chart.position_x = position_x
            chart.position_y = position_y
            chart.width = width
            chart.height = height
            chart.is_show_legend = is_show_legend if is_show_legend is not None else False
            chart.is_show_prior_period = is_show_prior_period if is_show_prior_period is not None else False
            chart.metric_types = metric_types if metric_types is not None else []
            chart.optional = optional if optional is not None else {}
            chart.save()
            
            # Update filters if provided
            if filters is not None:
                # Delete existing filters
                ChartFilterModel.objects.filter(chart=chart).delete()
                
                # Bulk create new filters
                ChartFilterModel.objects.bulk_create([
                    ChartFilterModel(
                        chart=chart,
                        field=filter_config['field'],
                        values=filter_config.get('values')
                    )
                    for filter_config in filters
                ])
        else:
            # Create new chart
            chart = DashboardChart.objects.create(
                view=view,
                title=title,
                chart_type=chart_type,
                position_x=position_x,
                position_y=position_y,
                width=width,
                height=height,
                is_show_legend=is_show_legend if is_show_legend is not None else False,
                is_show_prior_period=is_show_prior_period if is_show_prior_period is not None else False,
                metric_types=metric_types if metric_types is not None else [],
                optional=optional if optional is not None else {}
            )
            
            # Create filters if provided
            if filters is not None:
                ChartFilterModel.objects.bulk_create([
                    ChartFilterModel(
                        chart=chart,
                        field=filter_config['field'],
                        values=filter_config.get('values')
                    )
                    for filter_config in filters
                ])
        
        return {
            'id': chart.id,
            'title': chart.title,
            'chart_type': chart.chart_type,
            'position': {
                'x': chart.position_x,
                'y': chart.position_y,
                'w': chart.width,
                'h': chart.height
            },
            'is_show_legend': chart.is_show_legend,
            'is_show_prior_period': chart.is_show_prior_period,
            'metric_types': chart.metric_types,
            'filters': [
                {
                    'field': filter.field,
                    'values': filter.values
                }
                for filter in chart.chart_filters.all()
            ]
        }

    @staticmethod
    @transaction.atomic
    def delete_chart(org_id: str, chart_id: str) -> None:
        """
        Delete a chart and its associated filters.
        
        Args:
            org_id: Organization ID
            chart_id: Chart ID to delete
        """
        chart = DashboardChart.objects.get(id=chart_id, view__org_id=org_id)
        chart.delete()  # This will cascade delete associated filters

    def get_available_chart_fields_and_data(self, org_id: str, team_id: Optional[str] = None) -> ChartFieldsAndDataResponse:
        """
        Get available chart fields and data configuration for voice charts.
        Returns configuration for both graph and stat chart types.
        """
        # TODO Comment it back out before merging
        # org_id="da5f987a-59ad-42b6-95bd-483c80256ff4"
        # Get voice ticket attributes to populate available fields
        tickets_response: GetVoiceTicketAttributesResponse = tickets_service.get_voice_ticket_attributes(org_id=org_id, team_id=team_id)
        
        # Extract available fields and their values
        dwr_values_raw = tickets_response.unique_dwr_results if hasattr(tickets_response, 'unique_dwr_results') and tickets_response.unique_dwr_results else []
        dwr_values_formatted = []
        for v in dwr_values_raw:
            label = self._format_dwr_label(v)
            if label not in dwr_values_formatted:
                dwr_values_formatted.append(label)

        # Build agent and template filters with team scoping if applicable
        agent_filter = {"agent_template__org_id": org_id}
        template_filter = {"org_id": org_id}
        if team_id:
            agent_filter["agent_template__team_id"] = team_id
            template_filter["team_id"] = team_id
        
        available_fields = {
            "status": ["started", "transferred", "user_ended", "agent_ended"] + [status for status in tickets_response.unique_status if status in ["voicemail"]],
            "versions": tickets_response.unique_versions,
            "reason": tickets_response.unique_reason,
            "sentiment": tickets_response.unique_sentiments,
            "tag": tickets_response.unique_tags,
            "to_numbers": tickets_response.unique_to_numbers,
            "api_name": tickets_response.unique_api_names,
            "api_status": tickets_response.unique_api_statuses,
            "repeat_session": tickets_response.unique_repeat_sessions,
            "is_amazon_connect": tickets_response.unique_amazon_connects,
            "call_medium": tickets_response.unique_call_mediums,
            "resolution_status": [status for status in tickets_response.unique_resolution_statuses if status in ["transferred", "resolved", "abandoned"]],
            "agent": [agent.agent_id for agent in tickets_response.unique_agents],
            "agent_id": [agent.id for agent in Agent.objects.filter(**agent_filter)],
            "agent_names": [agent.agent_name for agent in tickets_response.unique_agents],
            "duration_seconds": ["duration_seconds"],
            "average_latency": ["average_latency"],
            "p95_latency": ["p95_latency"],
            "api_duration_ms": ["api_duration_ms"],
            "call_duration_percentile": ["call_duration_percentile"],
            "created_at": [],
            "health_status": ["agents"],
            "language": tickets_response.unique_languages if hasattr(tickets_response, 'unique_languages') else [],
            "intent": tickets_response.unique_intents if hasattr(tickets_response, 'unique_intents') else [],
            "api_duration_buckets": tickets_response.unique_api_duration_buckets if hasattr(tickets_response, 'unique_api_duration_buckets') else [],
            "sms_success": tickets_response.unique_sms_success if hasattr(tickets_response, 'unique_sms_success') else [],
            "agent_template": [template.id for template in AgentTemplate.objects.filter(**template_filter)],
            "dwr_result": dwr_values_formatted,
            "dwr_capture_method": tickets_response.unique_dwr_capture_methods if hasattr(tickets_response, 'unique_dwr_capture_methods') and tickets_response.unique_dwr_capture_methods else [],
            "dwr_exists": ["True", "False"] if hasattr(tickets_response, 'has_dwr_data') and tickets_response.has_dwr_data else [],
            "dwr_question_asked": ["True", "False"],
        }

        # Add CFs and compute their keys once
        custom_filter_keys = self._merge_cf_into_available_fields(available_fields, tickets_response)

        # Define allowed fields for each chart type
        allowed_fields = {
            "bar": {
                "primary": ["tag", "api_status", "status", "sentiment", "call_medium", "resolution_status", "api_duration_buckets", "dwr_result", "dwr_capture_method"],
                "secondary": ["duration_seconds", "api_name", "api_status", "sentiment", "status", "tag", "call_medium", "resolution_status", "agent", "reason", "dwr_result", "dwr_capture_method"],
                "filters": ["status", "sentiment", "tag", "call_medium", "resolution_status", "agent", "agent_id", "api_name", "agent_template", "language", "intent", "is_amazon_connect", "dwr_result", "dwr_capture_method", "dwr_exists", "dwr_question_asked"]
            },
            "column": {
                "primary": ["created_at"],
                "secondary": ["api_name", "api_status", "sentiment", "status", "tag", "call_medium", "resolution_status", "agent", "repeat_session", "dwr_result", "dwr_capture_method"],
                "filters": ["agent_id", "agent_template", "language", "is_amazon_connect", "intent", "api_name", "dwr_result", "dwr_capture_method", "dwr_exists", "dwr_question_asked"]
            },
            "pie": {
                "primary": ["sentiment", "status", "tag", "call_medium", "resolution_status", "dwr_result", "dwr_capture_method"],
                "secondary": [],
                "filters": ["agent_id", "agent_template", "language", "is_amazon_connect", "intent", "dwr_result", "dwr_capture_method", "dwr_exists", "dwr_question_asked"]
            },
            "distribution_table": {
                "primary": ["sentiment", "status", "tag", "call_medium", "resolution_status", "api_name", "intent", "dwr_result", "dwr_capture_method"],
                "secondary": [],
                "filters": ["agent_id", "agent_template", "language", "intent", "is_amazon_connect", "dwr_result", "dwr_capture_method", "dwr_exists"]
            },
            "line": {
                "primary": ["duration_seconds", "created_at", "call_duration_percentile"],
                "secondary": [
                    "api_name", "api_status", "sentiment", "status", "tag",
                    "call_medium", "resolution_status", "agent",
                    "dwr_result", "dwr_capture_method", "dwr_question_asked"
                ] + custom_filter_keys,
                "filters": ["agent_id", "agent_template", "language", "is_amazon_connect", "intent", "api_name", "dwr_result", "dwr_capture_method", "dwr_question_asked"]
            },
            "total": {
                "primary": [],
                "secondary": [],
                "filters": ["agent_id", "status", "sentiment", "tag", "api_name", "api_status", "call_medium", "resolution_status", "agent", "agent_template", "language", "intent", "is_amazon_connect", "sms_success", "dwr_result", "dwr_capture_method", "dwr_exists", "dwr_question_asked"]
            },
            "percentage": {
                "primary": [],
                "secondary": [],
                "filters": ["status", "sentiment", "tag", "api_name", "api_status", "call_medium", "resolution_status", "agent", "agent_id", "agent_template", "language", "intent", "is_amazon_connect", "sms_success", "dwr_result", "dwr_capture_method", "dwr_exists", "dwr_question_asked"]
            },
            "average": {
                "primary": ["duration_seconds", "average_latency", "p95_latency"],
                "secondary": [],
                "filters": ["status", "sentiment", "tag", "api_name", "api_status", "call_medium", "resolution_status", "agent", "agent_id", "agent_template", "language", "intent", "is_amazon_connect", "dwr_result", "dwr_capture_method", "dwr_exists"]
            },
            "percentile": {
                "primary": ["api_duration_ms", "call_duration_percentile"],
                "secondary": [],
                "filters": ["agent_id", "agent_template", "api_name", "language", "is_amazon_connect", "intent", "dwr_result", "dwr_capture_method", "dwr_exists"]
            },
            "system_health": {
                "primary": [],
                "secondary": [],
                "filters": ["health_status"]
            },
            "insights": {
                "primary": [],
                "secondary": [],
                "filters": ["agent_id", "status", "sentiment", "tag", "api_name", "api_status", "call_medium", "resolution_status", "agent", "agent_template", "language", "dwr_result", "dwr_capture_method", "dwr_exists"]
            }
        }

        # Merge custom field filter keys into each chart type's filters
        if custom_filter_keys:
            for chart_key in ("bar","column","pie","distribution_table","line","total","percentage","average"):
                if chart_key in allowed_fields:
                    fl = allowed_fields[chart_key].get("filters", [])
                    for k in custom_filter_keys:
                        if k not in fl:
                            fl.append(k)
                    allowed_fields[chart_key]["filters"] = fl

            # Also expose CF names as Pie "primary" (Segment by)
            pie_primary = allowed_fields.get("pie", {}).get("primary", [])
            for k in custom_filter_keys:
                if k not in pie_primary:
                    pie_primary.append(k)
            if "pie" in allowed_fields:
                allowed_fields["pie"]["primary"] = pie_primary

            # Expose CF names in Bar "primary" (Segment by)
            bar_primary = allowed_fields.get("bar", {}).get("primary", [])
            for k in custom_filter_keys:
                if k not in bar_primary:
                    bar_primary.append(k)
            if "bar" in allowed_fields:
                allowed_fields["bar"]["primary"] = bar_primary

            # Expose CF names in Column "secondary" (Group by)
            column_secondary = allowed_fields.get("column", {}).get("secondary", [])
            for k in custom_filter_keys:
                if k not in column_secondary:
                    column_secondary.append(k)
            if "column" in allowed_fields:
                allowed_fields["column"]["secondary"] = column_secondary

            # Expose CF names in Distribution Table "primary"
            dist_primary = allowed_fields.get("distribution_table", {}).get("primary", [])
            for k in custom_filter_keys:
                if k not in dist_primary:
                    dist_primary.append(k)
            if "distribution_table" in allowed_fields:
                allowed_fields["distribution_table"]["primary"] = dist_primary

        # Dynamically allow Custom Field filters across chart types (if any were discovered)
        try:
            core_keys = set([
                "status","versions","reason","sentiment","tag","to_numbers","api_name","api_status",
                "repeat_session","is_amazon_connect","call_medium","resolution_status","agent","agent_id",
                "agent_names","duration_seconds","average_latency","p95_latency","api_duration_ms",
                "call_duration_percentile","created_at","health_status","language","intent",
                "api_duration_buckets","sms_success","agent_template","dwr_result","dwr_capture_method",
                "dwr_exists","dwr_question_asked"
            ])
            cf_names = [k for k in available_fields.keys() if k not in core_keys]
            if cf_names:
                for chart_key in ("bar","column","pie","distribution_table","line","total","percentage","average"):
                    if chart_key in allowed_fields:
                        filt = allowed_fields[chart_key].get("filters", [])
                        for n in cf_names:
                            if n not in filt:
                                filt.append(n)
                        allowed_fields[chart_key]["filters"] = filt
        except Exception:
            pass

        # Helper function to filter fields based on allowed fields
        def filter_fields(fields_dict, allowed_fields_list):
            return {k: v for k, v in fields_dict.items() if k in allowed_fields_list}

        # Build response
        response = ChartFieldsAndDataResponse(
            chart_types=["graph", "stat"],
            graph_types=[DashboardChartType.BAR, DashboardChartType.PIE, DashboardChartType.COLUMN, DashboardChartType.LINE, DashboardChartType.DISTRIBUTION_TABLE],
            stat_types=[DashboardChartType.TOTAL, DashboardChartType.PERCENTAGE, DashboardChartType.AVERAGE, DashboardChartType.PERCENTILE, DashboardChartType.SYSTEM_HEALTH],
            percentiles=[DashboardChartType.P95, DashboardChartType.P90, DashboardChartType.P50],
            
            # Bar chart configuration
            bar=ChartFieldConfig(
                is_show_prior_period_toggle=False,
                is_show_legend_toggle=True,
                metric_types=[MetricType.AVERAGE, MetricType.TOTAL, MetricType.RESOLVED, MetricType.TRANSFERRED, MetricType.TRANSFER_RATE, MetricType.RESOLUTION_RATE],
                primary_field=filter_fields(available_fields, allowed_fields["bar"]["primary"]),
                secondary_field={
                    "api_status": {
                        "api_name": available_fields.get("api_name", [])
                    },
                    "all": filter_fields(available_fields, allowed_fields["bar"]["secondary"])
                },
                chart_filters=filter_fields(available_fields, allowed_fields["bar"]["filters"])
            ),
            
            # Column chart configuration
            column=ChartFieldConfig(
                is_show_prior_period_toggle=True,
                is_show_legend_toggle=True,
                metric_types=[MetricType.AVERAGE, MetricType.TOTAL, MetricType.RESOLVED, MetricType.TRANSFERRED, MetricType.TRANSFER_RATE, MetricType.RESOLUTION_RATE],
                primary_field=filter_fields(available_fields, allowed_fields["column"]["primary"]),
                secondary_field={
                    "all": filter_fields(available_fields, allowed_fields["column"]["secondary"])
                },
                chart_filters=filter_fields(available_fields, allowed_fields["column"]["filters"])
            ),
            
            # Pie chart configuration
            pie=ChartFieldConfig(
                is_show_prior_period_toggle=False,
                is_show_legend_toggle=True,
                primary_field=filter_fields(available_fields, allowed_fields["pie"]["primary"]),
                secondary_field={},
                chart_filters=filter_fields(available_fields, allowed_fields["pie"]["filters"])
            ),
            
            # Distribution table configuration
            distribution_table=ChartFieldConfig(
                is_show_prior_period_toggle=False,
                is_show_legend_toggle=False,
                primary_field=filter_fields(available_fields, allowed_fields["distribution_table"]["primary"]),
                secondary_field={},
                chart_filters=filter_fields(available_fields, allowed_fields["distribution_table"]["filters"])
            ),
            
            # Line chart configuration
            line=ChartFieldConfig(
                is_show_prior_period_toggle=False,
                is_show_legend_toggle=True,
                metric_types=[MetricType.AVERAGE, MetricType.TOTAL, MetricType.RESOLVED, MetricType.TRANSFERRED, MetricType.TRANSFER_RATE, MetricType.RESOLUTION_RATE],
                primary_field=filter_fields(available_fields, allowed_fields["line"]["primary"]),
                secondary_field={
                    "api_status": {
                        "api_name": available_fields.get("api_name", [])
                    },
                    "all": filter_fields(available_fields, allowed_fields["line"]["secondary"])
                },
                chart_filters=filter_fields(available_fields, allowed_fields["line"]["filters"])
            ),
            
            # Total stat configuration
            total=ChartFieldConfig(
                is_show_prior_period_toggle=False,
                is_show_legend_toggle=False,
                primary_field={},
                secondary_field={},
                chart_filters=filter_fields(available_fields, allowed_fields["total"]["filters"])
            ),
            
            # Percentage stat configuration
            percentage=ChartFieldConfig(
                is_show_prior_period_toggle=False,
                is_show_legend_toggle=False,
                primary_field={},
                secondary_field={},
                chart_filters=filter_fields(available_fields, allowed_fields["percentage"]["filters"])
            ),
            
            # Average stat configuration
            average=ChartFieldConfig(
                is_show_prior_period_toggle=False,
                is_show_legend_toggle=False,
                primary_field=filter_fields(available_fields, allowed_fields["average"]["primary"]),
                secondary_field={},
                chart_filters=filter_fields(available_fields, allowed_fields["average"]["filters"])
            ),
            
            # Percentile stat configuration
            percentile=ChartFieldConfig(
                is_show_prior_period_toggle=False,
                is_show_legend_toggle=False,
                primary_field=filter_fields(available_fields, allowed_fields["percentile"]["primary"]),
                secondary_field={},
                chart_filters=filter_fields(available_fields, allowed_fields["percentile"]["filters"])
            ),
            
            # System health stat configuration
            system_health=ChartFieldConfig(
                is_show_prior_period_toggle=False,
                is_show_legend_toggle=False,
                primary_field={},
                secondary_field={},
                chart_filters=filter_fields(available_fields, allowed_fields["system_health"]["filters"])
            ),
            
            # Insights chart configuration
            insights=ChartFieldConfig(
                is_show_prior_period_toggle=False,
                is_show_legend_toggle=False,
                primary_field={},
                secondary_field={},
                chart_filters=filter_fields(available_fields, allowed_fields["insights"]["filters"])
            )
        )

        return response

    def _process_repeat_session_breakdown(
        self,
        org_id: str,
        chart: DashboardViewChart,
        filter_params: ChartFilterType,
        base_query: dict,
        nested_field: str,
        interval: str,
        index: str,
        y_axis: str,
        group_field: str,
        field_mapping: dict,
        team_id: Optional[str] = None
    ) -> DashboardViewChartResponse:
        """Special handling for repeat_session percentage broken down by resolution_status."""
        # Build nested aggregation
        base_query["aggs"] = {
            "by_date": {
                "date_histogram": {
                    "field": "created_at",
                    "fixed_interval": interval,
                    "min_doc_count": 0,
                    "time_zone": filter_params.time_range.timezone,
                    "hard_bounds": {
                        "min": filter_params.time_range.start_time,
                        "max": filter_params.time_range.end_time
                    }
                },
                "aggs": {
                    "by_repeat": {
                        "terms": {
                            "field": "repeat_session",
                            "size": 2,
                            "min_doc_count": 0,
                            "missing": False
                        },
                        "aggs": {
                            "by_nested_field": {
                                "terms": {
                                    "field": nested_field,
                                    "size": 10,
                                    "min_doc_count": 0,
                                    "missing": "unknown"
                                }
                            }
                        }
                    }
                }
            }
        }

        response = self.elastic_client.client.search(index=index, body=base_query)
        date_buckets = response["aggregations"]["by_date"]["buckets"]

        timestamps = sorted(b["key"] for b in date_buckets)
        series_data: Dict[str, Dict[int, float]] = {}
        

        for bucket in date_buckets:
            ts = bucket["key"]
            repeat_buckets = {b["key"]: b for b in bucket["by_repeat"]["buckets"]}
            total_single = sum(x["doc_count"] for x in repeat_buckets.get(0, {"by_nested_field": {"buckets": []}})["by_nested_field"]["buckets"]) if 0 in repeat_buckets else 0
            total_repeat = sum(x["doc_count"] for x in repeat_buckets.get(1, {"by_nested_field": {"buckets": []}})["by_nested_field"]["buckets"]) if 1 in repeat_buckets else 0
            total_all = total_single + total_repeat

            if 1 in repeat_buckets:
                for res_bucket in repeat_buckets[1]["by_nested_field"]["buckets"]:
                    raw_status = res_bucket["key"]
                    status = convert_resolution_status_value(raw_status, ResolutionStatusConversionMode.CHARTS)
                    pct = round((res_bucket["doc_count"] / total_all * 100), 1) if total_all > 0 else 0
                    series_data.setdefault(status, {})[ts] = pct

            # backfill zeros
            for status in series_data:
                series_data[status].setdefault(ts, 0)

        chart_data = []
        status_totals = {s: sum(v.values()) for s, v in series_data.items()}
        for status, _ in sorted(status_totals.items(), key=lambda x: x[1], reverse=True):
            # Skip series that have all zero values
            if all(v == 0 for v in series_data[status].values()):
                continue
                
            # Build base on_click data
            on_click_data = self._get_on_click_data(
                filter_params=filter_params,
                field_name=nested_field,
                value=status,
                repeat_sessions=["True"]
            )
            
            # Add existing filter_params that have values (excluding the nested_field)
            for chart_filter in chart.chart_filters.all():
                if chart_filter.field != group_field and chart_filter.field != nested_field and chart_filter.values:
                    field = field_mapping.get(chart_filter.field)
                    if field:
                        if field == 'session_analysis.tags':
                            on_click_data['tags'] = chart_filter.values
                        elif field == 'session_analysis.sentiment':
                            on_click_data['sentiments'] = chart_filter.values
                        elif field == 'status':
                            on_click_data['status'] = chart_filter.values
                        elif field == 'agent_id':
                            on_click_data['agents'] = chart_filter.values
                        elif field == 'ticket_type':
                            on_click_data['ticket_types'] = chart_filter.values
                        elif field == 'reason':
                            on_click_data['reasons'] = chart_filter.values
                        elif field == 'api_metrics.name':
                            on_click_data['api_names'] = chart_filter.values
                        elif field == 'api_metrics.status':
                            on_click_data['api_statuses'] = chart_filter.values
                        elif field == 'call_medium':
                            on_click_data['call_mediums'] = chart_filter.values
                        elif field == 'session_analysis.resolution_status':
                            on_click_data['resolution_statuses'] = chart_filter.values
                        elif field == 'intent':
                            on_click_data['intents'] = chart_filter.values
                        elif field == 'language':
                            on_click_data['languages'] = chart_filter.values
                
            series = {
                "name": status,
                "on_click": on_click_data,
                "data": []
            }
            for ts in timestamps:
                # Build point-specific on_click data
                point_on_click = self._get_on_click_data(
                    filter_params=filter_params,
                    field_name=nested_field,
                    value=status,
                    repeat_sessions=["True"],
                    timestamp=ts,
                    interval=interval
                )
                
                # Add existing filter_params that have values (excluding the nested_field)
                for chart_filter in chart.chart_filters.all():
                    if chart_filter.field != group_field and chart_filter.field != nested_field and chart_filter.values:
                        field = field_mapping.get(chart_filter.field)
                        if field:
                            if field == 'session_analysis.tags':
                                point_on_click['tags'] = chart_filter.values
                            elif field == 'session_analysis.sentiment':
                                point_on_click['sentiments'] = chart_filter.values
                            elif field == 'status':
                                point_on_click['status'] = chart_filter.values
                            elif field == 'agent_id':
                                point_on_click['agents'] = chart_filter.values
                            elif field == 'ticket_type':
                                point_on_click['ticket_types'] = chart_filter.values
                            elif field == 'reason':
                                point_on_click['reasons'] = chart_filter.values
                            elif field == 'api_metrics.name':
                                point_on_click['api_names'] = chart_filter.values
                            elif field == 'api_metrics.status':
                                point_on_click['api_statuses'] = chart_filter.values
                            elif field == 'call_medium':
                                point_on_click['call_mediums'] = chart_filter.values
                            elif field == 'session_analysis.resolution_status':
                                point_on_click['resolution_statuses'] = chart_filter.values
                            elif field == 'intent':
                                point_on_click['intents'] = chart_filter.values
                            elif field == 'language':
                                point_on_click['languages'] = chart_filter.values
                
                series["data"].append({
                    "label": ts,
                    "value": series_data[status][ts],
                    "color": None,
                    "on_click": point_on_click
                })
            chart_data.append(series)

        metrics = self._get_chart_metrics(chart, org_id, filter_params, timestamps, team_id=team_id)
        return self._build_chart_response(
            chart=chart,
            chart_data=chart_data,
            metrics=metrics,
            filter_params=filter_params,
            y_axis=y_axis
        )

charts_service = ChartsService()
