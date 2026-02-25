export const EXTERNAL_CHECK_SLACK_CONNECTION: string = 'check_slack_connection';
export const EXTERNAL_DISCONNECT_SLACK: string = 'disconnect_slack';
export const EXTERNAL_SLACK_AUTH_CALLBACK: string = 'slack_auth/callback';
// Slack routing/config
export const EXTERNAL_SLACK_ROUTES: string = 'slack/routes';
export const EXTERNAL_SLACK_ROUTES_DEFAULT: string = 'slack/routes/default';
export const EXTERNAL_SLACK_ROUTES_CHANNEL: string = 'slack/routes/channel';
export const EXTERNAL_SLACK_ROUTES_CHANNEL_DELETE: string = 'slack/routes/channel/delete';
export const EXTERNAL_SLACK_CHANNELS: string = 'slack/channels';

export const EXTERNAL_CHECK_ZENDESK_CONNECTION: string = 'check_zendesk_connection';
export const EXTERNAL_DISCONNECT_ZENDESK: string = 'disconnect_zendesk';
export const EXTERNAL_ZENDESK_AUTH_CALLBACK: string = 'zendesk_auth/callback';

// Resend domains
// Base paths - full URLs are constructed in api/domains.ts:
// LIST: domains (GET)
// CREATE: domains/create (POST)
// DETAIL: domains/{id} (GET)
// DELETE: domains/{id}/delete (DELETE)
// VERIFY: domains/{id}/verify (POST)
export const EXTERNAL_RESEND_DOMAINS_LIST: string = 'domains';
export const EXTERNAL_RESEND_DOMAINS_CREATE: string = 'domains/create';
export const EXTERNAL_RESEND_DOMAIN_DETAIL: string = 'domains';
export const EXTERNAL_RESEND_DOMAIN_DELETE: string = 'domains';
export const EXTERNAL_RESEND_DOMAIN_VERIFY: string = 'domains';

// Email routing
// LIST: email/routes (GET)
// CREATE/UPDATE: email/routes/create (POST)
// DELETE: email/routes/{id}/delete (DELETE)
export const EXTERNAL_EMAIL_ROUTES_LIST: string = 'email/routes';
export const EXTERNAL_EMAIL_ROUTES_CREATE: string = 'email/routes/create';
export const EXTERNAL_EMAIL_ROUTES_DELETE: string = 'email/routes';
