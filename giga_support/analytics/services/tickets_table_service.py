from analytics.models import TicketsTableView, TicketsTableFilter
from services.types import TicketMedium
from analytics.constants import DEFAULT_VOICE_TICKET_TABLE_VIEW_COLUMNS, DEFAULT_EMAIL_TICKET_TABLE_VIEW_COLUMNS, DEFAULT_CHAT_TICKET_TABLE_VIEW_COLUMNS

def create_voice_specific_views(org_id: str):
    """
    Create the "Needs Review" and "Happy Paths" views for voice tickets.
    Only creates views that don't already exist.
    """
    views_created = []
    
    # Create "Needs Review" view (only if it doesn't exist)
    needs_review_view, created = TicketsTableView.objects.get_or_create(
        name="Needs Review",
        org_id=org_id,
        ticket_medium=TicketMedium.VOICE.value,
        defaults={
            'columns': DEFAULT_VOICE_TICKET_TABLE_VIEW_COLUMNS,
            'is_public': True
        }
    )
    
    if created:
        # Only add filters if we just created the view
        TicketsTableFilter.objects.create(
            table_view=needs_review_view,
            field='hallucination_severity',
            values=['High']
        )
        TicketsTableFilter.objects.create(
            table_view=needs_review_view,
            field='sentiments',
            values=['unhappy']
        )
        TicketsTableFilter.objects.create(
            table_view=needs_review_view,
            field='resolution_statuses',
            values=['abandoned', 'transferred']
        )
        # High latency filters - using realistic thresholds for voice agents
        # End-to-end latency > 3.5 seconds (really bad)
        TicketsTableFilter.objects.create(
            table_view=needs_review_view,
            field='call_quality_metrics_e2e_avg_e2e',
            values=['gte:3.5']  # E2E average latency >= 3.5 seconds
        )
        # LLM TTFT > 1 second (really bad)
        TicketsTableFilter.objects.create(
            table_view=needs_review_view,
            field='call_quality_metrics_llm_avg_ttft',
            values=['gte:1.0']  # LLM average TTFT >= 1 second
        )
    
    views_created.append(needs_review_view)
    
    # Create "Happy Paths" view (only if it doesn't exist)
    happy_paths_view, created = TicketsTableView.objects.get_or_create(
        name="Happy Paths",
        org_id=org_id,
        ticket_medium=TicketMedium.VOICE.value,
        defaults={
            'columns': DEFAULT_VOICE_TICKET_TABLE_VIEW_COLUMNS,
            'is_public': True
        }
    )
    
    if created:
        # Only add filters if we just created the view
        TicketsTableFilter.objects.create(
            table_view=happy_paths_view,
            field='resolution_statuses',
            values=['resolved']
        )
        TicketsTableFilter.objects.create(
            table_view=happy_paths_view,
            field='sentiments',
            values=['very_happy']
        )
        TicketsTableFilter.objects.create(
            table_view=happy_paths_view,
            field='hallucination_severity',
            values=['None']
        )
        # Low latency filters - using realistic thresholds for excellent voice agent performance
        # End-to-end latency < 1.5 seconds (really good)
        TicketsTableFilter.objects.create(
            table_view=happy_paths_view,
            field='call_quality_metrics_e2e_avg_e2e',
            values=['lte:1.5']  # E2E average latency <= 1.5 seconds
        )
        # LLM TTFT < 1 second (good)
        TicketsTableFilter.objects.create(
            table_view=happy_paths_view,
            field='call_quality_metrics_llm_avg_ttft',
            values=['lte:1.0']  # LLM average TTFT <= 1 second
        )
    
    views_created.append(happy_paths_view)
    
    return views_created

def create_default_ticket_table_views(org_id: str, ticket_medium: str):
    """
    Create default ticket table view for the specified ticket medium.
    For voice tickets, also creates "Needs Review" and "Happy Paths" views.
    """
    
    # Map ticket mediums to their default columns
    medium_to_columns = {
        TicketMedium.VOICE.value: DEFAULT_VOICE_TICKET_TABLE_VIEW_COLUMNS,
        TicketMedium.CHAT.value: DEFAULT_CHAT_TICKET_TABLE_VIEW_COLUMNS,
        TicketMedium.EMAIL.value: DEFAULT_EMAIL_TICKET_TABLE_VIEW_COLUMNS,
    }
    
    if ticket_medium not in medium_to_columns:
        raise ValueError(f"Unsupported ticket medium: {ticket_medium}")
    
    # Create the default "Operations" view
    operations_view = TicketsTableView.objects.create(
        name="Operations",
        org_id=org_id,
        ticket_medium=ticket_medium,
        columns=medium_to_columns[ticket_medium],
        is_public=True
    )
    
    # For voice tickets, create additional specialized views
    if ticket_medium == TicketMedium.VOICE.value:
        create_voice_specific_views(org_id)
    
    return operations_view
