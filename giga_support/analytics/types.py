from enum import StrEnum, Enum
from typing import List, Optional, Union, Dict, Any
from pydantic import BaseModel, Field
from services.types import TicketMedium, SubintentLevels
from shared.utils.time_utils import get_current_timestamp_ms
from services.types import TimeRange, THREE_MONTHS_IN_MS, AgentNameOption, DurationRange
from constants import DEFAULT_TIMEZONE

class Status(StrEnum):
    PENDING = 'pending'
    PROCESSING = 'processing'
    CLOSED = 'closed'
    TRANSFERRED = 'transferred'
    UNREACHABLE = 'unreachable'
    VOICEMAIL = 'voicemail'

class ResolutionStatusConversionMode(Enum):
    """
    Enum to define different conversion modes for resolution status values.
    
    CHARTS: Converts NULL_OR_MISSING, NOT_APPLICABLE, and UNKNOWN to RESOLVED (current behavior)
    TICKETS: Converts NULL_OR_MISSING, NOT_APPLICABLE, and UNKNOWN to NOT_APPLICABLE
    """
    CHARTS = "charts"
    TICKETS = "tickets"

class NumberRangeOperator(str, Enum):
    """
    Operators for number range queries in Elasticsearch.
    
    Used for parsing number filter values into Elasticsearch range query format.
    This enum is separate from FilterOperator to avoid dependency on deprecated filter_expression models.
    """
    GTE = "gte"      # Greater than or equal
    LTE = "lte"      # Less than or equal
    EQUALS = "eq"    # Equal (converts to both gte and lte)

class YAxisType(StrEnum):
    COUNT = "count"
    DURATION = "duration"
    PERCENTAGE = "percentage"

class TableDistributionType(StrEnum):
    AGENTS = "agents"
    TAGS = "tags"
    TICKET_TYPES = "ticket_types"

class InsightTimePeriod(StrEnum):
    TODAY = "today"
    YESTERDAY = "yesterday"
    LAST_WEEK = "last_week"
    LAST_MONTH = "last_month"

class InsightClusterConfig(BaseModel):
    """Configuration for clustering insights"""
    enabled: bool = Field(default=True, description="Whether clustering is enabled")

class DashboardChartType(str, Enum):
    TOTAL = "total"
    PERCENTAGE = "percentage"
    AVERAGE = "average"
    PERCENTILE = "percentile"
    P50 = "p50"
    P90 = "p90"
    P95 = "p95"
    COLUMN = "column"
    BAR = "bar"
    PIE = "pie"
    LINE = "line"
    DISTRIBUTION_TABLE = "distribution_table"
    SYSTEM_HEALTH = "system_health"
    INSIGHTS = "insights"

class DashboardViewChartPositionResponse(BaseModel):
    """Position configuration for a chart"""
    xPos: int = Field(..., description="X position of the chart")
    yPos: int = Field(..., description="Y position of the chart")
    xSpan: int = Field(..., description="Width of the chart in grid units")
    ySpan: int = Field(..., description="Height of the chart in grid units")

class DashboardViewChartOnClickResponse(BaseModel):
    """Click event configuration"""
    status: Optional[str] = Field(None, description="Status filter to apply on click")
    timestamp: Optional[str] = Field(None, description="Timestamp to filter by on click")
    tag: Optional[str] = Field(None, description="Tag to filter by on click")
    sentiment: Optional[str] = Field(None, description="Sentiment to filter by on click")
    agent_name: Optional[str] = Field(None, description="Agent name to filter by on click")

class DashboardViewChartMetricDataResponse(BaseModel):
    """Data for a metric chart"""
    label: str = Field(..., description="Label for the metric")
    value: float = Field(..., description="Current value")
    previous_value: float = Field(..., description="Previous value for comparison")
    value_percentage: Optional[float] = Field(None, description="Current value as percentage")
    previous_value_percentage: Optional[float] = Field(None, description="Previous value as percentage")
    unit: str = Field(..., description="Unit of measurement (# or %)")
    trend: str = Field(..., description="Trend direction (up or down)")
    on_click: Optional[DashboardViewChartOnClickResponse] = Field(None, description="Click event configuration")

