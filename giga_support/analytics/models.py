import uuid
from django.db import models
from django.contrib.postgres.fields import ArrayField
from services.types import TicketMedium, RunPeriod
from pydantic import BaseModel
from .types import DashboardChartType, FilterField, MetricType, TicketsTableViewFilterField
from .defaults import get_default_cluster_config
from django.core.exceptions import ValidationError
from enum import StrEnum
from typing import Optional
from agents.models import AgentTemplate


def get_improvement_run_id():
    return f"imprun_{uuid.uuid4()}"

def get_improvement_item_id():
    return f"impitem_{uuid.uuid4()}"

def get_dashboard_chart_id():
    return f"chart_{uuid.uuid4()}"

def get_dashboard_view_id():
    return f"view_{uuid.uuid4()}"

def get_tickets_table_view_id():
    return f"tickets_table_view_{uuid.uuid4()}"

def get_insight_id():
    return f"insight_{uuid.uuid4()}"

def get_insight_run_id():
    return f"insight_run_{uuid.uuid4()}"

def get_insight_run_item_id():
    return f"insight_run_item_{uuid.uuid4()}"

def get_ticket_set_id():
    return f"ticket_set_{uuid.uuid4()}"

def get_billing_sku_id():
    return f"sku_{uuid.uuid4()}"

def validate_metric_types(value):
    try:
        # Ensure value is a list
        if not isinstance(value, list):
            raise ValidationError("Metric types must be a list")
        
        # Validate each metric type is a valid enum value
        valid_types = set(t.value for t in MetricType)
        for metric_type in value:
            if metric_type not in valid_types:
                raise ValidationError(f"Invalid metric type: {metric_type}")
    except Exception as e:
        raise ValidationError(f"Invalid metric type: {str(e)}")

def validate_filters(value):
    try:
        # Ensure value is a list
        if not isinstance(value, list):
            raise ValidationError("Filters must be a list")
        
        # Validate each filter is a valid enum value
        valid_fields = set(f.value for f in FilterField)
        for filter_field in value:
            if filter_field not in valid_fields:
                raise ValidationError(f"Invalid filter field: {filter_field}")
    except Exception as e:
        raise ValidationError(f"Invalid filter: {str(e)}")

def validate_chart_filters(value):
    try:
        if not isinstance(value, list):
            raise ValidationError("Chart filters must be a list")
        
        valid_fields = set(f.value for f in FilterField)
        for filter_config in value:
            if not isinstance(filter_config, dict):
                raise ValidationError("Each filter config must be a dictionary")
            
            if 'field' not in filter_config:
                raise ValidationError("Filter config must contain 'field'")
            
            if filter_config['field'] not in valid_fields:
                raise ValidationError(f"Invalid filter field: {filter_config['field']}")
            
            # Validate values if provided
            if 'values' in filter_config:
                if not isinstance(filter_config['values'], list):
                    raise ValidationError("Filter values must be a list")
    except Exception as e:
        raise ValidationError(f"Invalid chart filter: {str(e)}")

def validate_filter_values(value):
    """Validate filter values - only applies agent validation when needed."""
    if not value:
        return  # Allow empty/null values

    if not isinstance(value, list):
        raise ValidationError("Filter values must be a list")


# Create your models here.
class Ticket(models.Model):
    org_id = models.CharField(max_length=100) #currently only org_id will change to projects later on
    link = models.URLField()
    resolution_type = models.CharField(max_length=100) #one of disposed or transferred or agent_stopped
    metadata = models.JSONField()

 

#talk to stats profile per user in a specific org 
class TalkToStatsProfile(models.Model):
    org_id = models.CharField(max_length=100)
    user_id = models.CharField(max_length=100)
    rules = models.TextField() #rules for the talk to stats agent

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('org_id', 'user_id')
    
class ChartFilter(models.Model):
    """Model for storing filter configurations for charts"""
    field = models.CharField(max_length=50, choices=[(f.value, f.value) for f in FilterField])
    values = ArrayField(models.CharField(max_length=100), blank=True, null=True)
    chart = models.ForeignKey('DashboardChart', on_delete=models.CASCADE, related_name='chart_filters')

    def __str__(self):
        values_str = f" ({', '.join(self.values)})" if self.values else ""
        return f"{self.field}{values_str}"

