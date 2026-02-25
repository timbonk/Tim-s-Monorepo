"""
Line Chart

Handles processing and data aggregation for LINE CHART types.
Extracted from ChartsService._process_line_chart.
"""
from typing import Optional

from analytics.constants import LINE_CHART_Y_AXIS_FIELDS
from analytics.types import (
    ChartFilter as ChartFilterType,
)
from analytics.types import (
    DashboardViewChart,
    DashboardViewChartResponse,
    FilterField,
    MetricType,
    ResolutionStatusConversionMode,
)
from analytics.utils import (
    cf_build_nested_stats_agg,
    cf_build_nested_terms_agg,
    convert_resolution_status_value,
    expand_resolution_status_values,
)
from custom_fields.models import CustomFieldDefinition
from custom_fields.types import CustomFieldType
from logger import Backend
from qa.constants import HIGH_LATENCY_SCRIPT
from services.chart_processors.base_processor import BaseChartProcessor
from services.charts_service import _language_queries
from services.tickets_service import tickets_service
from services.types import TimeRange


class LineChartProcessor(BaseChartProcessor):
    """Processes Line Chart data"""

    def process(self, org_id: str, chart: DashboardViewChart, filter_params: ChartFilterType, query: dict, field_mapping: dict, index: str, team_id: Optional[str] = None) -> Optional[DashboardViewChartResponse]:
        """Process and return data for a line chart"""
        # Get all chart filters
        chart_filters = chart.chart_filters.all()
        
        # Get all filter fields (both original and mapped)
        filter_fields = []
        original_filter_fields = []
        # Track custom field definitions by position for fallback mapping
        custom_field_defs_by_index = {}
        for idx, chart_filter in enumerate(chart_filters):
            field = field_mapping.get(chart_filter.field)
            if field:
                filter_fields.append(field)
                original_filter_fields.append(chart_filter.field)
            else:
                # Fallback: treat unknown field as a Custom Field
                cf_def = None

                # Prefer custom_field_id from chart metadata (rubric CF charts)
                custom_field_id = (chart.optional or {}).get('custom_field_id')
                if custom_field_id:
                    try:
                        cf_def = CustomFieldDefinition.objects.filter(id=custom_field_id).first()
                    except Exception:
                        cf_def = None

                # Fallback to org-scoped name lookup for existing charts
                if cf_def is None:
                    try:
                        cf_def = CustomFieldDefinition.objects.filter(
                            name=chart_filter.field,
                            attachments__org_id=org_id
                        ).first()
                    except Exception:
                        cf_def = None

                if cf_def is not None:
                    # Insert a placeholder so we maintain two fields requirement
                    filter_fields.append(f"__cf__:{cf_def.id}")
                    original_filter_fields.append(chart_filter.field)
                    custom_field_defs_by_index[idx] = {
                        'def': cf_def,
                        'type': getattr(cf_def, 'field_type', None)
                    }
    
        # Need at least two fields for LINE chart
        if len(filter_fields) < 2:
            return None
    
        # Check if first field is created_at - if so, treat it as time axis and second field as value
        if filter_fields[0] == 'created_at':
            # First field is time axis, second field is for grouping
            time_field = filter_fields[0]
            group_field = filter_fields[1]
            value_field = group_field  # The group field becomes the value field
            original_value_field = original_filter_fields[1]
            original_group_field = original_filter_fields[1]
        else:
            # First field is for y-axis values, second field is for grouping
            value_field = filter_fields[0]
            group_field = filter_fields[1]
            original_value_field = original_filter_fields[0]
            original_group_field = original_filter_fields[1]
    
        # Check if we're dealing with API success rates
        is_api_success_rate = value_field == 'api_metrics.status'
        value_field = 'api_metrics.status' if is_api_success_rate else value_field
    
        # Check if we're dealing with API metrics fields
        is_api_metrics = value_field.startswith('api_metrics.') or group_field.startswith('api_metrics.')
    
        # Check if value_field is a keyword/categorical field (counts by doc_count)
        is_keyword_field = (
            value_field.endswith('.keyword')
            or value_field in [
                'status', 'agent_id', 'ticket_type', 'reason', 'api_metrics.name', 'api_metrics.status',
                'dwr.result', 'dwr.capture_method', 'dwr.question_asked',
                'session_analysis.sentiment', 'session_analysis.resolution_status', 'session_analysis.tags',
                'hallucination_beta.severity',
                'hallucination_beta.type',
                'sentiment',  # in case it's used directly
                'call_medium',
                'transfer_to',
                'language',
            ]
        )

        # Detect if group field is a Custom Field (fallback mapping)
        is_custom_field_group = False
        is_number_custom_field = False
        custom_group_cf = None
        custom_group_value_field = None
        # Identify index of group field in original filters (1 when created_at is first)
        if len(original_filter_fields) >= 2:
            group_idx = 1  # second filter is grouping when time is first
            cf_meta = custom_field_defs_by_index.get(group_idx)
            if cf_meta is not None:
                custom_group_cf = cf_meta.get('def')
                ft = str(cf_meta.get('type', '')).lower()
                if 'boolean' in ft:
                    custom_group_value_field = 'session_analysis.custom_fields.boolean_val.keyword'
                elif 'number' in ft:
                    is_number_custom_field = True
                else:
                    custom_group_value_field = 'session_analysis.custom_fields.string_val.keyword'
                is_custom_field_group = True

        # Also check chart metadata for NUMBER type (rubric CF charts)
        if not is_number_custom_field and chart.optional and chart.optional.get('is_number_cf'):
            is_number_custom_field = True

        if is_custom_field_group:
            # NUMBER custom fields use stats aggregation (avg/sum), not keyword counts
            if not is_number_custom_field:
                # Treat non-number custom field grouping as keyword counts over time
                is_keyword_field = True
            # For selector CFs, restrict legend/series to declared options
            selector_allowed_values: Optional[set[str]] = None
            try:
                if custom_group_cf is not None and str(getattr(custom_group_cf, 'field_type', '')).lower() == str(CustomFieldType.SELECTOR.value).lower():
                    opts = getattr(custom_group_cf, 'options', None) or []
                    selector_allowed_values = set(str(o) for o in opts)
            except Exception:
                selector_allowed_values = None
    
        # Check if we're dealing with API names
        is_api_name = value_field == 'api_metrics.name'
    
        # Get agent mapping if needed
        agent_mapping = {}
        if group_field == 'agent_id':
            agent_mapping = self._get_agent_mapping(org_id, filter_params, chart, index, team_id=team_id)
    
        # Check if this is a percentile field for percentile line charts
        # Only treat as percentile if using explicit percentile filter fields
        # DURATION_SECONDS is for average/total duration charts, NOT percentiles
        is_percentile_field = original_value_field in [FilterField.CALL_DURATION_PERCENTILE.value, FilterField.API_DURATION_MS.value]
        percentile_value = 95.0  # Default to P95
    
        # Get percentile from optional field (replaces hacky title parsing)
        if is_percentile_field and chart.optional and chart.optional.get('percentile'):
            percentile_str = chart.optional['percentile']  # e.g., "p50", "p90", "p95"
            if percentile_str == 'p50':
                percentile_value = 50.0
            elif percentile_str == 'p90':
                percentile_value = 90.0
            elif percentile_str == 'p95':
                percentile_value = 95.0
    
        # Calculate the interval based on time range
        interval = tickets_service.get_fixed_interval(filter_params.time_range)
    
        # Create a new query that includes all fields as filters if they have values
        base_query = {
            "size": 0,
            "query": {
                "bool": {
                    "must": []
                }
            },
        }
    
        # Add time range filter if present
        if filter_params.time_range:
            base_query["query"]["bool"]["must"].append({
                "range": {
                    "created_at": {
                        "gt": filter_params.time_range.start_time,
                        "lte": filter_params.time_range.end_time
                    }
                }
            })
    
        # Add experiment_ids filter if provided
        experiment_id_field = 'experiment_id'
        if filter_params.experiment_ids:
            base_query["query"]["bool"]["must"].append({
                "terms": {
                    experiment_id_field: filter_params.experiment_ids
                }
            })
    
        # Add agent_versions filter if provided
        if filter_params.agent_versions:
            from shared.utils.agent_version import to_legacy_es_agent_version
            base_query["query"]["bool"]["must"].append({
                "terms": {
                    "agent_version": [to_legacy_es_agent_version(v) for v in filter_params.agent_versions]
                }
            })
    
        # Track if chart has agent filters (for dashboard-level filter logic)
        chart_has_agent_filter = False
    
        # Add all fields with values as filters (skip the first two fields as they're for value and grouping)
        for i, field in enumerate(filter_fields[2:], 2):  # Start from index 2 to skip value and group fields
            chart_filter = chart_filters[i]
            if chart_filter.values:
                if field == 'is_amazon_connect':
                    truthy = any(str(v).lower() == "true" for v in chart_filter.values)
                    falsy = any(str(v).lower() == "false" for v in chart_filter.values)
                    if truthy:
                        base_query["query"]["bool"]["must"].append({"term": {"initialization_values.is_amazon_connect": "true"}})
                    if falsy:
                        base_query["query"]["bool"]["must"].append({"bool": {"must_not": {"term": {"initialization_values.is_amazon_connect": "true"}}}})
                elif field == 'language':
                    pl_clauses = []
                    for lang in chart_filter.values:
                        pl_clauses.extend(_language_queries(lang))
                    if pl_clauses:
                        base_query["query"]["bool"]["must"].append({
                            "bool": {
                                "should": pl_clauses,
                                "minimum_should_match": 1
                            }
                        })
                elif field == 'agent_id':
                    chart_has_agent_filter = True
                    # Filter by agent_id
                    base_query["query"]["bool"]["must"].append({
                        "terms": {
                            "agent_id": chart_filter.values
                        }
                    })
                elif field == 'agent_template_id':
                    chart_has_agent_filter = True
                    # Filter by agent_template_id - convert to agent_ids first
                    agent_ids = self._get_agent_ids_from_template_ids(org_id, chart_filter.values)
                    if agent_ids:
                        base_query["query"]["bool"]["must"].append({
                            "terms": {
                                "agent_id": agent_ids
                            }
                        })
                elif field == 'api_metrics.name':
                    # Filter by api_name - needs nested query for api_metrics
                    base_query["query"]["bool"]["must"].append({
                        "nested": {
                            "path": "api_metrics",
                            "query": {
                                "terms": {
                                    "api_metrics.name": chart_filter.values
                                }
                            }
                        }
                    })
                elif isinstance(field, str) and field.startswith('__cf__'):
                    # Custom Field filter as additional constraint (selector/boolean)
                    cf_meta = custom_field_defs_by_index.get(i)
                    if cf_meta and chart_filter.values:
                        cf_name = getattr(cf_meta.get('def'), 'name', None)
                        ft = str(cf_meta.get('type', '')).lower()
                        if cf_name:
                            nested_bool_must = [{"term": {"session_analysis.custom_fields.name": cf_name}}]
                            if 'boolean' in ft:
                                normalized = [v if isinstance(v, bool) else str(v).strip().lower() == 'true' for v in chart_filter.values]
                                nested_bool_must.append({
                                    "terms": {"session_analysis.custom_fields.boolean_val": normalized}
                                })
                            else:
                                # selector/string
                                if len(chart_filter.values) == 1:
                                    nested_bool_must.append({
                                        "term": {"session_analysis.custom_fields.string_val": chart_filter.values[0]}
                                    })
                                else:
                                    nested_bool_must.append({
                                        "terms": {"session_analysis.custom_fields.string_val": chart_filter.values}
                                    })
                            base_query["query"]["bool"]["must"].append({
                                "nested": {
                                    "path": "session_analysis.custom_fields",
                                    "query": {"bool": {"must": nested_bool_must}}
                                }
                            })
                else:
                    base_query["query"]["bool"]["must"].append({
                        "terms": {
                            field: chart_filter.values
                        }
                    })
    
        # Apply dashboard-level agent filters and team scoping (same logic as _build_chart_query)
        if not chart_has_agent_filter:
            dashboard_agent_ids = self._apply_team_scoping_to_agent_filters(
                org_id=org_id,
                filter_params=filter_params,
                team_id=team_id
            )
    
            if dashboard_agent_ids:
                base_query["query"]["bool"]["must"].append({"terms": {"agent_id": dashboard_agent_ids}})
    
        # Special case: High latency percentage over time
        Backend.info(f"[_process_line_chart] group_field={group_field}, value_field={value_field}, checking for HIGH_LATENCY={FilterField.HIGH_LATENCY.value}")
        if group_field == FilterField.HIGH_LATENCY.value or value_field == FilterField.HIGH_LATENCY.value:
    
            # Build date histogram aggregation with both high and normal latency counts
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
                        "high_latency_count": {
                            "filter": {
                                "script": {
                                    "script": HIGH_LATENCY_SCRIPT
                                }
                            }
                        },
                        "high_latency_percentage": {
                            "bucket_script": {
                                "buckets_path": {
                                    "high_latency": "high_latency_count>_count",
                                    "total": "_count"
                                },
                                "script": "params.total > 0 ? (params.high_latency / params.total) * 100 : 0"
                            }
                        },
                        "normal_latency_percentage": {
                            "bucket_script": {
                                "buckets_path": {
                                    "high_latency": "high_latency_count>_count",
                                    "total": "_count"
                                },
                                "script": "params.total > 0 ? ((params.total - params.high_latency) / params.total) * 100 : 0"
                            }
                        }
                    }
                }
            }
    
            # Execute the query
            response = self.elastic_client.client.search(index=index, body=base_query)
            date_buckets = response['aggregations']['by_date']['buckets']
    
            # Build two series: high latency and normal latency
            # Check if chart filter specifies which series to show
            high_latency_filter_values = []
            for chart_filter in chart_filters:
                if chart_filter.field == FilterField.HIGH_LATENCY.value and chart_filter.values:
                    high_latency_filter_values = [str(v).lower() for v in chart_filter.values]
    
            show_high = not high_latency_filter_values or 'true' in high_latency_filter_values
            show_normal = not high_latency_filter_values or 'false' in high_latency_filter_values
    
            high_latency_series = {
                'name': 'High Latency',
                'on_click': None,
                'data': []
            }
            normal_latency_series = {
                'name': 'Normal Latency',
                'on_click': None,
                'data': []
            }
    
            for bucket in date_buckets:
                ts = bucket['key']
                high_percentage = bucket.get('high_latency_percentage', {}).get('value', 0)
                normal_percentage = bucket.get('normal_latency_percentage', {}).get('value', 0)
    
                high_latency_series['data'].append({
                    'label': ts,
                    'value': round(high_percentage, 1),
                    'color': None,
                    'on_click': None
                })
                normal_latency_series['data'].append({
                    'label': ts,
                    'value': round(normal_percentage, 1),
                    'color': None,
                    'on_click': None
                })
    
            # Only include series that were requested in the filter
            chart_data = []
            if show_high:
                chart_data.append(high_latency_series)
            if show_normal:
                chart_data.append(normal_latency_series)
    
            return self._build_chart_response(
                chart=chart,
                chart_data=chart_data,
                metrics=[],
                filter_params=filter_params,
                y_axis="percentage"
            )
    
        # Build nested aggregations conditionally
        if is_api_metrics:
            by_group_nested = {
                "nested": {"path": "api_metrics"},
                "aggs": {
                    "by_group": {
                        "terms": {
                            "field": group_field,
                            "size": 20,
                            "min_doc_count": 0
                        },
                        "aggs": {
                            "value_stats": {
                                "terms" if is_keyword_field else "stats": {
                                    "field": value_field
                                }
                            }
                        }
                    }
                }
            }
            total_stats_nested = {
                "nested": {"path": "api_metrics"},
                "aggs": {
                    "stats": {
                        "terms" if is_keyword_field else "stats": {
                            "field": value_field
                        }
                    }
                }
            }
            group_totals_nested = {
                "nested": {"path": "api_metrics"},
                "aggs": {
                    "by_group": {
                        "terms": {
                            "field": group_field,
                            "size": 20
                        }
                    }
                }
            }
            overall_stats_nested = {
                "nested": {"path": "api_metrics"},
                "aggs": {
                    "stats": {
                        "terms" if is_keyword_field else "stats": {
                            "field": value_field
                        }
                    }
                }
            }
        elif is_custom_field_group:
            if is_number_custom_field:
                # NUMBER custom field: use stats aggregation to get avg/sum/min/max
                by_group_nested = cf_build_nested_stats_agg(
                    getattr(custom_group_cf, 'name', ''),
                    "by_group",
                    filter_bucket_key="filtered",
                )
                total_stats_nested = by_group_nested
                group_totals_nested = by_group_nested
                overall_stats_nested = by_group_nested
            else:
                # Group by custom field values (selector/boolean) under session_analysis.custom_fields
                by_group_nested = cf_build_nested_terms_agg(
                    getattr(custom_group_cf, 'name', ''),
                    getattr(custom_group_cf, 'field_type', None),
                    "by_group",
                    size=20,
                    min_doc_count=0,
                    use_keyword=True,
                    filter_bucket_key="filtered",
                )
                total_stats_nested = cf_build_nested_terms_agg(
                    getattr(custom_group_cf, 'name', ''),
                    getattr(custom_group_cf, 'field_type', None),
                    "by_group",
                    size=20,
                    min_doc_count=1,
                    use_keyword=True,
                    filter_bucket_key="filtered",
                )
                group_totals_nested = total_stats_nested
                overall_stats_nested = total_stats_nested
        else:
            # Check if this is a percentile field
            if is_percentile_field:
                # Check if group_field == value_field (no explicit grouping - show overall trend)
                if group_field == value_field:
                    # Single line showing overall percentile trend (no grouping)
                    by_group_nested = {
                        "percentiles": {
                            "field": value_field,
                            "percents": [percentile_value]
                        }
                    }
                    total_stats_nested = by_group_nested
                    group_totals_nested = {}
                    overall_stats_nested = by_group_nested
                else:
                    # Multiple lines grouped by a categorical field (e.g., agent_id)
                    by_group_nested = {
                        "terms": {
                            "field": group_field,
                            "size": 20,
                            "min_doc_count": 0
                        },
                        "aggs": {
                            "value_stats": {
                                "percentiles": {
                                    "field": value_field,
                                    "percents": [percentile_value]
                                }
                            }
                        }
                    }
                    total_stats_nested = {
                        "percentiles": {
                            "field": value_field,
                            "percents": [percentile_value]
                        }
                    }
                    group_totals_nested = {
                        "terms": {
                            "field": group_field,
                            "size": 20
                        },
                        "aggs": {
                            "value_stats": {
                                "percentiles": {
                                    "field": value_field,
                                    "percents": [percentile_value]
                                }
                            }
                        }
                    }
                    overall_stats_nested = {
                        "percentiles": {
                            "field": value_field,
                            "percents": [percentile_value]
                        }
                    }
            else:
                # Regular non-percentile line chart aggregations
                by_group_nested = {
                    "terms": {
                        "field": group_field,
                        "size": 20,
                        "min_doc_count": 0
                    },
                    "aggs": {
                        "value_stats": {
                            "terms" if is_keyword_field else "stats": {
                                "field": value_field
                            }
                        }
                    }
                }
                total_stats_nested = {
                    "terms" if is_keyword_field else "stats": {
                        "field": value_field
                    }
                }
                group_totals_nested = {
                    "terms": {
                        "field": group_field,
                        "size": 20
                    }
                }
                overall_stats_nested = {
                    "terms" if is_keyword_field else "stats": {
                        "field": value_field
                    }
                }
    
        # Add aggregations to base query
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
                    "by_group": by_group_nested,
                    "total_stats": total_stats_nested
                }
            },
            "overall_stats": overall_stats_nested
        }
    
        # Only add group_totals if it's not empty (for ungrouped percentile charts, it's empty)
        if group_totals_nested:
            base_query["aggs"]["group_totals"] = group_totals_nested
    
        # Special case: DWR asked vs answered as synthetic grouping
        if group_field == 'dwr.question_asked':
            # Override with minimal aggregations - only asked/answered filters needed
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
                        "asked": {"filter": {"term": {"dwr.question_asked": True}}},
                        "answered": {"filter": {"exists": {"field": "dwr.result"}}}
                    }
                }
            }
    
        # Add nested aggregation for API success rates if needed
        if is_api_metrics:
            base_query["aggs"]["by_date"]["aggs"]["by_group"] = {
                "nested": {
                    "path": "api_metrics"
                },
                "aggs": {
                    "total_count": {
                        "value_count": {
                            "field": value_field
                        }
                    },
                    "by_group": {
                        "terms": {
                            "field": group_field,
                            "size": 20,
                            "min_doc_count": 0
                        }
                    }
                }
            }
    
        response = self.elastic_client.client.search(index=index, body=base_query)
        date_buckets = response['aggregations']['by_date']['buckets']
        if not date_buckets:
            Backend.warning(f"No date_buckets found in ES response for org {org_id} and chart filters {filter_fields}")
            return None
        
        # Detect the time × category special case where we want counts
        is_time_by_category = (
            bool(filter_fields)
            and filter_fields[0] == 'created_at'
            and is_keyword_field
            and value_field == group_field
            and (value_field.startswith('dwr.')
                 or value_field in ['session_analysis.sentiment', 'session_analysis.resolution_status', 'session_analysis.tags', 'hallucination_beta.severity', 'hallucination_beta.type']
            )
            or is_custom_field_group
        )
    
        # If synthetic asked/answered, short-circuit and build two series
        if group_field == 'dwr.question_asked':
            timestamps = []
            asked_series = { 'name': 'Asked', 'on_click': None, 'data': [] }
            answered_series = { 'name': 'Answered', 'on_click': None, 'data': [] }
            for date_bucket in date_buckets:
                ts = date_bucket['key']
                timestamps.append(ts)
                asked_count = date_bucket.get('asked', {}).get('doc_count', 0)
                answered_count = date_bucket.get('answered', {}).get('doc_count', 0)
                asked_series['data'].append({'label': ts, 'value': asked_count, 'color': None, 'on_click': None})
                answered_series['data'].append({'label': ts, 'value': answered_count, 'color': None, 'on_click': None})
    
            metrics = []
            return self._build_chart_response(
                chart=chart,
                chart_data=[asked_series, answered_series],
                metrics=metrics,
                filter_params=filter_params,
                y_axis=LINE_CHART_Y_AXIS_FIELDS.get('count', 'count')
            )
    
        # Special handling for ungrouped percentile line charts (single line)
        is_ungrouped_percentile = is_percentile_field and group_field == value_field
    
        if is_ungrouped_percentile:
            # For ungrouped percentile charts, create a single series with overall percentile values
            group_data = {"Overall": {}}
            for date_bucket in date_buckets:
                timestamp = date_bucket['key']
                by_group = date_bucket.get('by_group', {})
                percentile_val = by_group.get('values', {}).get(str(percentile_value))
    
                if percentile_val is not None:
                    group_data["Overall"][timestamp] = round(percentile_val, 1)
                else:
                    group_data["Overall"][timestamp] = 0
    
            # Build chart data with single series
            chart_data = [{
                'name': f"Overall P{int(percentile_value)}",
                'on_click': None,
                'data': [
                    {
                        'label': timestamp,
                        'value': group_data["Overall"][timestamp],
                        'color': None,
                        'on_click': None
                    }
                    for timestamp in sorted(group_data["Overall"].keys())
                ]
            }]
    
            return self._build_chart_response(
                chart=chart,
                chart_data=chart_data,
                metrics=[],
                filter_params=filter_params,
                y_axis=LINE_CHART_Y_AXIS_FIELDS.get('duration', 'duration')
            )
    
        # First collect all unique group values and timestamps
        unique_groups = set()
        timestamps = []
    
        # Create a mapping of template names to agent IDs
        template_to_agent_ids = {}
    
        for date_bucket in date_buckets:
            timestamps.append(date_bucket['key'])
            if is_number_custom_field:
                # NUMBER custom field: single series, no buckets - use stats aggregation result
                # The cf_name is used as the single "group" for display purposes
                cf_name = getattr(custom_group_cf, 'name', 'Value') if custom_group_cf else 'Value'
                unique_groups.add(cf_name)
                continue  # Skip bucket processing for NUMBER types
            elif is_api_metrics:
                group_buckets = date_bucket['by_group']['by_group']['buckets']
            elif is_custom_field_group:
                group_buckets = date_bucket['by_group']['filtered']['by_group']['buckets']
                # Normalize boolean CF keys to 'true'/'false'
                ft = str(getattr(custom_group_cf, 'field_type', '')).lower() if custom_group_cf is not None else ''
                if 'boolean' in ft:
                    for b in group_buckets:
                        if 'key_as_string' in b:
                            b['key'] = b.get('key_as_string', str(b.get('key'))).lower()
                # For selector CFs, keep only declared options
                if 'selector' in ft and selector_allowed_values is not None:
                    group_buckets = [b for b in group_buckets if str(b.get('key')) in selector_allowed_values]
            else:
                group_buckets = date_bucket['by_group']['buckets']

            for group_bucket in group_buckets:
                group_value = group_bucket['key']
                if group_value and group_value != "unknown":
                    # If this is an agent field, use the template name
                    if group_field == 'agent_id':
                        template_info = agent_mapping.get(group_value)
                        if template_info:  # Only add if we have a template info
                            unique_groups.add(template_info['agent_name'])
                            # Add agent ID to the template's list
                            if template_info['agent_name'] not in template_to_agent_ids:
                                template_to_agent_ids[template_info['agent_name']] = []
                            if group_value not in template_to_agent_ids[template_info['agent_name']]:
                                template_to_agent_ids[template_info['agent_name']].append(group_value)
                    else:
                        # Convert resolution status values to combine resolved/not_applicable
                        if group_field == 'session_analysis.resolution_status':
                            converted_value = convert_resolution_status_value(group_value, ResolutionStatusConversionMode.CHARTS)
                            unique_groups.add(converted_value)
                        else:
                            unique_groups.add(group_value)
        
        if not unique_groups:
            return None
    
        # Keep all groups for percentage calculation
        all_groups = unique_groups.copy()
    
        # Filter groups for display based on chart filter values if specified
        # This allows charts to show only specific categories (e.g., only "High" hallucination severity)
        groups_to_display = None
        for chart_filter in chart_filters:
            # Check if this filter corresponds to the group field
            # Need to map the filter field enum to the actual ES field
            filter_es_field = field_mapping.get(chart_filter.field)
            if filter_es_field == group_field and chart_filter.values:
                # Convert filter values for resolution_status to match converted group values
                filter_values = (
                    [convert_resolution_status_value(v, ResolutionStatusConversionMode.CHARTS) for v in chart_filter.values]
                    if group_field == 'session_analysis.resolution_status'
                    else chart_filter.values
                )
                groups_to_display = {g for g in unique_groups if g in filter_values}
                break
    
        # Initialize data structure for ALL groups (for correct percentage calculation)
        group_data = {group: {} for group in unique_groups}
        group_counts = {group: {} for group in unique_groups}
        
        # Track doc_count per timestamp for resolution status percentage charts
        timestamp_doc_counts = {}
        
        # Fill in the data points
        for date_bucket in date_buckets:
            timestamp = date_bucket['key']
            timestamp_doc_counts[timestamp] = date_bucket['doc_count']

            # Initialize all groups to 0 for this timestamp
            for group in unique_groups:
                group_data[group][timestamp] = 0
                group_counts[group][timestamp] = 0

            if is_number_custom_field:
                # NUMBER custom field: extract avg/sum from stats aggregation
                cf_name = getattr(custom_group_cf, 'name', 'Value') if custom_group_cf else 'Value'
                try:
                    stats = date_bucket['by_group']['filtered']['by_group']
                    # Determine which metric to use based on chart metric_types
                    metric_types = chart.metric_types or []
                    if MetricType.TOTAL.value in metric_types or 'total' in metric_types:
                        value = stats.get('sum', 0) or 0
                    else:
                        # Default to average
                        value = stats.get('avg', 0) or 0
                    group_data[cf_name][timestamp] = round(value, 2) if value else 0
                    group_counts[cf_name][timestamp] = stats.get('count', 0) or 0
                except (KeyError, TypeError):
                    group_data[cf_name][timestamp] = 0
                    group_counts[cf_name][timestamp] = 0
                continue  # Skip bucket processing for NUMBER types
            elif is_api_metrics:
                group_buckets = date_bucket['by_group']['by_group']['buckets']
            elif is_custom_field_group:
                group_buckets = date_bucket['by_group']['filtered']['by_group']['buckets']
                # Normalize boolean CF keys
                ft = str(getattr(custom_group_cf, 'field_type', '')).lower() if custom_group_cf is not None else ''
                if 'boolean' in ft:
                    for b in group_buckets:
                        if 'key_as_string' in b:
                            b['key'] = b.get('key_as_string', str(b.get('key'))).lower()
                # For selector CFs, keep only declared options
                if 'selector' in ft and selector_allowed_values is not None:
                    group_buckets = [b for b in group_buckets if str(b.get('key')) in selector_allowed_values]
            else:
                group_buckets = date_bucket['by_group']['buckets']

            # Get the total count for api_metrics.status percentage
            if is_api_metrics:
                total_count = sum(bucket['doc_count'] for bucket in group_buckets)
            
            # Fill in actual values
            for group_bucket in group_buckets:
                group_value = group_bucket['key']
                if group_value and group_value != "unknown":
                    # If this is an agent field, use the template name
                    if group_field == 'agent_id':
                        template_info = agent_mapping.get(group_value)
                        if template_info:  # Only process if we have a template info
                            # Get the sum and count for weighted average
                            if is_keyword_field:
                                # Only use doc_count for time × category; otherwise, keep legacy distinct-terms behavior
                                if is_time_by_category:
                                    value_sum = group_bucket.get('doc_count', 0)
                                else:
                                    value_sum = len(group_bucket['value_stats']['buckets'])
                                value_count = 1
                            else:
                                value_sum = group_bucket['value_stats']['sum'] if group_bucket['value_stats']['count'] > 0 else 0
                                value_count = group_bucket['value_stats']['count']
                            
                            if template_info['agent_name'] in group_data:
                                group_data[template_info['agent_name']][timestamp] += value_sum
                                group_counts[template_info['agent_name']][timestamp] += value_count
                    else:
                        # Convert resolution status values to combine resolved/not_applicable
                        # Handle resolution status as a special case - always use doc_count
                        if group_field == 'session_analysis.resolution_status':
                            converted_group_value = convert_resolution_status_value(group_value, ResolutionStatusConversionMode.CHARTS)
                            value = group_bucket.get('doc_count', 0)
                            if converted_group_value in group_data:
                                # Accumulate values when combining statuses (e.g., resolved + not_applicable)
                                group_data[converted_group_value][timestamp] += value
                        elif is_api_success_rate:
                            # For API status, the group field is already api_metrics.status
                            # By default show counts; if optional.y_axis_percentage is set, show percentage rate
                            doc_count = group_bucket.get('doc_count', 0)
                            if chart.optional and chart.optional.get('y_axis_percentage') is True:
                                # Calculate percentage rate (0-100 scale)
                                value = round((doc_count / total_count) * 100, 1) if total_count > 0 else 0
                            else:
                                # Default: show raw count
                                value = doc_count
                            if group_value in group_data:
                                group_data[group_value][timestamp] = value
                        elif is_api_name:
                            # For API names, show the count of each API name
                            value = group_bucket['doc_count']
                            if group_value in group_data:
                                group_data[group_value][timestamp] = value
                        elif is_keyword_field:
                            # Use doc_count only for time × category; else legacy distinct-terms count
                            value = (
                                group_bucket.get('doc_count', 0)
                                if is_time_by_category
                                else len(group_bucket['value_stats']['buckets'])
                            )
                            if group_value in group_data:
                                group_data[group_value][timestamp] = value
                        elif is_percentile_field:
                            # For percentile fields, extract percentile value
                            value = group_bucket['value_stats']['values'].get(str(percentile_value), 0)
                            if group_value in group_data:
                                group_data[group_value][timestamp] = value
                        else:
                            value = group_bucket['value_stats']['avg'] if group_bucket['value_stats']['count'] > 0 else 0
                            if group_value in group_data:
                                group_data[group_value][timestamp] = value
        
        # Calculate weighted averages for agent groups
        if group_field == 'agent_id':
            for group in unique_groups:
                for timestamp in timestamps:
                    if group_counts[group][timestamp] > 0:
                        group_data[group][timestamp] = group_data[group][timestamp] / group_counts[group][timestamp]
    
        # Convert to percentages if optional.y_axis_percentage is set (similar to percentile charts)
        # Skip API success rate charts since they handle percentage conversion directly above
        should_convert_to_percentage = (
            chart.optional
            and chart.optional.get('y_axis_percentage') is True
            and not is_api_success_rate
        )
    
        if should_convert_to_percentage:
            # Use doc_count for resolution status charts; otherwise sum groups
            if group_field == 'session_analysis.resolution_status':
                timestamp_totals = timestamp_doc_counts
            else:
                timestamp_totals = {
                    timestamp: sum(group_data[group].get(timestamp, 0) for group in unique_groups)
                    for timestamp in timestamps
                }
    
            # Convert counts to percentages
            for group in unique_groups:
                for timestamp in timestamps:
                    total = timestamp_totals[timestamp]
                    if total > 0:
                        # Convert to percentage (0-100 scale)
                        group_data[group][timestamp] = (group_data[group][timestamp] / total) * 100
                    else:
                        group_data[group][timestamp] = 0
    
        # Format chart data
        chart_data = []
        sorted_timestamps = sorted(timestamps)
        
        # Sort groups by their average value
        group_averages = {
            group: sum(values.values()) / len(values) if values else 0
            for group, values in group_data.items()
        }
        sorted_groups = sorted(
            group_averages.items(),
            key=lambda x: x[1],
            reverse=True
        )
        
        for group_value, _ in sorted_groups:
            # Skip groups that aren't in the display filter
            if groups_to_display is not None and group_value not in groups_to_display:
                continue
    
            # Build base on_click data for this group
            base_on_click = self._get_on_click_data(
                filter_params=filter_params,
                field_name=group_field,
                value=group_value
            )
            
            # For resolution status charts, expand converted values to include all underlying statuses
            # This ensures drilldown includes all tickets that were aggregated into the displayed value
            if group_field == 'session_analysis.resolution_status':
                expanded_values = expand_resolution_status_values([group_value], ResolutionStatusConversionMode.CHARTS)
                base_on_click = base_on_click or {}
                base_on_click['resolution_statuses'] = expanded_values
            
            # If grouping by a Custom Field, set proper custom_fields payload for on_click
            if is_custom_field_group and custom_group_cf is not None:
                base_on_click = base_on_click or {}
                if is_number_custom_field:
                    # For NUMBER fields, filter by presence (field exists)
                    base_on_click['custom_fields'] = {str(getattr(custom_group_cf, 'id')): ['__presence__']}
                else:
                    base_on_click['custom_fields'] = {str(getattr(custom_group_cf, 'id')): [group_value]}
            
            # Add additional filters from chart filters (skip first two)
            if len(chart_filters) > 2:
                for i, chart_filter in enumerate(chart_filters[2:], 2):
                    field = field_mapping.get(chart_filter.field)
                    if field and chart_filter.values:
                        if field == 'session_analysis.tags':
                            base_on_click['tags'] = chart_filter.values
                        elif field == 'session_analysis.sentiment':
                            base_on_click['sentiments'] = chart_filter.values
                        elif field == 'status':
                            base_on_click['status'] = chart_filter.values
                        elif field == 'agent_id':
                            base_on_click['agents'] = chart_filter.values
                        elif field == 'ticket_type':
                            base_on_click['ticket_types'] = chart_filter.values
                        elif field == 'reason':
                            base_on_click['reasons'] = chart_filter.values
                        elif field == 'api_metrics.name':
                            base_on_click['api_names'] = chart_filter.values
                        elif field == 'api_metrics.status':
                            base_on_click['api_statuses'] = chart_filter.values
                        elif field == 'repeat_session':
                            base_on_click['repeat_sessions'] = chart_filter.values
                        elif field == 'call_medium':
                            base_on_click['call_mediums'] = chart_filter.values
                        elif field == 'session_analysis.resolution_status':
                            base_on_click['resolution_statuses'] = chart_filter.values
                        elif field == 'intent':
                            base_on_click['intents'] = chart_filter.values
                        elif field == 'language':
                            base_on_click['languages'] = chart_filter.values
            
            # For agent_id, ensure we use the array of agent IDs
            if group_field == 'agent_id' and group_value in template_to_agent_ids:
                # Find the template ID for this group name
                template_id = None
                for agent_id, template_info in agent_mapping.items():
                    if template_info['agent_name'] == group_value:
                        template_id = template_info['agent_id']
                        break
                if template_id:
                    base_on_click['agents'] = [{
                        'agent_name': group_value,
                        'agent_id': template_id
                    }]
            
            # Custom display names for specific field values
            display_name = group_value
            # Strip .keyword suffix for comparison to handle org-specific field mappings
            normalized_group_field = group_field.replace('.keyword', '') if group_field else ''
            if normalized_group_field == 'hallucination_beta.severity' and group_value == 'High':
                display_name = 'Hallucinations Detected'
            
            series = {
                'name': display_name,
                'on_click': base_on_click,
                'data': []
            }
            
            # Add data points for each timestamp
            for timestamp in sorted_timestamps:
                # Create point-specific on_click data
                point_on_click = self._get_on_click_data(
                    filter_params=filter_params,
                    field_name=group_field,
                    value=group_value,
                    timestamp=timestamp,
                    interval=interval
                )
                
                # For resolution status charts, expand converted values to include all underlying statuses
                # This ensures drilldown includes all tickets that were aggregated into the displayed value
                if group_field == 'session_analysis.resolution_status':
                    expanded_values = expand_resolution_status_values([group_value], ResolutionStatusConversionMode.CHARTS)
                    point_on_click = point_on_click or {}
                    point_on_click['resolution_statuses'] = expanded_values
                
                if is_custom_field_group and custom_group_cf is not None:
                    point_on_click = point_on_click or {}
                    if is_number_custom_field:
                        # For NUMBER fields, filter by presence (field exists)
                        point_on_click['custom_fields'] = {str(getattr(custom_group_cf, 'id')): ['__presence__']}
                    else:
                        point_on_click['custom_fields'] = {str(getattr(custom_group_cf, 'id')): [group_value]}
                
                # Add additional filters from chart filters (skip first two)
                if len(chart_filters) > 2:
                    for i, chart_filter in enumerate(chart_filters[2:], 2):
                        field = field_mapping.get(chart_filter.field)
                        if field and chart_filter.values:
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
                            elif field == 'repeat_session':
                                point_on_click['repeat_sessions'] = chart_filter.values
                            elif field == 'call_medium':
                                point_on_click['call_mediums'] = chart_filter.values
                            elif field == 'session_analysis.resolution_status':
                                point_on_click['resolution_statuses'] = chart_filter.values
                            elif field == 'intent':
                                point_on_click['intents'] = chart_filter.values
                            elif field == 'language':
                                point_on_click['languages'] = chart_filter.values
                
                # For agent_id, ensure we use the array of agent IDs
                if group_field == 'agent_id' and group_value in template_to_agent_ids:
                    # Find the template ID for this group name
                    template_id = None
                    for agent_id, template_info in agent_mapping.items():
                        if template_info['agent_name'] == group_value:
                            template_id = template_info['agent_id']
                            break
                    if template_id:
                        point_on_click['agents'] = [{
                            'agent_name': group_value,
                            'agent_id': template_id
                        }]
                
                # Update time range for on_click
                if point_on_click and 'time_range' in point_on_click:
                    # Calculate interval duration in milliseconds
                    interval_duration = self._get_interval_duration_ms(interval)
                        
                    point_on_click['time_range'] = {
                        'start_time': timestamp,
                        'end_time': timestamp + interval_duration,
                        'timezone': filter_params.time_range.timezone,
                        'lookback': 'custom'
                    }
                
                # For API success rate, check if we have any data for this timestamp
                if is_api_metrics:
                    value = group_data[group_value][timestamp]
                    if value == 0 and group_counts[group_value][timestamp] == 0:
                        value = "n/a"
                else:
                    value = group_data[group_value][timestamp]
                
                data_point = {
                    'label': timestamp,
                    'value': value,
                    'color': None,
                    'on_click': point_on_click
                }
                series['data'].append(data_point)
            
            chart_data.append(series)
        
        # Get metrics based on chart.metric_types
        metrics = []
        if chart.metric_types:
            # Skip metrics calculation for percentile aggregations (incompatible with traditional sum/avg/count metrics)
            if is_percentile_field:
                # Percentile aggregations return a different structure (percentiles.values)
                # and don't support traditional sum/avg/count metrics
                Backend.info(
                    "Skipping metrics calculation for percentile line chart",
                    chart_id=chart.id,
                    value_field=value_field,
                    percentile_value=percentile_value
                )
            else:
                # Get overall stats from aggregation
                overall_stats = response['aggregations']['overall_stats']
                if is_api_metrics:
                    overall_stats = overall_stats['stats']
                elif is_number_custom_field:
                    # NUMBER custom fields have nested structure: filtered.by_group contains stats
                    try:
                        overall_stats = overall_stats['filtered']['by_group']
                    except (KeyError, TypeError):
                        overall_stats = {'count': 0, 'sum': 0, 'avg': 0}

                # Calculate total and average values based on aggregation type
                if is_keyword_field:
                    if is_time_by_category:
                        total_value = sum(b.get('doc_count', 0) for b in overall_stats.get('buckets', []))

                    else:
                        total_value = len(overall_stats['buckets'])
                    average_value = total_value  # For keyword fields, average is same as total
                elif is_number_custom_field:
                    total_value = overall_stats.get('sum', 0) if overall_stats.get('count', 0) > 0 else 0
                    average_value = overall_stats.get('avg', 0) if overall_stats.get('count', 0) > 0 else 0
                else:
                    total_value = overall_stats['sum'] if overall_stats['count'] > 0 else 0
                    average_value = overall_stats['avg'] if overall_stats['count'] > 0 else 0
    
                # Get previous period data for comparison
                previous_time_range = TimeRange(
                    start_time=filter_params.time_range.start_time - (filter_params.time_range.end_time - filter_params.time_range.start_time),
                    end_time=filter_params.time_range.start_time
                )
    
                # Build previous period query with the same aggregation structure
                previous_query = self._build_chart_query(org_id, filter_params, chart, team_id=team_id)
    
                # Find and update the time range filter
                for must_clause in previous_query["query"]["bool"]["must"]:
                    if "range" in must_clause and "created_at" in must_clause["range"]:
                        must_clause["range"]["created_at"] = {
                            "gte": previous_time_range.start_time,
                            "lte": previous_time_range.end_time
                        }
                        break
    
                # Add the same aggregation structure as the main query
                previous_query["aggs"] = {
                    "overall_stats": overall_stats_nested
                }
    
                previous_response = self.elastic_client.client.search(index=index, body=previous_query)
    
                # Get previous period stats
                previous_stats = previous_response['aggregations']['overall_stats']
                if is_api_metrics:
                    previous_stats = previous_stats['stats']
                elif is_number_custom_field:
                    # NUMBER custom fields have nested structure: filtered.by_group contains stats
                    try:
                        previous_stats = previous_stats['filtered']['by_group']
                    except (KeyError, TypeError):
                        previous_stats = {'count': 0, 'sum': 0, 'avg': 0}

                # Calculate previous period values based on aggregation type
                if is_keyword_field:
                    if is_time_by_category:
                        previous_total = sum(b.get('doc_count', 0) for b in previous_stats.get('buckets', []))
                    else:
                        previous_total = len(previous_stats['buckets'])
                    previous_avg = previous_total  # For keyword fields, average is same as total
                elif is_number_custom_field:
                    previous_total = previous_stats.get('sum', 0) if previous_stats.get('count', 0) > 0 else 0
                    previous_avg = previous_stats.get('avg', 0) if previous_stats.get('count', 0) > 0 else 0
                else:
                    previous_total = previous_stats['sum'] if previous_stats['count'] > 0 else 0
                    previous_avg = previous_stats['avg'] if previous_stats['count'] > 0 else 0
    
                # Determine if this is a duration metric
                is_duration = value_field == 'duration_seconds'
    
                # Add metrics based on chart.metric_types
                for metric_type in chart.metric_types:
                    if metric_type == MetricType.TOTAL:
                        total_change = ((total_value - previous_total) / previous_total * 100) if previous_total > 0 else 0
                        metrics.append({
                            'label': 'Total',
                            'value': round(total_value, 1),
                            'previous_value': round(previous_total, 1),
                            'change': round(total_change, 1),
                            'trend': self._get_trend(total_value, previous_total),
                            'unit': 'duration' if is_duration else ('percentage' if should_convert_to_percentage else 'count'),
                            'versions': filter_params.agent_versions if filter_params.agent_versions else []
                        })
                    elif metric_type == MetricType.AVERAGE:
                        avg_change = ((average_value - previous_avg) / previous_avg * 100) if previous_avg > 0 else 0
                        metrics.append({
                            'label': 'Average',
                            'value': round(average_value, 1),
                            'previous_value': round(previous_avg, 1),
                            'change': round(avg_change, 1),
                            'trend': self._get_trend(average_value, previous_avg),
                            'unit': 'duration' if is_duration else ('percentage' if should_convert_to_percentage else 'count'),
                            'versions': filter_params.agent_versions if filter_params.agent_versions else []
                        })
    
        # Determine y-axis type
        y_axis_value = LINE_CHART_Y_AXIS_FIELDS.get(value_field, "duration")
        # Time × category should be counts, not duration (DWR fields only)
        if is_time_by_category:
            y_axis_value = "count"
        # If we converted to percentages, update y-axis type
        if should_convert_to_percentage:
            y_axis_value = "percentage"
    
        # Create formatted response using the helper
        return self._build_chart_response(
            chart=chart,
            chart_data=chart_data,
            metrics=metrics,
            y_axis=y_axis_value
        )