class DashboardViewChartDataPointResponse(BaseModel):
    """Single data point in a chart"""
    label: str = Field(..., description="Label for the data point")
    value: float = Field(..., description="Value for the data point")
    value_percentage: Optional[float] = Field(None, description="Value as percentage")
    color: Optional[str] = Field(None, description="Color for the data point")
    on_click: Optional[DashboardViewChartOnClickResponse] = Field(None, description="Click event configuration")
    data: Optional[List['DashboardViewChartDataPointResponse']] = Field(None, description="Nested data points")

class DashboardViewChartMetricResponse(BaseModel):
    """Metric associated with a chart"""
    label: str = Field(..., description="Label for the metric")
    value: float = Field(..., description="Current value")
    previous_value: float = Field(..., description="Previous value")
    change: str = Field(..., description="Percentage change")
    trend: str = Field(..., description="Trend direction")
    color: str = Field(..., description="Color for the metric")
    unit: str = Field(..., description="Unit of measurement")

class DashboardViewChartSeriesResponse(BaseModel):
    """Series of data in a chart"""
    name: str = Field(..., description="Name of the series")
    data: List[DashboardViewChartDataPointResponse] = Field(..., description="Data points in the series")
    on_click: Optional[DashboardViewChartOnClickResponse] = Field(None, description="Click event configuration")

class DashboardViewChartResponse(BaseModel):
    """Single chart in a dashboard view"""
    id: str = Field(..., description="Unique identifier for the chart")
    title: str = Field(..., description="Title of the chart")
    type: DashboardChartType = Field(..., description="Type of chart")
    y_axis: YAxisType = Field(..., description="Type of y-axis (count, duration, or percentage)")
    position: DashboardViewChartPositionResponse = Field(..., description="Position of the chart")
    is_show_legend: Optional[bool] = Field(None, description="Whether to show the legend")
    chart_data: Union[List[DashboardViewChartSeriesResponse], List[DashboardViewChartDataPointResponse]] = Field(..., description="Chart data")
    prior_period_chart_data: Optional[Union[List[DashboardViewChartSeriesResponse], List[DashboardViewChartDataPointResponse]]] = Field(..., description="Prior chart data")

class DashboardViewResponse(BaseModel):
    """Complete dashboard view response"""
    id: str = Field(..., description="Unique identifier for the view")
    name: str = Field(..., description="Name of the view")
    updated_at: int = Field(..., description="Last update timestamp")
    charts: List[DashboardViewChartResponse] = Field(..., description="List of charts in the view")

class MetricType(str, Enum):
    """Valid metric types for dashboard charts"""
    TOTAL = "total"
    AVERAGE = "average"
    PERCENTAGE = "percentage"
    RATE = "rate"
    DURATION = "duration"
    TRANSFERRED = "transferred"
    TRANSFER_RATE = "transfer_rate"
    RESOLVED = "resolved"
    RESOLUTION_RATE = "resolution_rate"
    DWR_RESOLUTION_RATE = "dwr_resolution_rate"  # % of YES responses
    DWR_UNRESOLVED_RATE = "dwr_unresolved_rate"  # % of NO responses
    DWR_UNCLEAR_RATE = "dwr_unclear_rate"  # % of UNCLEAR responses
    DWR_COVERAGE = "dwr_coverage"  # % of calls with DWR data