class TicketsTableFilter(models.Model):
    """Model for storing filter configurations for tickets table views"""
    field = models.CharField(max_length=50, choices=[(f.value, f.value) for f in TicketsTableViewFilterField])
    values = models.JSONField(blank=True, null=True, validators=[validate_filter_values])
    table_view = models.ForeignKey('TicketsTableView', on_delete=models.CASCADE, related_name='table_filters')

    def clean(self):
        """Custom validation for the entire model."""
        super().clean()
        
        # Validate values based on field type
        if self.values:
            if self.field == 'agents':
                # Validate agent objects
                for agent_value in self.values:
                    if not isinstance(agent_value, dict):
                        raise ValidationError("Agent values must be objects with agent_id and agent_name")
                    
                    if not all(key in agent_value for key in ['agent_id', 'agent_name']):
                        raise ValidationError("Agent objects must contain both agent_id and agent_name")
                    
                    # Validate that agent_id actually exists in the database
                    agent_id = agent_value.get('agent_id')
                    if agent_id:
                        try:
                            AgentTemplate.objects.get(id=agent_id)
                        except AgentTemplate.DoesNotExist:
                            raise ValidationError(f"Agent template with ID '{agent_id}' does not exist in the database")
            else:
                # All other fields expect string values
                if not all(isinstance(v, str) for v in self.values):
                    raise ValidationError(f"Filter values for {self.field} must be strings")

    def __str__(self):
        if self.values:
            if self.field == 'agents':
                # For agents, show agent names
                agent_names = [agent.get('agent_name', 'Unknown') for agent in self.values if isinstance(agent, dict)]
                values_str = f": {', '.join(agent_names)}" if agent_names else ""
            else:
                # For other fields, show the string values
                values_str = f": {', '.join(self.values)}" if isinstance(self.values, list) else ""
        else:
            values_str = ""
        return f"{self.field}{values_str}"


class DashboardChart(models.Model):
    """Model for dashboard charts"""
    id = models.CharField(max_length=100, primary_key=True, default=get_dashboard_chart_id, editable=False)
    title = models.CharField(max_length=255)
    chart_type = models.CharField(max_length=50, choices=[(t.value, t.value) for t in DashboardChartType])
    metric_types = models.JSONField(null=True, blank=True, validators=[validate_metric_types])
    position_x = models.IntegerField()
    position_y = models.IntegerField()
    width = models.IntegerField()
    height = models.IntegerField()
    is_show_legend = models.BooleanField(default=True)
    is_show_prior_period = models.BooleanField(default=False)
    view = models.ForeignKey('DashboardView', on_delete=models.CASCADE, related_name='charts')
    optional = models.JSONField(null=True, blank=True, default=dict) # Generic optional field for chart-specific configuration
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.title} ({self.chart_type})"

    @property
    def filter_config(self):
        """Returns the filter configuration from the ChartFilter model"""
        return [
            {
                'field': chart_filter.field,
                'values': chart_filter.values or []
            }
            for chart_filter in self.chart_filters.all()
        ]

class DashboardView(models.Model):
    """Model for dashboard views"""
    id = models.CharField(max_length=100, primary_key=True, default=get_dashboard_view_id, editable=False)
    name = models.CharField(max_length=255)
    org_id = models.CharField(max_length=100)
    ticket_medium = models.CharField(max_length=50, choices=[(m.value, m.value) for m in TicketMedium])
    user_id = models.CharField(max_length=100, null=True, blank=True)
    is_public = models.BooleanField(default=True)
    # Team scoping (nullable for backfill; migration will set non-null later)
    team = models.ForeignKey(
        'accounts.Team',
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='dashboard_views'
    )
    # Default chart filters that apply to all charts in this view
    chart_filters = models.JSONField(null=True, blank=True, default=list)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} ({self.ticket_medium})"

class TicketsTableView(models.Model):
    """Model for tickets table views"""
    id = models.CharField(max_length=100, primary_key=True, default=get_tickets_table_view_id, editable=False)
    name = models.CharField(max_length=255)
    org_id = models.CharField(max_length=100)
    ticket_medium = models.CharField(max_length=50, choices=[(m.value, m.value) for m in TicketMedium])
    columns = ArrayField(base_field=models.CharField(max_length=50), default=list, blank=True)
    primary_columns = ArrayField(base_field=models.CharField(max_length=50), default=list, blank=True)
    user_id = models.CharField(max_length=100, null=True, blank=True)
    is_public = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} ({self.ticket_medium})"

    @property
    def filter_config(self):
        """Returns the filter configuration from the TicketsTableFilter model"""
        return [
            {
                'field': table_filter.field,
                'values': table_filter.values or []
            }
            for table_filter in self.table_filters.all()
        ]


