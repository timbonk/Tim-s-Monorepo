import copy
from datetime import timedelta

import pytz
from django.utils import timezone

from analytics.constants import SENSITIVE_AGENT_CONFIG_KEYS
from analytics.types import ResolutionStatusConversionMode, NumberRangeOperator
from constants import DEFAULT_TIMEZONE
from services.types import ResolutionStatus, TicketStatus
from custom_fields.types import CustomFieldType
from custom_fields.models import CustomFieldDefinition
from typing import Any, Dict, List, Optional

def clean_agent_config(agent_config: dict) -> dict:
    """
    Clean sensitive fields from agent config.
    
    Args:
        agent_config (dict): The agent config dictionary to clean
        
    Returns:
        dict: The cleaned agent config
    """
    if not isinstance(agent_config, dict):
        return agent_config
        
    # Create a copy to avoid modifying the original
    agent_config = copy.deepcopy(agent_config)
    
    # Process each sensitive key
    for sensitive_key in SENSITIVE_AGENT_CONFIG_KEYS:
        # Handle nested paths
        if '.' in sensitive_key:
            parts = sensitive_key.split('.')
            current = agent_config
            
            # Navigate through the nested structure
            for part in parts[:-1]:
                if not isinstance(current, dict) or part not in current:
                    break
                current = current[part]
            else:  # Only runs if loop completed without break
                # Remove the final key
                if isinstance(current, dict):
                    current.pop(parts[-1], None)
                elif isinstance(current, list):
                    for item in current:
                        if isinstance(item, dict):
                            item.pop(parts[-1], None)
        else:
            # Handle top-level keys
            agent_config.pop(sensitive_key, None)
            
            # Also check nested dictionaries for the key
            for key in list(agent_config.keys()):
                if isinstance(agent_config[key], dict):
                    agent_config[key].pop(sensitive_key, None)
                elif isinstance(agent_config[key], list):
                    for item in agent_config[key]:
                        if isinstance(item, dict):
                            item.pop(sensitive_key, None)
    
    return agent_config