class FilterField(str, Enum):
    """Valid fields that can be filtered"""
    CREATED_AT = "created_at"
    STATUS = "status"
    AGENT_TEMPLATE = "agent_template"
    AGENT = "agent"
    AGENT_ID = "agent_id"
    TAG = "tag"
    TICKET_TYPE = "ticket_type"
    SENTIMENT = "sentiment"
    DURATION_SECONDS = "duration_seconds"
    AVERAGE_LATENCY = "average_latency"
    P95_LATENCY = "p95_latency"
    REASON = "reason"
    GROUP = "group"
    HEALTH_STATUS = "health_status"
    API_NAME = "api_name"
    API_STATUS = "api_status"
    API_DURATION_BUCKETS = "api_duration_buckets"
    REPEAT_SESSION = "repeat_session"
    CALL_MEDIUM = "call_medium"
    RESOLUTION_STATUS = "resolution_status"
    INTENT = "intent"
    IS_AMAZON_CONNECT = "is_amazon_connect"
    LANGUAGE = "language"
    SMS_SUCCESS = "sms_success"
    DWR_RESULT = "dwr_result"
    DWR_CAPTURE_METHOD = "dwr_capture_method"
    DWR_EXISTS = "dwr_exists"
    DWR_QUESTION_ASKED = "dwr_question_asked"  # dwr.question_asked
    HALLUCINATION_SEVERITY = "hallucination_severity"
    HALLUCINATION_TYPE = "hallucination_type"
    HIGH_LATENCY = "high_latency"  # Filter by high latency (llm_ttft + tts_ttfb > 2s)
    # Percentile chart primary fields (explicit configuration)
    API_DURATION_MS = "api_duration_ms"  # For P50/P90/P95 of API latency
    CALL_DURATION_PERCENTILE = "call_duration_percentile"  # For P50/P90/P95 of call duration

class TicketsTableViewFilterField(str, Enum):
    """Valid fields that can be filtered in ticket table views"""
    AGENTS = "agents"
    STATUS = "status"
    RESOLUTION_STATUSES = "resolution_statuses"
    REASONS = "reasons"
    INTENTS = "intents"
    GROUPS = "groups"
    TO_NUMBERS = "to_numbers"
    TAGS = "tags"
    ENVIRONMENTS = "environments"
    SENTIMENTS = "sentiments"
    HALLUCINATION_SEVERITY = "hallucination_severity"
    # Latency fields using underscore notation to match TicketFilter
    E2E_AVG_LATENCY = "call_quality_metrics_e2e_avg_e2e"
    E2E_P95_LATENCY = "call_quality_metrics_e2e_p95_e2e"
    LLM_AVG_TTFT = "call_quality_metrics_llm_avg_ttft"
    LLM_P95_TTFT = "call_quality_metrics_llm_p95_ttft"


class DashboardViewChart(BaseModel):
    """Single chart configuration"""
    id: str = Field(..., description="Unique identifier for the chart")
    title: str = Field(..., description="Title of the chart")
    chart_type: DashboardChartType = Field(..., description="Type of chart")
    position: DashboardViewChartPositionResponse = Field(..., description="Position of the chart")
    is_show_legend: Optional[bool] = Field(None, description="Whether to show the legend")
    is_show_prior_period: Optional[bool] = Field(None, description="Whether to show the prior period")
    filters: List[FilterField] = Field(default_factory=list, description="List of filters")
    metric_types: Optional[List[MetricType]] = Field(default_factory=list, description="List of metric types")

class DashboardView(BaseModel):
    """Data for a dashboard view"""
    id: str = Field(..., description="Unique identifier for the view")
    name: str = Field(..., description="Name of the view")
    org_id: str = Field(..., description="Organization ID")
    ticket_medium: TicketMedium = Field(..., description="Ticket medium")
    user_id: Optional[str] = Field(None, description="User ID if not public")
    is_public: bool = Field(..., description="Whether the view is public")
    team_id: Optional[str] = Field(None, description="Owning team ID")
    charts: List[DashboardViewChart] = Field(..., description="List of charts in the view")