class TicketSet(models.Model):
    """Static collection of tickets for review and collaboration"""
    id = models.CharField(max_length=100, primary_key=True, default=get_ticket_set_id, editable=False)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    org_id = models.CharField(max_length=100)
    team = models.ForeignKey('accounts.Team', null=True, blank=True, on_delete=models.PROTECT, related_name='ticket_sets')
    ticket_medium = models.CharField(max_length=50, choices=[(m.value, m.value) for m in TicketMedium])
    created_by = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['org_id', 'ticket_medium'], name='idx_ticketset_org_medium'),
            models.Index(fields=['team']),
            models.Index(fields=['created_at']),
        ]
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name} ({self.ticket_medium}) - {self.items.count()} tickets"


class TicketItem(models.Model):
    """Individual ticket item within a TicketSet"""
    ticket_set = models.ForeignKey(TicketSet, on_delete=models.CASCADE, related_name='items')
    ticket_id = models.CharField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=['ticket_set', 'ticket_id'], name='idx_ticketitem_set_ticket'),
        ]
        # Prevent duplicate ticket_ids in the same set
        constraints = [
            models.UniqueConstraint(fields=['ticket_set', 'ticket_id'], name='unique_ticket_in_set')
        ]

    def __str__(self):
        return f"{self.ticket_set.name} - {self.ticket_id}"

## ------- INSIGHTS MODELS ------- ##

class InsightTicketStatistics(BaseModel):
    """Statistics about tickets"""
    total_examined: int
    tickets_with_signal: int
    percentage_with_signal: float

# Insight types enumeration
class InsightType(StrEnum):
    """Static insights are ones that filter the tickets based on some elastic filter 
    Dynamic insights are where we filter tickets using an LLM filter (similar to signals)
    """
    STATIC = "static"
    DYNAMIC = "dynamic"

class InsightFilterConfig(BaseModel):
    """Filter config for static insights"""
    type: InsightType
    elastic_filter: Optional[dict] = None
    llm_based_filter: Optional[str] = None # Filter by using a small model on all the tickets

class InsightItemCategory(StrEnum):
    """High-level classification of what type of change is needed to resolve the issue uncovered by the cluster."""

    POLICY_MODIFICATION = "policy_modification"
    KNOWLEDGE_GAP = "knowledge_gap"
    OTHER = "other"

class ImprovementDirection(StrEnum):
    """Direction of improvement - whether an increase in the metric is positive or negative"""
    INCREASE = "increase"  # (e.g., resolution rate, customer satisfaction)
    DECREASE = "decrease"  # (e.g., transfer rate, abandonment rate)

class Insight(models.Model):
    # Whatever dimension the customer wants to cluster in 
    # e.g. resolution rate, improve bookings, policy errors people are having, etc.
    id = models.CharField(max_length=100, primary_key=True, default=get_insight_id, editable=False)

    org_id = models.CharField(max_length=100)
    # Team scoping (nullable for backfill; will be populated via migration)
    team = models.ForeignKey(
        'accounts.Team',
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='insights'
    )
    name = models.CharField(max_length=255)
    description = models.TextField()

    # Analyst objective – what the user wants to learn from this Insight
    objective = models.TextField(null=True, blank=True, default="")
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # extra params for static vs dynamic
    ticket_filter_config = models.JSONField(default=dict)
    ticket_medium = models.CharField(max_length = 50, choices = [(medium.value, medium.value) for medium in TicketMedium])
    sample_size = models.IntegerField(default = 3000) # max number of tickets to potentially run the insight on 

    # Agent template filter - separate from elastic filter for cleaner separation
    agent_template_id = models.CharField(max_length=100, null=True, blank=True)

    # whether we need to cluster or not 
    cluster_config = models.JSONField(default=get_default_cluster_config)

    # scheduling stuff 
    is_active = models.BooleanField(default = True)
    run_period = models.CharField(max_length=20, choices=[(period.value, period.value) for period in RunPeriod], default=RunPeriod.DAILY.value)

    # summarization prompt to create accurate summaries for the insight 
    summarization_prompt = models.TextField() # no default, should be provided upon creation

    # direction of improvement - whether increase is positive or negative for this insight's metric
    improvement_direction = models.CharField(
        max_length=20,
        choices=[(d.value, d.value) for d in ImprovementDirection],
        default=ImprovementDirection.DECREASE.value,
        help_text="Whether an increase in this insight's metric represents a positive or negative outcome"
    )

    # extra consideration for amazon connect orgs 
    @property
    def is_amazon_connect(self):
        """Return True if this insight's organisation uses Amazon Connect (per OrgConfig)."""
        # Import locally to avoid potential circular-import issues
        from accounts.models import OrgConfig  # pylint: disable=import-outside-toplevel

        try:
            org_config = OrgConfig.objects.get(org_id=self.org_id)
            return getattr(org_config, "is_amazon_connect", False)
        except OrgConfig.DoesNotExist:
            # Default to False when no config is found
            return False

