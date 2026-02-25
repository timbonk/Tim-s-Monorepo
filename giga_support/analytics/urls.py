from django.urls import path

from analytics.ai_views import *
from analytics.billing_views import *
from analytics.insight_views import *
from analytics.journey_views import *
from analytics.views import *

urlpatterns = [
    # API to get ticket
    path('get_tickets', get_chat_tickets, name='get_tickets'),
    path('get_ticket_types', get_ticket_types, name='get_ticket_types'),
    path('get_voice_tickets', get_voice_tickets, name='get_voice_tickets'),
    path('get_email_tickets', get_email_tickets, name='get_email_tickets'),

    path('get_dashboard_view_with_data', get_dashboard_view_with_data, name='get_dashboard_view_with_data'),
    path('update_dashboard_view_layout', update_dashboard_view_layout, name='update_dashboard_view_layout'),
    path('update_dashboard_view', update_dashboard_view, name='update_dashboard_view'),
    path('create_dashboard_view', create_dashboard_view, name='create_dashboard_view'),
    path('create_intents_drilldown_view', create_intents_drilldown_view, name='create_intents_drilldown_view'),

    #ai views
    path('talk_to_stats_profile', get_talk_to_stats_profile, name='get_talk_to_stats_profile'),
    path('talk_to_stats_profile/update', create_update_talk_to_stats_profile, name='create_update_talk_to_stats_profile'),
    path('talk_to_stats_profile/delete', delete_talk_to_stats_profile, name='delete_talk_to_stats_profile'),

    # Old analytics APIs. These should be deprecated
    path('get_chat_ticket_attributes', get_chat_ticket_attributes, name='get_chat_ticket_attributes'),
    path('get_voice_ticket_attributes', get_voice_ticket_attributes, name='get_voice_ticket_attributes'),
    path('get_email_ticket_attributes', get_email_ticket_attributes, name='get_email_ticket_attributes'),
    path('get_voice_recording_presigned_url', get_voice_recording_presigned_url, name='get_voice_recording_presigned_url'),

    # language 
    path('translate_text', translate_text, name='translate_text'),

    path('get_available_chart_fields_and_data', get_available_chart_fields_and_data, name='get_available_chart_fields_and_data'),
    path('get_dashboard_chart_preview', get_dashboard_chart_preview, name='get_dashboard_chart_preview'),
    path('create_or_update_dashboard_chart', create_or_update_dashboard_chart, name='create_or_update_dashboard_chart'),
    path('delete_dashboard_chart', delete_dashboard_chart, name='delete_dashboard_chart'),

    # Insight Run endpoints
    path('insights/runs', get_insight_runs, name='get_insight_runs'),
    path('insights/runs/<str:run_id>', get_insight_run, name='get_insight_run'),
    path('insights/submit', submit_insight_run, name='submit_insight_run'),
    path('insights/run', create_insight_run, name='create_insight_run'),
    path('insights/list', list_org_insights, name='list_org_insights'),
    path('insights/list_internal', list_org_insights_internal, name='list_org_insights_internal'),
    path('insights/create', create_insight, name='create_insight'),
    path('insights/update/<str:insight_id>', update_insight, name='update_insight'),
    # Preview endpoint for non-persisted insights in drilldown view
    path('insights/dashboard_preview', get_dashboard_insights_preview, name='get_dashboard_insights_preview'),
    
    # Journey endpoints
    path('journeys/get', get_journey, name='get_journey'),
    
    # Ticket Sets endpoints
    path('ticket_sets/list', list_ticket_sets, name='list_ticket_sets'),
    path('ticket_sets/create', create_ticket_set, name='create_ticket_set'),
    path('ticket_sets/update/<str:set_id>', update_ticket_set, name='update_ticket_set'),
    path('ticket_sets/delete/<str:set_id>', delete_ticket_set, name='delete_ticket_set'),
    path('ticket_sets/duplicate/<str:set_id>', duplicate_ticket_set, name='duplicate_ticket_set'),
    path('ticket_sets/get_tickets/<str:set_id>', get_ticket_set_tickets, name='get_ticket_set_tickets'),

    # Billing endpoints
    path('billing/get_metrics', get_billing_metrics, name='get_billing_metrics'),

    path('get_voice_ticket_history', get_voice_ticket_history, name='get_voice_ticket_history'),
    
    # Explain reasoning endpoint
    path('explain_reasoning', explain_reasoning, name='explain_reasoning'),

]