class ChartFilter(BaseModel):
    """
    Filters used to get tickets from elastic
    """
    ticket_medium: TicketMedium = TicketMedium.CHAT
    ticket_types: Optional[List[str]] = None
    time_range: Optional[TimeRange] = TimeRange(
        start_time=get_current_timestamp_ms() - THREE_MONTHS_IN_MS, # 3 months ago
        end_time=get_current_timestamp_ms(), # Now
        timezone=DEFAULT_TIMEZONE
    )
    agent_template_ids: Optional[List[str]] = []
    agent_ids: Optional[List[str]] = []
    agents: Optional[List[AgentNameOption]] = []
    status: Optional[List[str]] = []
    versions: Optional[list[Optional[int]]] = []
    reasons: Optional[List[str]] = []
    api_names: Optional[List[str]] = []
    api_statuses: Optional[List[str]] = []
    resolution_statuses: Optional[List[str]] = []
    sentiments: Optional[List[str]] = []
    amazon_connects: Optional[List[str]] = []
    experiment_ids: Optional[List[str]] = []
    agent_versions: Optional[List[Optional[int]]] = []
    tags: Optional[List[str]] = []
    intents: Optional[List[str]] = []
    sub_intents: Optional[List[str]] = []
    # Forward-compatibility with new ES fields; UI can keep using sub_intents
    subintent_levels: Optional[SubintentLevels] = None
    to_numbers: Optional[List[str]] = []
    groups: Optional[List[str]] = []
    duration_range: Optional[DurationRange] = None
    hallucination_severity: List[str] = []
    languages: Optional[List[str]] = []
    sms_success: Optional[List[str]] = []
    # Custom fields: key = custom_field_id, value = selected values
    # Values are typed based on field_type: bool for BOOLEAN, float for NUMBER, str for STRING/SELECTOR
    # For NUMBER fields, also accepts NumberRange dict format: {"gte": 10, "lte": 100} (preferred)
    # Backend accepts both typed values and strings (for backwards compatibility)
    custom_fields: Optional[Dict[str, List[Union[bool, float, str, Dict[str, Optional[float]]]]]] = None

class ChartFieldConfig(BaseModel):
    """Configuration for a chart field"""
    is_show_prior_period_toggle: bool = Field(..., description="Whether to show prior period toggle")
    is_show_legend_toggle: bool = Field(..., description="Whether to show legend toggle")
    metric_types: Optional[List[MetricType]] = Field(default_factory=list, description="Supported metric types")
    primary_field: Optional[Dict[str, List[str]]] = Field(..., description="Primary field configuration")
    secondary_field: Optional[Dict[str, Union[Dict[str, List[str]], Dict[str, Dict[str, List[str]]]]]] = Field(..., description="Secondary field configuration")
    chart_filters: Optional[Dict[str, List[str]]] = Field(default_factory=dict, description="Chart filters")

class ChartFieldsAndDataResponse(BaseModel):
    """Response for available chart fields and data"""
    chart_types: List[str] = Field(..., description="Available chart types")
    graph_types: List[str] = Field(..., description="Available graph types")
    stat_types: List[str] = Field(..., description="Available stat types")
    percentiles: List[str] = Field(..., description="Available percentiles")
    bar: ChartFieldConfig = Field(..., description="Bar chart configuration")
    column: ChartFieldConfig = Field(..., description="Column chart configuration")
    pie: ChartFieldConfig = Field(..., description="Pie chart configuration")
    line: ChartFieldConfig = Field(..., description="Line chart configuration")
    distribution_table: ChartFieldConfig = Field(..., description="Distribution table configuration")
    total: ChartFieldConfig = Field(..., description="Total stat configuration")
    percentage: ChartFieldConfig = Field(..., description="Percentage stat configuration")
    average: ChartFieldConfig = Field(..., description="Average stat configuration")
    percentile: ChartFieldConfig = Field(..., description="Percentile stat configuration")
    system_health: ChartFieldConfig = Field(..., description="System health stat configuration")
    insights: ChartFieldConfig = Field(..., description="Insights chart configuration")