class InsightRun(models.Model):
    id = models.CharField(max_length=100, primary_key=True, default=get_insight_run_id, editable=False)
    insight = models.ForeignKey(Insight, on_delete=models.CASCADE, related_name='runs')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    ticket_statistics = models.JSONField(default=dict)
    # Tickets that were part of the run but did not form a qualifying cluster
    noise_ticket_ids = ArrayField(models.TextField(), blank=True, null=True)

class InsightRunItem(models.Model):
    id = models.CharField(max_length=100, primary_key=True, default=get_insight_run_item_id, editable=False)
    insight_run = models.ForeignKey(InsightRun, on_delete=models.CASCADE, related_name='items')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # extra attirbutes for each item, depends on what the insight is 
    title = models.TextField()
    description = models.TextField()
    ticket_ids = ArrayField(models.TextField(), blank=True, null=True)
    action_items = ArrayField(models.TextField(), blank=True, null=True)

    # this might not make sense for some kind of insights 
    expected_improvement = models.FloatField() # in percentage

    # lightweight root-cause classification for the issue
    category = models.CharField(
        max_length=50,
        choices=[(c.value, c.value) for c in InsightItemCategory],
        default=InsightItemCategory.OTHER.value,
    )

    # direction of improvement - whether increase is positive or negative
    improvement_direction = models.CharField(
        max_length=20,
        choices=[(d.value, d.value) for d in ImprovementDirection],
        default=ImprovementDirection.DECREASE.value,
        help_text="Whether an increase in the metric represents a positive or negative outcome"
    )


## ------- BILLING MODELS ------- ##

def default_query_spec():
    """Default empty query spec for BillingSKU"""
    return {}

class BillingSKU(models.Model):
    """
    Model for billing SKUs (Stock Keeping Units).
    Each SKU represents a billable item with its query specification for usage calculation.
    """
    id = models.CharField(max_length=100, primary_key=True, default=get_billing_sku_id, editable=False)

    # SKU identification
    sku_code = models.CharField(
        max_length=100,
        db_index=True,
        help_text="Unique identifier for the SKU (e.g., voice_call, voice_minute, sms_outbound)"
    )
    name = models.CharField(
        max_length=255,
        help_text="Display name for the SKU"
    )

    # Organization scoping
    org_id = models.CharField(
        max_length=100,
        db_index=True,
        help_text="Organization ID for multi-tenant support"
    )

    # Ticket medium (determines which ES index to query)
    ticket_medium = models.CharField(
        max_length=50,
        choices=[(m.value, m.value) for m in TicketMedium],
        help_text="Ticket medium to determine which index to query"
    )

    # Unit information
    unit_name = models.CharField(
        max_length=50,
        help_text="Unit of measurement (e.g., calls, minutes, messages)"
    )

    # Pricing (nullable for card-only SKUs)
    price_usd_per_unit = models.DecimalField(
        max_digits=10,
        decimal_places=5,
        null=True,
        blank=True,
        help_text="Price per unit in USD. Null means this SKU appears in cards only, not in priced items table"
    )
    # Optional monthly minimum spend for this SKU (per org)
    min_monthly_commitment_usd = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Minimum monthly spend in USD for this SKU (if set)"
    )

    # Status
    active = models.BooleanField(
        default=True,
        help_text="Whether this SKU is active and should be used in billing calculations"
    )

    # Query configuration
    query_key = models.CharField(
        max_length=100,
        help_text="Hardened query key enum (e.g., voice_calls_count, voice_minutes_ceil_sum, sms_sent_count)"
    )
    query_spec = models.JSONField(
        default=default_query_spec,
        help_text="JSON specification for ES query details (medium, time_field, must clauses, aggregator, etc.)"
    )

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'billing_sku'
        unique_together = [['org_id', 'sku_code']]
        indexes = [
            models.Index(fields=['org_id']),
            models.Index(fields=['active']),
            models.Index(fields=['sku_code']),
        ]
        verbose_name = 'Billing SKU'
        verbose_name_plural = 'Billing SKUs'

    def __str__(self):
        price_str = f"${self.price_usd_per_unit}" if self.price_usd_per_unit else "No price"
        return f"{self.name} ({price_str}/{self.unit_name})"
