from django.urls import path

from external.views.slack import (
    slack_auth_callback,
    check_slack_connection,
    disconnect_slack,
    get_slack_routes,
    set_slack_default_route,
    upsert_slack_channel_route,
    delete_slack_channel_route,
    list_slack_channels,
    resolve_slack_route,
)
from external.views.zendesk import (
    zendesk_auth_callback,
    check_zendesk_connection,
    disconnect_zendesk,
    get_zendesk_auth_info,
)
from external.views.health import get_instance_health_check
from external.views.email import send_email
from external.views.domains import (
    resend_domains_list,
    resend_domains_create,
    resend_domain_detail,
    resend_domain_delete,
    resend_domain_verify,
)
from external.views.email_routing import (
    list_email_routes,
    upsert_email_route,
    delete_email_route,
)

urlpatterns = [
    # Slack auth and routing
    path('slack_auth/callback', slack_auth_callback, name='slack_auth_callback'),
    path('slack_auth_callback/', slack_auth_callback, name='slack_auth_callback'),
    path('check_slack_connection/', check_slack_connection, name='check_slack_connection'),
    path('disconnect_slack/', disconnect_slack, name='disconnect_slack'),
    path('slack/routes', get_slack_routes, name='get_slack_routes'),
    path('slack/routes/default', set_slack_default_route, name='set_slack_default_route'),
    path('slack/routes/channel', upsert_slack_channel_route, name='upsert_slack_channel_route'),
    path('slack/routes/channel/delete', delete_slack_channel_route, name='delete_slack_channel_route'),
    path('slack/channels', list_slack_channels, name='list_slack_channels'),
    path('slack/resolve_route', resolve_slack_route, name='resolve_slack_route'),

    # Zendesk auth and sync
    path('zendesk_auth/callback', zendesk_auth_callback, name='zendesk_auth_callback'),
    path('check_zendesk_connection/', check_zendesk_connection, name='check_zendesk_connection'),
    path('disconnect_zendesk', disconnect_zendesk, name='disconnect_zendesk'),
    path('get_zendesk_auth_info', get_zendesk_auth_info, name='get_zendesk_auth_info'),

    # Endpoint for Azure instance health check
    path('get_instance_health_check', get_instance_health_check, name='get_instance_health_check'),

    # Email sending endpoint
    path('send_email/', send_email, name='send_email'),

    # Email routing (Resend inbound)
    path('email/routes', list_email_routes, name='list_email_routes'),
    path('email/routes/create', upsert_email_route, name='upsert_email_route'),
    path('email/routes/<uuid:route_id>/delete', delete_email_route, name='delete_email_route'),

    # Resend domains
    path('domains', resend_domains_list, name='resend_domains_list'),
    path('domains/create', resend_domains_create, name='resend_domains_create'),
    path('domains/<str:domain_id>', resend_domain_detail, name='resend_domain_detail'),
    path('domains/<str:domain_id>/delete', resend_domain_delete, name='resend_domain_delete'),
    path('domains/<str:domain_id>/verify', resend_domain_verify, name='resend_domain_verify'),
]
