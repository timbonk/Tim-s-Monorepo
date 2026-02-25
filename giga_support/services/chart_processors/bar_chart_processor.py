"""
Bar Chart

Handles processing and data aggregation for BAR CHART types.
Extracted from ChartsService._process_bar_chart.
"""

import copy
from typing import Optional
from analytics.types import (
    DashboardViewChart,
    DashboardViewChartResponse,
    ChartFilter as ChartFilterType,
    FilterField,
)
from services.types import ResolutionStatus
from analytics.utils import (
    convert_status_value,
    convert_resolution_status_value,
    cf_get_terms_field,
    cf_build_nested_terms_agg,
)
from analytics.types import ResolutionStatusConversionMode
from services.chart_processors.base_processor import BaseChartProcessor
from services.charts_service import _language_queries
from custom_fields.models import CustomFieldDefinition

class BarChartProcessor(BaseChartProcessor):
    """Processes Bar Chart data"""

    def process(self, org_id: str, chart: DashboardViewChart, filter_params: ChartFilterType, query: dict, field_mapping: dict, index: str, team_id: Optional[str] = None) -> Optional[DashboardViewChartResponse]:
        """Process and return data for a bar chart"""
        # Get all chart filters
        chart_filters = chart.chart_filters.all()
        
        # Get all filter fields
        filter_fields = []
        for chart_filter in chart_filters:
            field = field_mapping.get(chart_filter.field)
            if field:
                filter_fields.append(field)
        
        # If no mapped fields, allow grouping by Custom Field name as primary
        cf_group = None  # (name, type, id)
        if not filter_fields and chart_filters:
            try:
                cf0 = CustomFieldDefinition.objects.filter(name=chart_filters[0].field).first()
                if cf0 and not chart_filters[0].values:
                    cf_group = (cf0.name, getattr(cf0, 'field_type', 'selector'), cf0.id)
            except Exception:
                cf_group = None

        # Need at least one mapped field unless grouping by CF
        if not filter_fields and cf_group is None:
            return None

        # First field is for values (y axis)
        value_field = filter_fields[0] if filter_fields else None
        
        # Check if second field has values selected - if so, treat it as a filter
        is_second_field_filter = False
        if len(chart_filters) > 1 and chart_filters[1].values:
            is_second_field_filter = True
        
        # Second field is for grouping (nested bars) only if it doesn't have values selected
        group_field = filter_fields[1] if len(filter_fields) > 1 and not is_second_field_filter else None
    
        # Get agent mapping if needed
        agent_mapping = {}
        if value_field == 'agent_id' or (group_field and group_field == 'agent_id'):
            agent_mapping = self._get_agent_mapping(org_id, filter_params, chart, index, team_id=team_id)
    
        # Get agent template mapping if needed
        agent_template_mapping = {}
        if value_field == 'agent_template_id' or (group_field and group_field == 'agent_template_id'):
            agent_template_ids = []
            for chart_filter in chart_filters:
                if chart_filter.field == FilterField.AGENT_TEMPLATE.value and chart_filter.values:
                    agent_template_ids.extend(chart_filter.values)
            if agent_template_ids:
                agent_template_mapping = self._get_agent_template_mapping(org_id, agent_template_ids)
    
        # Special handling for API duration buckets
        if value_field == 'api_metrics.duration_ms' and group_field:
            aggs_query = {
                "size": 0,
                "aggs": {
                    "api_duration_buckets": {
                        "nested": {
                            "path": "api_metrics"
                        },
                        "aggs": {
                            "duration_ranges": {
                                "range": {
                                    "field": "api_metrics.duration_ms",
                                    "ranges": [
                                        {"to": 200, "key": "<200ms"},
                                        {"from": 200, "to": 400, "key": "200-400ms"},
                                        {"from": 400, "to": 600, "key": "400-600ms"},
                                        {"from": 600, "to": 800, "key": "600-800ms"},
                                        {"from": 800, "to": 1000, "key": "800-1000ms"},
                                        {"from": 1000, "key": ">1000ms"}
                                    ]
                                },
                                "aggs": {
                                    "by_group": {
                                        "terms": {
                                            "field": group_field,
                                            "size": 1000
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
            query.update(aggs_query)
    
            response = self.elastic_client.client.search(index=index, body=query)
            group_buckets = response['aggregations']['api_duration_buckets']['duration_ranges']['buckets']
            chart_data = []
            for group_bucket in group_buckets:
                group_name = group_bucket['key']
                if group_field == 'agent_template_id':
                    template_info = agent_template_mapping.get(group_name)
                    if template_info:
                        group_name = template_info['agent_name']
                        
                duration_buckets = group_bucket['by_group']['buckets']
                total_count = sum(bucket['doc_count'] for bucket in duration_buckets)
                parent_on_click = self._get_on_click_data(
                    filter_params=filter_params,
                    field_name=group_field,
                    value=group_name
                )
                parent_on_click['api_duration_ms'] = group_name
                value_data = []
                for bucket in duration_buckets:
                    value_name = bucket['key']
                    if value_field == 'agent_template_id':
                        value_template_info = agent_template_mapping.get(value_name)
                        if value_template_info:
                            value_name = value_template_info['agent_name']
    
                    value_count = bucket['doc_count']
                    value_percentage = (value_count / total_count * 100) if total_count > 0 else 0
                    range_on_click = self._get_on_click_data(
                        filter_params=filter_params,
                        field_name='api_metrics.name',
                        value=value_name
                    )
                    range_on_click['api_names'] = [value_name]
                    value_point = {
                        'label': value_name,
                        'value': value_count,
                        'value_percentage': round(value_percentage, 1),
                        'on_click': range_on_click,
                        'color': None
                    }
                    value_data.append(value_point)
                value_data.sort(key=lambda x: x['value'], reverse=True)
                parent_point = {
                    'label': group_name,
                    'value': total_count,
                    'on_click': parent_on_click,
                    'data': value_data
                }
                chart_data.append(parent_point)
            metrics = self._get_chart_metrics(chart, org_id, filter_params, None, team_id=team_id)
            return self._build_chart_response(
                chart=chart,
                chart_data=chart_data,
                metrics=metrics
            )
        elif value_field == 'api_metrics.duration_ms' and not group_field:
            # When only api_duration_buckets is selected (no group field)
            # Create a simple range aggregation without grouping
            aggs_query = {
                "size": 0,
                "aggs": {
                    "duration_ranges": {
                        "nested": {
                            "path": "api_metrics"
                        },
                        "aggs": {
                            "duration_buckets": {
                                "range": {
                                    "field": "api_metrics.duration_ms",
                                    "ranges": [
                                        {"to": 200, "key": "<200ms"},
                                        {"from": 200, "to": 400, "key": "200-400ms"},
                                        {"from": 400, "to": 600, "key": "400-600ms"},
                                        {"from": 600, "to": 800, "key": "600-800ms"},
                                        {"from": 800, "to": 1000, "key": "800-1000ms"},
                                        {"from": 1000, "key": ">1000ms"}
                                    ]
                                }
                            }
                        }
                    }
                }
            }
            query.update(aggs_query)
    
            response = self.elastic_client.client.search(index=index, body=query)
            duration_buckets = response['aggregations']['duration_ranges']['duration_buckets']['buckets']
            data_points = []
            total_count = sum(bucket['doc_count'] for bucket in duration_buckets)
            
            for bucket in duration_buckets:
                duration_range = bucket['key']
                count = bucket['doc_count']
                percentage = (count / total_count * 100) if total_count > 0 else 0
                
                on_click = self._get_on_click_data(
                    filter_params=filter_params,
                    field_name='api_metrics.duration_ms',
                    value=duration_range
                )
                on_click['api_duration_buckets'] = [duration_range]
                
                data_point = {
                    'label': duration_range,
                    'value': count,
                    'value_percentage': round(percentage, 1),
                    'on_click': on_click,
                    'color': None
                }
                data_points.append(data_point)
            
            # Wrap the data points in a series structure for the frontend
            chart_data = [{
                'name': chart.title or 'Duration Distribution',
                'data': data_points
            }]
            
            metrics = self._get_chart_metrics(chart, org_id, filter_params, None, team_id=team_id)
            return self._build_chart_response(
                chart=chart,
                chart_data=chart_data,
                metrics=metrics
            )
    
        # Use the query parameter which already has team scoping and other filters from _build_chart_query
        base_query = copy.deepcopy(query)

        # Ensure query structure exists
        if "query" not in base_query:
            base_query["query"] = {"bool": {"must": []}}
        elif "bool" not in base_query["query"]:
            base_query["query"] = {"bool": {"must": [base_query["query"]]}}
        elif "must" not in base_query["query"]["bool"]:
            base_query["query"]["bool"]["must"] = []
        
        # Add any additional chart-specific filters that aren't already in the query
        # (Most filters should already be in the query from _build_chart_query)
    
        # Add agent_versions filter if provided
        if filter_params.agent_versions:
            from shared.utils.agent_version import to_legacy_es_agent_version
            base_query["query"]["bool"]["must"].append({
                "terms": {
                    "agent_version": [to_legacy_es_agent_version(v) for v in filter_params.agent_versions]
                }
            })
    
        # Add all fields with values as filters
        for i, field in enumerate(filter_fields):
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
                    # Filter by agent_id
                    base_query["query"]["bool"]["must"].append({
                        "terms": {
                            "agent_id": chart_filter.values
                        }
                    })
                elif field == 'agent_template_id':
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
                else:
                    base_query["query"]["bool"]["must"].append({
                        "terms": {
                            field: chart_filter.values
                        }
                    })
    
        # Detect split-by Custom Field when second filter is a CF name with no values
        cf_split = None  # (name, type)
        if not group_field and len(chart_filters) > 1 and not is_second_field_filter:
            try:
                cf2 = CustomFieldDefinition.objects.filter(name=chart_filters[1].field).first()
                if cf2:
                    cf_split = (cf2.name, getattr(cf2, 'field_type', 'selector'))
            except Exception:
                cf_split = None

        # Build aggregation query based on whether we have a group field or CF split
        if cf_group is not None and not group_field:
            # Group by Custom Field values (single level)
            cf_name, cf_type, _ = cf_group
            aggs_query = {
                "size": 0,
                "aggs": {
                    "by_value": cf_build_nested_terms_agg(
                        cf_name,
                        cf_type,
                        "by_cf",
                        size=1000,
                        min_doc_count=1,
                        use_keyword=True,
                        filter_bucket_key="only_cf",
                    )
                }
            }
        elif group_field and not is_second_field_filter:
            # Two-level aggregation for value and group fields
            if value_field is None:
                return None
            if group_field.startswith('api_metrics') or value_field.startswith('api_metrics'):
                aggs_query = {
                    "size": 0,
                    "aggs": {
                        "by_group": {
                            "nested": {
                                "path": "api_metrics"
                            },
                            "aggs": {
                                "by_group": {
                                    "terms": {
                                        "field": group_field,
                                        "size": 1000,
                                        "min_doc_count": 1,
                                        **({"missing": ResolutionStatus.NULL_OR_MISSING} if group_field in ('session_analysis.resolution_status',) else {})
                                    },
                                    "aggs": {
                                        "by_value": {
                                            "terms": {
                                                "field": value_field,
                                                "size": 1000,
                                                "min_doc_count": 1,
                                                **({"missing": ResolutionStatus.NULL_OR_MISSING} if value_field in ('session_analysis.resolution_status',) else {})
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            else:
                aggs_query = {
                    "size": 0,
                    "aggs": {
                        "by_group": {
                            "terms": {
                                "field": group_field,
                                "size": 1000,
                                "min_doc_count": 1,
                                **({"missing": ResolutionStatus.NULL_OR_MISSING} if group_field in ('session_analysis.resolution_status',) else {})
                            },
                            "aggs": {
                                "by_value": {
                                    "terms": {
                                        "field": value_field,
                                        "size": 1000,
                                        "min_doc_count": 1,
                                        **({"missing": ResolutionStatus.NULL_OR_MISSING} if value_field in ('session_analysis.resolution_status',) else {})
                                    }
                                }
                            }
                        }
                    }
                }
        elif cf_split is not None:
            # Two-level aggregation: by value_field then split by CF values
            # Need value_field to aggregate by, otherwise can't build query
            if value_field is None:
                return None
            cf_name, cf_type = cf_split
            cf_value_field = cf_get_terms_field(cf_type, use_keyword=False)
            if value_field.startswith('api_metrics'):
                aggs_query = {
                    "size": 0,
                    "aggs": {
                        "by_value": {
                            "nested": {"path": "api_metrics"},
                            "aggs": {
                                "by_value": {
                                    "terms": {
                                        "field": value_field,
                                        "size": 1000,
                                        "min_doc_count": 1
                                    },
                                    "aggs": {
                                        "to_root": {"reverse_nested": {} ,
                                            "aggs": {
                                                "cf": {
                                                    "nested": {"path": "session_analysis.custom_fields"},
                                                    "aggs": {
                                                        "only_cf": {
                                                            "filter": {"term": {"session_analysis.custom_fields.name": cf_name}},
                                                            "aggs": {
                                                                "by_cf": {
                                                                    "terms": {"field": cf_value_field, "size": 1000, "min_doc_count": 1}
                                                                }
                                                            }
                                                        }
                                                    }
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            else:
                aggs_query = {
                    "size": 0,
                    "aggs": {
                        "by_value": {
                            "terms": {
                                "field": value_field,
                                "size": 1000,
                                "min_doc_count": 1
                            },
                            "aggs": {
                                "cf": {
                                    "nested": {"path": "session_analysis.custom_fields"},
                                    "aggs": {
                                        "only_cf": {
                                            "filter": {"term": {"session_analysis.custom_fields.name": cf_name}},
                                            "aggs": {
                                                "by_cf": {
                                                    "terms": {"field": cf_value_field, "size": 1000, "min_doc_count": 1}
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
        else:
            # Single-level aggregation for value field only
            if value_field is None:
                return None
            if value_field.startswith('api_metrics'):
                aggs_query = {
                    "size": 0,
                    "aggs": {
                        "by_value": {
                            "nested": {
                                "path": "api_metrics"
                            },
                            "aggs": {
                                "by_value": {
                                    "terms": {
                                        "field": value_field,
                                        "size": 1000,
                                        "min_doc_count": 1
                                    }
                                }
                            }
                        }
                    }
                }
            else:
                aggs_query = {
                    "size": 0,
                    "aggs": {
                        "by_value": {
                            "terms": {
                                "field": value_field,
                                "size": 1000,
                                "min_doc_count": 1,
                                **({"missing": ResolutionStatus.NULL_OR_MISSING} if value_field in ('session_analysis.resolution_status',) else {})
                            }
                        }
                    }
                }
    
        # Update base query with aggregations
        base_query.update(aggs_query)
    
        # Execute query
        response = self.elastic_client.client.search(index=index, body=base_query)
        # Format chart data based on whether we have a group field
        chart_data = []
        
        if cf_group is not None and not group_field:
            # Single-level CF grouping
            value_buckets = response['aggregations']['by_value']['only_cf']['by_cf']['buckets']
            # Normalize boolean CF keys to 'true'/'false'
            if str(cf_group[1]).lower() == 'boolean':
                for b in value_buckets:
                    if 'key_as_string' in b:
                        b['key'] = b.get('key_as_string', str(b.get('key'))).lower()
            total_count = sum(bucket['doc_count'] for bucket in value_buckets)

            for value_bucket in value_buckets:
                value_name = value_bucket['key']
                if value_name is None or value_name == "unknown":
                    continue
                value_count = value_bucket['doc_count']
                value_percentage = (value_count / total_count) if total_count > 0 else 0

                # on_click payload with CF id/value
                on_click = self._get_on_click_data(filter_params=filter_params)
                try:
                    cf_id = cf_group[2]
                    cf_val = str(value_name) if str(cf_group[1]).lower() != 'boolean' else str(value_name).strip().lower()
                    on_click['custom_fields'] = {str(cf_id): [cf_val]}
                except Exception:
                    pass

                # Child point
                value_point = {
                    'label': str(value_name).title(),
                    'value': value_count,
                    'value_percentage': round(value_percentage * 100, 1),
                    'on_click': on_click,
                    'color': None,
                    'data': []
                }
                # Parent wrapper for consistency
                parent_point = {
                    'label': str(value_name).title(),
                    'value': value_count,
                    'value_percentage': round(value_percentage * 100, 1),
                    'on_click': None,
                    'data': [value_point]
                }
                chart_data.append(parent_point)
        
        elif group_field and not is_second_field_filter:
            # Handle two-level aggregation
            if value_field is None:
                return None
            if group_field.startswith('api_metrics') or value_field.startswith('api_metrics'):
                # For nested aggregations, we need to go one level deeper
                group_buckets = response['aggregations']['by_group']['by_group']['buckets']
            else:
                group_buckets = response['aggregations']['by_group']['buckets']
            total_count = sum(bucket['doc_count'] for bucket in group_buckets)
            
            # For agent_id, combine groups by template name
            if group_field == 'agent_id':
                combined_groups = {}
                for group_bucket in group_buckets:
                    group_value = group_bucket['key']
                    if group_value == "unknown" or not group_value:
                        continue
                    
                    template_info = agent_mapping.get(group_value)
                    if not template_info:  # Skip if no template info
                        continue
                        
                    template_name = template_info['agent_name']
                    if template_name in combined_groups:
                        # Combine value buckets
                        for value_bucket in group_bucket['by_value']['buckets']:
                            value_name = value_bucket['key']
                            if value_name == "unknown" or not value_name:
                                continue
                                
                            # Find matching value bucket in combined group
                            found = False
                            for existing_value in combined_groups[template_name]['by_value']['buckets']:
                                if existing_value['key'] == value_name:
                                    existing_value['doc_count'] += value_bucket['doc_count']
                                    found = True
                                    break
                                    
                            if not found:
                                combined_groups[template_name]['by_value']['buckets'].append(value_bucket)
                                
                        # Update group total
                        combined_groups[template_name]['doc_count'] += group_bucket['doc_count']
                    else:
                        combined_groups[template_name] = {
                            'key': template_name,
                            'doc_count': group_bucket['doc_count'],
                            'by_value': {
                                'buckets': group_bucket['by_value']['buckets']
                            }
                        }
                group_buckets = list(combined_groups.values())
                
            # Convert hidden fields
            if group_field in ('status', 'session_analysis.resolution_status'):
                combined_groups = {}
                for group_bucket in group_buckets:
                    group_value = group_bucket['key']
                    if group_value == "unknown" or not group_value:
                        continue
                        
                    if group_field == 'status':
                        converted_status = convert_status_value(group_value)
                    if group_field == 'session_analysis.resolution_status':
                        converted_status = convert_resolution_status_value(group_value, ResolutionStatusConversionMode.CHARTS)
                    
                    if converted_status in combined_groups:
                        # Combine value buckets
                        for value_bucket in group_bucket['by_value']['buckets']:
                            value_name = value_bucket['key']
                            if value_name == "unknown" or not value_name:
                                continue
                                
                            # Find matching value bucket in combined group
                            found = False
                            for existing_value in combined_groups[converted_status]['by_value']['buckets']:
                                if existing_value['key'] == value_name:
                                    existing_value['doc_count'] += value_bucket['doc_count']
                                    found = True
                                    break
                                    
                            if not found:
                                combined_groups[converted_status]['by_value']['buckets'].append(value_bucket)
                                
                        # Update group total
                        combined_groups[converted_status]['doc_count'] += group_bucket['doc_count']
                    else:
                        combined_groups[converted_status] = {
                            'key': converted_status,
                            'doc_count': group_bucket['doc_count'],
                            'by_value': {
                                'buckets': group_bucket['by_value']['buckets']
                            }
                        }
                group_buckets = list(combined_groups.values())
            
            for group_bucket in group_buckets:
                group_name = group_bucket['key']
                if group_name == "unknown" or not group_name:
                    continue
    
                group_total = group_bucket['doc_count']
                group_percentage = (group_total / total_count) if total_count > 0 else 0
                
                # Process value breakdown
                value_data = []
                value_buckets = group_bucket['by_value']['buckets']
                
                # For agent_id, combine values by template name
                if value_field == 'agent_id':
                    combined_values = {}
                    for value_bucket in value_buckets:
                        value_name = value_bucket['key']
                        if value_name == "unknown" or not value_name:
                            continue
                            
                        template_info = agent_mapping.get(value_name)
                        if not template_info:  # Skip if no template info
                            continue
                            
                        template_name = template_info['agent_name']
                        if template_name in combined_values:
                            combined_values[template_name]['doc_count'] += value_bucket['doc_count']
                        else:
                            combined_values[template_name] = {
                                'key': template_name,
                                'doc_count': value_bucket['doc_count']
                            }
                    value_buckets = list(combined_values.values())
                    
                # Convert hidden fields
                if value_field in ('status', 'session_analysis.resolution_status'):
                    combined_values = {}
                    for value_bucket in value_buckets:
                        value_name = value_bucket['key']
                        if value_name == "unknown" or not value_name:
                            continue
                            
                        if value_field == 'status':
                            converted_status = convert_status_value(value_name)
                        elif value_field == 'session_analysis.resolution_status':
                            converted_status = convert_resolution_status_value(value_name, ResolutionStatusConversionMode.CHARTS)
                        
                        if converted_status in combined_values:
                            combined_values[converted_status]['doc_count'] += value_bucket['doc_count']
                        else:
                            combined_values[converted_status] = {
                                'key': converted_status,
                                'doc_count': value_bucket['doc_count']
                            }
                    value_buckets = list(combined_values.values())
                # For repeat_session, convert boolean to string
                elif value_field == 'repeat_session':
                    combined_values = {}
                    for value_bucket in value_buckets:
                        value_name = value_bucket['key']
                        if value_name is None:
                            continue
                        
                        # Convert boolean to string
                        display_name = "Repeated Session" if value_name == 1 else "Single Session" if value_name == 0 else str(value_name)
                        
                        if display_name in combined_values:
                            combined_values[display_name]['doc_count'] += value_bucket['doc_count']
                        else:
                            combined_values[display_name] = {
                                'key': display_name,
                                'doc_count': value_bucket['doc_count']
                            }
                    value_buckets = list(combined_values.values())
    
                # Calculate total for this group's values
                group_value_total = sum(bucket['doc_count'] for bucket in value_buckets)
                
                for value_bucket in value_buckets:
                    value_name = value_bucket['key']
                    if value_field == 'agent_template_id':
                        value_template_info = agent_template_mapping.get(value_name)
                        if value_template_info:
                            value_name = value_template_info['agent_name']
                    if value_name == "unknown" or not value_name:
                        continue
    
                    value_count = value_bucket['doc_count']
                    value_percentage = (value_count / group_value_total) if group_value_total > 0 else 0
                    
                    # Build on_click data using the helper
                    on_click = self._get_on_click_data(
                        filter_params=filter_params,
                        field_name=value_field,
                        value=value_name
                    )
                    
                    # Add agent template information to on_click if agent template filters are present
                    if hasattr(filter_params, 'agent_template_ids') and filter_params.agent_template_ids:
                        # Get agent template mapping for on_click data
                        agent_template_mapping_for_onclick = self._get_agent_template_mapping(org_id, filter_params.agent_template_ids)
                        if agent_template_mapping_for_onclick:
                            # Add all agent templates to on_click data
                            agent_info = []
                            for template_id, template_info in agent_template_mapping_for_onclick.items():
                                agent_info.append({
                                    'agent_name': template_info['agent_name'],
                                    'agent_id': template_info['agent_id']
                                })
                            on_click['agents'] = agent_info
                    
                    # For agent_id, add template ID to on_click
                    if value_field == 'agent_id':
                        # Find the template ID for this agent name
                        template_id = None
                        for agent_id, template_info in agent_mapping.items():
                            if template_info['agent_name'] == value_name:
                                template_id = template_info['agent_id']
                                break
                        if template_id:
                            on_click['agents'] = [{
                                'agent_name': value_name,
                                'agent_id': template_id
                            }]
                    
                    if value_field == 'agent_template_id':
                        value_template_info = agent_template_mapping.get(value_bucket['key'])
                        if value_template_info:
                            on_click['agents'] = [{
                                'agent_name': value_template_info['agent_name'],
                                'agent_id': value_template_info['agent_id']
                            }]
    
                    # Add parent field filter
                    if group_field == 'session_analysis.tags':
                        on_click['tags'] = [group_name]
                    elif group_field == 'session_analysis.sentiment':
                        on_click['sentiments'] = [group_name]
                    elif group_field == 'status':
                        on_click['status'] = [group_name]
                    elif group_field == 'agent_id':
                        # Find the template ID for this group name
                        template_id = None
                        for agent_id, template_info in agent_mapping.items():
                            if template_info['agent_name'] == group_name:
                                template_id = template_info['agent_id']
                                break
                        if template_id:
                            on_click['agents'] = [{
                                'agent_name': group_name,
                                'agent_id': template_id
                            }]
                    elif group_field == 'ticket_type':
                        on_click['ticket_types'] = [group_name]
                    elif group_field == 'reason':
                        on_click['reasons'] = [group_name]
                    elif group_field == 'api_metrics.name':
                        on_click['api_names'] = [group_name]
                    elif group_field == 'api_metrics.status':
                        on_click['api_statuses'] = [group_name]
                    elif group_field == 'repeat_session':
                        on_click['repeat_sessions'] = [group_name]
                    elif group_field == 'call_medium':
                        on_click['call_mediums'] = [group_name]
                    elif group_field == 'session_analysis.resolution_status':
                        on_click['resolution_statuses'] = [group_name]
                    elif group_field == 'intent':
                        on_click['intents'] = [group_name]
                    elif group_field == 'sub_intents':
                        on_click['sub_intents'] = [group_name]
                    elif group_field == 'language':
                        on_click['languages'] = [group_name]
                    
                    # Add value field filter
                    if value_field == 'session_analysis.tags':
                        on_click['tags'] = [value_name]
                    elif value_field == 'session_analysis.sentiment':
                        on_click['sentiments'] = [value_name]
                    elif value_field == 'status':
                        on_click['status'] = [value_name]
                    elif value_field == 'ticket_type':
                        on_click['ticket_types'] = [value_name]
                    elif value_field == 'reason':
                        on_click['reasons'] = [value_name]
                    elif value_field == 'api_metrics.name':
                        on_click['api_names'] = [value_name]
                    elif value_field == 'api_metrics.status':
                        on_click['api_statuses'] = [value_name]
                    elif value_field == 'repeat_session':
                        on_click['repeat_sessions'] = [value_name]
                    elif value_field == 'call_medium':
                        on_click['call_mediums'] = [value_name]
                    elif value_field == 'session_analysis.resolution_status':
                        on_click['resolution_statuses'] = [value_name]
                    elif value_field == 'intent':
                        on_click['intents'] = [value_name]
                    elif value_field == 'language':
                        on_click['languages'] = [value_name]
                    
                    # Add any additional filter fields to on_click
                    for i in range(2, len(filter_fields)):
                        additional_field = filter_fields[i]
                        chart_filter = chart_filters[i]
                        if chart_filter.values:
                            if additional_field == 'session_analysis.tags':
                                if 'tags' in on_click:
                                    on_click['tags'].extend(chart_filter.values)
                                else:
                                    on_click['tags'] = chart_filter.values
                            elif additional_field == 'session_analysis.sentiment':
                                if 'sentiments' in on_click:
                                    on_click['sentiments'].extend(chart_filter.values)
                                else:
                                    on_click['sentiments'] = chart_filter.values
                            elif additional_field == 'status':
                                if 'status' in on_click:
                                    on_click['status'].extend(chart_filter.values)
                                else:
                                    on_click['status'] = chart_filter.values
                            elif additional_field == 'agent_id':
                                if 'agents' in on_click:
                                    on_click['agents'].extend(chart_filter.values)
                                else:
                                    on_click['agents'] = chart_filter.values
                            elif additional_field == 'ticket_type':
                                if 'ticket_types' in on_click:
                                    on_click['ticket_types'].extend(chart_filter.values)
                                else:
                                    on_click['ticket_types'] = chart_filter.values
                            elif additional_field == 'reason':
                                if 'reasons' in on_click:
                                    on_click['reasons'].extend(chart_filter.values)
                                else:
                                    on_click['reasons'] = chart_filter.values
                            elif additional_field == 'api_metrics.name':
                                if 'api_names' in on_click:
                                    on_click['api_names'].extend(chart_filter.values)
                                else:
                                    on_click['api_names'] = chart_filter.values
                            elif additional_field == 'api_metrics.status':
                                if 'api_statuses' in on_click:
                                    on_click['api_statuses'].extend(chart_filter.values)
                                else:
                                    on_click['api_statuses'] = chart_filter.values
                            elif additional_field == 'repeat_session':
                                if 'repeat_sessions' in on_click:
                                    on_click['repeat_sessions'].extend(chart_filter.values)
                                else:
                                    on_click['repeat_sessions'] = chart_filter.values
                            elif additional_field == 'call_medium':
                                if 'call_mediums' in on_click:
                                    on_click['call_mediums'].extend(chart_filter.values)
                                else:
                                    on_click['call_mediums'] = chart_filter.values
                            elif additional_field == 'session_analysis.resolution_status':
                                if 'resolution_statuses' in on_click:
                                    on_click['resolution_statuses'].extend(chart_filter.values)
                                else:
                                    on_click['resolution_statuses'] = chart_filter.values
                            elif additional_field == 'intent':
                                if 'intents' in on_click:
                                    on_click['intents'].extend(chart_filter.values)
                                else:
                                    on_click['intents'] = chart_filter.values
                            elif additional_field == 'language':
                                if 'languages' in on_click:
                                    on_click['languages'].extend(chart_filter.values)
                                else:
                                    on_click['languages'] = chart_filter.values
                    
                    value_point = {
                        'label': value_name.title(),
                        'value': value_count,
                        'value_percentage': round(value_percentage * 100, 1),
                        'on_click': on_click,
                        'color': None,
                        'data': []  # Always include empty data array for consistency
                    }
                    value_data.append(value_point)
                
                # Sort value data by value in descending order
                value_data.sort(key=lambda x: x['value'], reverse=True)
                
                # Build parent on_click data
                parent_on_click = self._get_on_click_data(
                    filter_params=filter_params,
                    field_name=group_field,
                    value=group_name
                )
                
                # For agent_id, add template ID to parent on_click
                if group_field == 'agent_id':
                    # Find the template ID for this group name
                    template_id = None
                    for agent_id, template_info in agent_mapping.items():
                        if template_info['agent_name'] == group_name:
                            template_id = template_info['agent_id']
                            break
                    if template_id:
                        parent_on_click['agents'] = [{
                            'agent_name': group_name,
                            'agent_id': template_id
                        }]
                
                if group_field == 'agent_template_id':
                    template_info = agent_template_mapping.get(group_bucket['key'])
                    if template_info:
                        parent_on_click['agents'] = [{
                            'agent_name': template_info['agent_name'],
                            'agent_id': template_info['agent_id']
                        }]
    
                # Add any additional filter fields to parent on_click
                for i in range(2, len(filter_fields)):
                    additional_field = filter_fields[i]
                    chart_filter = chart_filters[i]
                    if chart_filter.values:
                        if additional_field == 'session_analysis.tags':
                            parent_on_click['tags'] = chart_filter.values
                        elif additional_field == 'session_analysis.sentiment':
                            parent_on_click['sentiments'] = chart_filter.values
                        elif additional_field == 'status':
                            parent_on_click['status'] = chart_filter.values
                        elif additional_field == 'agent_id':
                            parent_on_click['agents'] = chart_filter.values
                        elif additional_field == 'ticket_type':
                            parent_on_click['ticket_types'] = chart_filter.values
                        elif additional_field == 'reason':
                            parent_on_click['reasons'] = chart_filter.values
                        elif additional_field == 'api_metrics.name':
                            parent_on_click['api_names'] = chart_filter.values
                        elif additional_field == 'api_metrics.status':
                            parent_on_click['api_statuses'] = chart_filter.values
                        elif additional_field == 'repeat_session':
                            parent_on_click['repeat_sessions'] = chart_filter.values
                        elif additional_field == 'call_medium':
                            parent_on_click['call_mediums'] = chart_filter.values
                        elif additional_field == 'session_analysis.resolution_status':
                            parent_on_click['resolution_statuses'] = chart_filter.values
                        elif additional_field == 'intent':
                            parent_on_click['intents'] = chart_filter.values
                        elif additional_field == 'language':
                            parent_on_click['languages'] = chart_filter.values
                
                group_point = {
                    'label': group_name.title(),
                    'value': group_total,
                    'value_percentage': round(group_percentage * 100, 1),
                    'on_click': parent_on_click,
                    'data': value_data
                }
                chart_data.append(group_point)
        elif cf_split is not None:
            # Handle two-level aggregation by CF
            if value_field is None:
                return None
            if value_field.startswith('api_metrics'):
                value_buckets = response['aggregations']['by_value']['by_value']['buckets']
            else:
                value_buckets = response['aggregations']['by_value']['buckets']
            total_count = sum(bucket['doc_count'] for bucket in value_buckets)

            for value_bucket in value_buckets:
                value_name = value_bucket['key']
                if value_name == "unknown" or value_name is None:
                    continue

                # Determine CF sub-buckets path
                if value_field.startswith('api_metrics'):
                    cf_buckets = value_bucket.get('to_root', {}).get('cf', {}).get('only_cf', {}).get('by_cf', {}).get('buckets', [])
                else:
                    cf_buckets = value_bucket.get('cf', {}).get('only_cf', {}).get('by_cf', {}).get('buckets', [])

                # Normalize boolean CF keys in split buckets
                try:
                    if str(cf_split[1]).lower() == 'boolean':
                        for b in cf_buckets:
                            if 'key_as_string' in b:
                                b['key'] = b.get('key_as_string', str(b.get('key'))).lower()
                except Exception:
                    pass

                group_value_total = sum(b.get('doc_count', 0) for b in cf_buckets)
                value_data = []

                for cf_bucket in cf_buckets:
                    cf_key = cf_bucket['key']
                    if cf_key is None or cf_key == "unknown":
                        continue
                    value_count = cf_bucket['doc_count']
                    value_percentage = (value_count / total_count) if total_count > 0 else 0

                    on_click = self._get_on_click_data(
                        filter_params=filter_params,
                        field_name=value_field,
                        value=value_name
                    )
                    # Create value point for this CF bucket
                    value_point = {
                        'label': str(cf_key).title(),
                        'value': value_count,
                        'value_percentage': round(value_percentage * 100, 1),
                        'on_click': on_click,
                        'color': None,
                        'data': []
                    }
                    value_data.append(value_point)

                value_data.sort(key=lambda x: x['value'], reverse=True)

                parent_point = {
                    'label': str(value_name).title(),
                    'value': sum(v['value'] for v in value_data),
                    'value_percentage': round(((sum(v['value'] for v in value_data)) / total_count * 100) if total_count > 0 else 0, 1),
                    'on_click': None,
                    'data': value_data
                }
                chart_data.append(parent_point)

        else:
            # Handle single-level aggregation
            if value_field.startswith('api_metrics'):
                # For nested aggregations, we need to go one level deeper
                value_buckets = response['aggregations']['by_value']['by_value']['buckets']
            else:
                value_buckets = response['aggregations']['by_value']['buckets']
            total_count = sum(bucket['doc_count'] for bucket in value_buckets)
            
            # For agent_id, combine values by template name
            if value_field == 'agent_id':
                combined_values = {}
                for value_bucket in value_buckets:
                    value_name = value_bucket['key']
                    if value_name == "unknown" or not value_name:
                        continue
                        
                    template_info = agent_mapping.get(value_name)
                    if not template_info:  # Skip if no template info
                        continue
                        
                    template_name = template_info['agent_name']
                    if template_name in combined_values:
                        combined_values[template_name]['doc_count'] += value_bucket['doc_count']
                    else:
                        combined_values[template_name] = {
                            'key': template_name,
                            'doc_count': value_bucket['doc_count']
                        }
                value_buckets = list(combined_values.values())
                
            # Convert hidden fields
            if value_field in ('status', 'session_analysis.resolution_status'):
                combined_values = {}
                for value_bucket in value_buckets:
                    value_name = value_bucket['key']
                    if value_name == "unknown" or not value_name:
                        continue
                        
                    if value_field == 'status':
                        converted_status = convert_status_value(value_name)
                    if value_field == 'session_analysis.resolution_status':
                        converted_status = convert_resolution_status_value(value_name, ResolutionStatusConversionMode.CHARTS)
                    
                    if converted_status in combined_values:
                        combined_values[converted_status]['doc_count'] += value_bucket['doc_count']
                    else:
                        combined_values[converted_status] = {
                            'key': converted_status,
                            'doc_count': value_bucket['doc_count']
                        }
                value_buckets = list(combined_values.values())
            # For repeat_session, convert boolean to string
            elif value_field == 'repeat_session':
                combined_values = {}
                for value_bucket in value_buckets:
                    value_name = value_bucket['key']
                    if value_name is None:
                        continue
                        
                    # Convert boolean to string
                    display_name = "Repeated Session" if value_name == 1 else "Single Session" if value_name == 0 else str(value_name)
                    
                    if display_name in combined_values:
                        combined_values[display_name]['doc_count'] += value_bucket['doc_count']
                    else:
                        combined_values[display_name] = {
                            'key': display_name,
                            'doc_count': value_bucket['doc_count']
                        }
                value_buckets = list(combined_values.values())
            
            for value_bucket in value_buckets:
                value_name = value_bucket['key']
                if value_field == 'agent_template_id':
                    value_template_info = agent_template_mapping.get(value_name)
                    if value_template_info:
                        value_name = value_template_info['agent_name']
                if value_name == "unknown" or not value_name:
                    continue
    
                value_count = value_bucket['doc_count']
                value_percentage = (value_count / total_count) if total_count > 0 else 0
                
                # Build on_click data
                on_click = self._get_on_click_data(filter_params=filter_params, field_name=value_field, value=value_name)
                
                # Add agent template information to on_click if agent template filters are present
                if hasattr(filter_params, 'agent_template_ids') and filter_params.agent_template_ids:
                    # Get agent template mapping for on_click data
                    agent_template_mapping_for_onclick = self._get_agent_template_mapping(org_id, filter_params.agent_template_ids)
                    if agent_template_mapping_for_onclick:
                        # Add all agent templates to on_click data
                        agent_info = []
                        for template_id, template_info in agent_template_mapping_for_onclick.items():
                            agent_info.append({
                                'agent_name': template_info['agent_name'],
                                'agent_id': template_info['agent_id']
                            })
                        on_click['agents'] = agent_info
                
                # For agent_id, add template ID to on_click
                if value_field == 'agent_id':
                    # Find the template ID for this agent name
                    template_id = None
                    for agent_id, template_info in agent_mapping.items():
                        if template_info['agent_name'] == value_name:
                            template_id = template_info['agent_id']
                            break
                    if template_id:
                        on_click['agents'] = [{
                            'agent_name': value_name,
                            'agent_id': template_id
                        }]
    
                # For agent_template_id, add template ID to on_click
                if value_field == 'agent_template_id':
                    value_template_info = agent_template_mapping.get(value_bucket['key'])
                    if value_template_info:
                        on_click['agents'] = [{
                            'agent_name': value_template_info['agent_name'],
                            'agent_id': value_template_info['agent_id']
                        }]
                
                # Add any additional filter fields to on_click
                for i in range(1, len(filter_fields)):
                    additional_field = filter_fields[i]
                    chart_filter = chart_filters[i]
                    if chart_filter.values:
                        if additional_field == 'session_analysis.tags':
                            on_click['tags'] = chart_filter.values
                        elif additional_field == 'session_analysis.sentiment':
                            on_click['sentiments'] = chart_filter.values
                        elif additional_field == 'status':
                            on_click['status'] = chart_filter.values
                        elif additional_field == 'agent_id':
                            on_click['agents'] = chart_filter.values
                        elif additional_field == 'ticket_type':
                            on_click['ticket_types'] = chart_filter.values
                        elif additional_field == 'reason':
                            on_click['reasons'] = chart_filter.values
                        elif additional_field == 'api_metrics.name':
                            on_click['api_names'] = chart_filter.values
                        elif additional_field == 'api_metrics.status':
                            on_click['api_statuses'] = chart_filter.values
                        elif additional_field == 'repeat_session':
                            on_click['repeat_sessions'] = chart_filter.values
                        elif additional_field == 'call_medium':
                            on_click['call_mediums'] = chart_filter.values
                        elif additional_field == 'session_analysis.resolution_status':
                            on_click['resolution_statuses'] = chart_filter.values
                        elif additional_field == 'intent':
                            on_click['intents'] = chart_filter.values
                        elif additional_field == 'language':
                            on_click['languages'] = chart_filter.values
                
                # Create the value point
                value_point = {
                    'label': str(value_name).title(),
                    'value': value_count,
                    'value_percentage': round(value_percentage * 100, 1),
                    'on_click': on_click,
                    'color': None
                }
    
                # Create parent point with the value in its data array
                parent_point = {
                    'label': str(value_name).title(),
                    'value': value_count,
                    'value_percentage': round(value_percentage * 100, 1),
                    'on_click': None,
                    'data': [value_point]
                }
                chart_data.append(parent_point)
        
        # Sort chart data by value in descending order
        chart_data.sort(key=lambda x: x['value'], reverse=True)
        
        # Get metrics based on chart.metric_types
        metrics = self._get_chart_metrics(chart, org_id, filter_params, None, team_id=team_id)
    
        # Create formatted response using the helper
        return self._build_chart_response(
            chart=chart,
            chart_data=chart_data,
            metrics=metrics
        )