def get_date_range_from_time_period(time_period, tz_str: str = DEFAULT_TIMEZONE):
    """
    Calculate the date range based on time period and user timezone.
    
    Args:
        time_period (str): One of 'today', 'yesterday', 'last_week', 'last_month'
        user_timezone_str (str): User's timezone string (e.g. 'America/New_York')
        
    Returns:
        tuple: (start_date_utc, end_date_utc) - UTC datetime objects for filtering
    """

    tz = pytz.timezone(tz_str)

    # Get current date in user's timezone
    now = timezone.now().astimezone(tz)
    
    # Calculate start and end dates based on time_period
    if time_period == 'today':
        # Start of today in user's timezone
        start_date = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end_date = now
        
    elif time_period == 'yesterday':
        # Start of yesterday in user's timezone
        start_date = (now - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        end_date = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(microseconds=1)
        
    elif time_period == 'last_week':
        # Start of 7 days ago in user's timezone
        start_date = (now - timedelta(days=7)).replace(hour=0, minute=0, second=0, microsecond=0)
        end_date = now
        
    elif time_period == 'last_month':
        # Start of 30 days ago in user's timezone
        start_date = (now - timedelta(days=30)).replace(hour=0, minute=0, second=0, microsecond=0)
        end_date = now
    else:
        # Default to today if time_period is not recognized
        start_date = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end_date = now
    
    # Convert back to UTC for database query
    start_date_utc = start_date.astimezone(pytz.UTC)
    end_date_utc = end_date.astimezone(pytz.UTC)
    
    return start_date_utc, end_date_utc

def convert_status_value(value: str) -> str:
    """
    Helper method to convert status values, specifically converting 'expired' and 'failed' to 'agent_ended'
    
    Args:
        value: The status value to convert
        
    Returns:
        str: The converted status value
    """
    if value == TicketStatus.FAILED:
        return TicketStatus.AGENT_ENDED
    if value == TicketStatus.EXPIRED:
        return TicketStatus.USER_ENDED
    return value

def convert_status_values(values: list) -> list:
    """
    Helper method to convert a list of status values
    
    Args:
        values: List of status values to convert
        
    Returns:
        list: List of converted status values
    """
    return [convert_status_value(value) for value in values]

def expand_status_values(values: list) -> list:
    """
    Helper method to expand status values array by adding 'user_ended' and 'failed' 
    when 'agent_ended' is present in the array.
    
    Args:
        values: List of status values to expand
        
    Returns:
        list: Expanded list of status values
    """
    expanded_values = values.copy()
    
    if TicketStatus.AGENT_ENDED in values:
        if TicketStatus.FAILED not in expanded_values:
            expanded_values.append(TicketStatus.FAILED)
    
    if TicketStatus.USER_ENDED in values:
        if TicketStatus.EXPIRED not in expanded_values:
            expanded_values.append(TicketStatus.EXPIRED)
            
    return expanded_values 

def convert_resolution_status_value(value: str, conversion_mode: ResolutionStatusConversionMode = ResolutionStatusConversionMode.CHARTS) -> str:
    """
    Helper method to convert resolution_status values based on the specified conversion mode.
    
    Args:
        value: The status value to convert
        conversion_mode: The conversion mode to use (CHARTS or TICKETS)
        
    Returns:
        str: The converted status value
    """
    if value in (ResolutionStatus.NULL_OR_MISSING, ResolutionStatus.NOT_APPLICABLE, ResolutionStatus.UNKNOWN):
        if conversion_mode == ResolutionStatusConversionMode.CHARTS:
            return ResolutionStatus.RESOLVED
        elif conversion_mode == ResolutionStatusConversionMode.TICKETS:
            return ResolutionStatus.NOT_APPLICABLE

    return value

def convert_resolution_status_values(values: list, conversion_mode: ResolutionStatusConversionMode = ResolutionStatusConversionMode.CHARTS) -> list:
    """
    Helper method to convert a list of resolution_status values
    
    Args:
        values: List of status values to convert
        conversion_mode: The conversion mode to use (CHARTS or TICKETS)
        
    Returns:
        list: List of converted status values
    """
    return [convert_resolution_status_value(value, conversion_mode) for value in values]

def expand_resolution_status_values(values: list, conversion_mode: ResolutionStatusConversionMode = ResolutionStatusConversionMode.CHARTS) -> list:
    """
    Helper method to expand resolution_status values array based on the specified conversion mode.
    
    CHARTS mode: When 'resolved' is present, adds 'NULL_OR_MISSING', 'NOT_APPLICABLE', and 'UNKNOWN'
    TICKETS mode: When 'not_applicable' is present, adds 'NULL_OR_MISSING', 'NOT_APPLICABLE', and 'UNKNOWN'
    
    Args:
        values: List of status values to expand
        conversion_mode: The conversion mode to use (CHARTS or TICKETS)
        
    Returns:
        list: Expanded list of status values
    """
    expanded_values = values.copy()
    
    if ResolutionStatus.RESOLVED in values:
        if conversion_mode == ResolutionStatusConversionMode.CHARTS:
            # For charts, expand resolved to include NULL_OR_MISSING, NOT_APPLICABLE, and UNKNOWN
            if ResolutionStatus.NULL_OR_MISSING not in expanded_values:
                expanded_values.append(ResolutionStatus.NULL_OR_MISSING)
            if ResolutionStatus.NOT_APPLICABLE not in expanded_values:
                expanded_values.append(ResolutionStatus.NOT_APPLICABLE)
            if ResolutionStatus.UNKNOWN not in expanded_values:
                expanded_values.append(ResolutionStatus.UNKNOWN)
    elif ResolutionStatus.NOT_APPLICABLE in values:
        if conversion_mode == ResolutionStatusConversionMode.TICKETS:
            # For tickets, expand resolved to include NULL_OR_MISSING, NOT_APPLICABLE, and UNKNOWN
            if ResolutionStatus.NULL_OR_MISSING not in expanded_values:
                expanded_values.append(ResolutionStatus.NULL_OR_MISSING)
            if ResolutionStatus.NOT_APPLICABLE not in expanded_values:
                expanded_values.append(ResolutionStatus.NOT_APPLICABLE)
            if ResolutionStatus.UNKNOWN not in expanded_values:
                expanded_values.append(ResolutionStatus.UNKNOWN)
            
    return expanded_values 

def get_language_code_prefix(language_name):
    """
    Convert language name to language code prefix for searching
    
    Args:
        language_name (str): Language name like 'spanish', 'english', etc.
        
    Returns:
        str: Language code prefix like 'es-', 'en-', etc.
    """
    language_code_map = {
        "english": ["en", "en-US", "en-GB", "en-IN", "en-ES"],
        "spanish": ["es", "es-419"],
        "french": ["fr"],
        "portuguese": ["pt-PT", "pt-BR"],
        "german": ["de"],
        "italian": ["it"],
        "chinese": ["zh"],
        "japanese": ["ja"],
        "korean": ["ko"],
        "arabic": ["ar"],
        "russian": ["ru"],
        "dutch": ["nl"],
        "hindi": ["hi"],
        "polish": ["pl"]
    }
    
    return language_code_map.get(language_name.lower(), [language_name])

# -----------------
# Custom Field (CF) helpers for ES queries and aggregations
# Centralized to avoid duplication across charts_service and tickets_service

def cf_normalize_booleans(values: List[Any]) -> List[bool]:
    """
    Normalize a list of heterogeneous values into booleans.

    Rules:
    - If the value is already a bool, keep it as-is (preferred - frontend sends typed values)
    - Otherwise convert the value to string, trim/lowercase and compare to "true"
      (anything else becomes False)

    This handles both typed values (from frontend) and string values (for backwards compatibility).

    Args:
        values: Mixed list of values (bool | str | number | None | ...)

    Returns:
        List[bool]: Normalized boolean list, preserving original order
    """
    return [v if isinstance(v, bool) else str(v).strip().lower() == "true" for v in values]

def cf_parse_number_selected(values: List[Any]) -> Optional[Dict[str, float]]:
    """
    Parse number filter values into Elasticsearch range query format.
    
    Supports multiple formats (in order of preference):
    1. NumberRange object: {"gte": 10, "lte": 100} (preferred - frontend sends structured objects)
    2. Typed numbers: [10.5, 100.0] -> {"gte": 10.5, "lte": 100.0}
    3. String format: "gte:10", "lte:100", "eq:50" (for backwards compatibility)
    4. Raw numbers: [10, 100] -> {"gte": 10, "lte": 100}
    5. Single number: [50] -> {"gte": 50, "lte": 50}
    
    Returns None if no valid numbers found.
    """
    gte = None
    lte = None
    raw_numbers: List[float] = []
    
    # Parse values - can be NumberRange objects, typed numbers, formatted strings, or raw numbers
    for v in values:
        # NumberRange object format (preferred - frontend sends structured objects)
        if isinstance(v, dict):
            if NumberRangeOperator.GTE.value in v:
                gte_val = v.get(NumberRangeOperator.GTE.value)
                if isinstance(gte_val, (int, float)):
                    gte = float(gte_val) if gte is None else max(gte, float(gte_val))
            if NumberRangeOperator.LTE.value in v:
                lte_val = v.get(NumberRangeOperator.LTE.value)
                if isinstance(lte_val, (int, float)):
                    lte = float(lte_val) if lte is None else min(lte, float(lte_val))
        # Already a number (preferred - frontend sends typed values)
        elif isinstance(v, (int, float)):
            raw_numbers.append(float(v))
        elif isinstance(v, str) and ":" in v:
            # Handle formatted strings like "gte:10", "lte:100" (backwards compatibility)
            try:
                op, sval = v.split(":", 1)
                fval = float(sval)
                op = op.strip().lower()
                if op == NumberRangeOperator.GTE.value:
                    gte = fval if gte is None else max(gte, fval)
                elif op == NumberRangeOperator.LTE.value:
                    lte = fval if lte is None else min(lte, fval)
                elif op == NumberRangeOperator.EQUALS.value:
                    gte = fval if gte is None else max(gte, fval)
                    lte = fval if lte is None else min(lte, fval)
            except Exception:
                pass
        else:
            # Try to parse as raw number (backwards compatibility)
            try:
                raw_numbers.append(float(v))
            except (ValueError, TypeError):
                pass
    
    # If we have raw numbers, use them to fill in missing bounds
    if raw_numbers:
        if len(raw_numbers) == 1:
            if gte is None and lte is None:
                # Single number with no operators - treat as exact match
                gte = raw_numbers[0]
                lte = raw_numbers[0]
            else:
                # Fill in missing bound
                if gte is None:
                    gte = raw_numbers[0]
                elif lte is None:
                    lte = raw_numbers[0]
        else:
            # Multiple numbers - use min/max as range
            if gte is None:
                gte = min(raw_numbers)
            if lte is None:
                lte = max(raw_numbers)
    
    # Return None if no valid range
    if gte is None and lte is None:
        return None
    
    # Build ES range query body
    body: Dict[str, float] = {}
    if gte is not None:
        body[NumberRangeOperator.GTE.value] = gte
    if lte is not None:
        body[NumberRangeOperator.LTE.value] = lte
    return body

def cf_get_terms_field(cf_type: object, use_keyword: bool = True) -> str:
    try:
        enum_type = cf_type if isinstance(cf_type, CustomFieldType) else CustomFieldType(cf_type)
    except Exception:
        enum_type = None
    if enum_type is not None and str(enum_type.value).lower() == "boolean":
        return "session_analysis.custom_fields.boolean_val"
    if enum_type is not None and str(enum_type.value).lower() == "number":
        return "session_analysis.custom_fields.number_val"
    return "session_analysis.custom_fields.string_val.keyword" if use_keyword else "session_analysis.custom_fields.string_val"


def cf_build_nested_stats_agg(
    cf_name: str,
    agg_key: str,
    *,
    filter_bucket_key: str = "only_cf",
) -> Dict:
    """
    Build nested stats aggregation for NUMBER type custom fields.
    Returns sum, avg, min, max, count for the numeric values.
    """
    return {
        "nested": {"path": "session_analysis.custom_fields"},
        "aggs": {
            filter_bucket_key: {
                "filter": {"term": {"session_analysis.custom_fields.name": cf_name}},
                "aggs": {
                    agg_key: {
                        "stats": {
                            "field": "session_analysis.custom_fields.number_val"
                        }
                    }
                },
            }
        },
    }

def cf_build_nested_terms_agg(
    cf_name: str,
    cf_type: object,
    agg_key: str,
    *,
    size: int = 100,
    min_doc_count: int = 1,
    use_keyword: bool = True,
    filter_bucket_key: str = "only_cf",
) -> Dict:
    return {
        "nested": {"path": "session_analysis.custom_fields"},
        "aggs": {
            filter_bucket_key: {
                "filter": {"term": {"session_analysis.custom_fields.name": cf_name}},
                "aggs": {
                    agg_key: {
                        "terms": {
                            "field": cf_get_terms_field(cf_type, use_keyword=use_keyword),
                            "size": size,
                            "min_doc_count": min_doc_count,
                        }
                    }
                },
            }
        },
    }

def cf_build_nested_filter(cf_def: CustomFieldDefinition, selected_values: List[Any]) -> Optional[Dict]:
    """
    Build Elasticsearch nested filter for custom field values.
    
    Args:
        cf_def: CustomFieldDefinition model instance
        selected_values: List of filter values from frontend
    
    Special values:
        - "__presence__": Filters for tickets where this custom field exists (populated by frontend)
    """
    if not selected_values:
        return None

    # Presence filter - checks if the custom field exists on the ticket
    # This is a special value sent by the frontend to filter for tickets that have this CF populated
    # This is used to filter for tickets that have this CF present in the session_analysis.custom_fields array
    if "__presence__" in selected_values:
        return {
            "nested": {
                "path": "session_analysis.custom_fields",
                "query": {
                    "bool": {
                        "must": [
                            {"term": {"session_analysis.custom_fields.name": getattr(cf_def, "name", None)}},
                            {"exists": {"field": "session_analysis.custom_fields.name"}},
                        ]
                    }
                },
            }
        }

    must: List[Dict] = [{"term": {"session_analysis.custom_fields.name": getattr(cf_def, "name", None)}}]
    cf_type_val = getattr(cf_def, "field_type", None)

    if CustomFieldType and cf_type_val == CustomFieldType.SELECTOR.value:
        must.append(
            {"terms": {cf_get_terms_field(cf_type_val, use_keyword=True): selected_values}}
        )
    elif CustomFieldType and cf_type_val == CustomFieldType.BOOLEAN.value:
        normalized = cf_normalize_booleans(selected_values)
        must.append({"terms": {"session_analysis.custom_fields.boolean_val": normalized}})
    elif CustomFieldType and cf_type_val == CustomFieldType.NUMBER.value:
        range_body = cf_parse_number_selected(selected_values)
        if not range_body:
            return None
        must.append({"range": {"session_analysis.custom_fields.number_val": range_body}})
    else:
        must.append({
            "match": {
                "session_analysis.custom_fields.string_val": {
                    "query": selected_values[0],
                    "operator": "and",
                }
            }
        })

    return {"nested": {"path": "session_analysis.custom_fields", "query": {"bool": {"must": must}}}}
