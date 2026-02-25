import { API_PREFIX } from '@/config';
import {
  SlackChannelsResponse,
  SlackRoutesResponse,
  SlackSetDefaultRouteBody,
  SlackUpsertChannelRouteBody,
  SlackDeleteChannelRoutePayload,
  SlackListChannelsParams,
} from '@/app/(dashboard)/external/types';
import {
  EXTERNAL_CHECK_SLACK_CONNECTION,
  EXTERNAL_DISCONNECT_SLACK,
  EXTERNAL_CHECK_ZENDESK_CONNECTION,
  EXTERNAL_DISCONNECT_ZENDESK,
  EXTERNAL_SLACK_ROUTES,
  EXTERNAL_SLACK_ROUTES_DEFAULT,
  EXTERNAL_SLACK_ROUTES_CHANNEL,
  EXTERNAL_SLACK_ROUTES_CHANNEL_DELETE,
  EXTERNAL_SLACK_CHANNELS,
} from '@/constants/apis.ts/internal-routes/external';
import { EXTERNAL_API_ROUTE } from '@/constants/apis.ts/internal-routes/routes';
import { getAuthHeaders } from '@/lib/api-headers';

export const checkSlackConnection = async (accessToken: string) => {
  const response = await fetch(
    `${API_PREFIX}/${EXTERNAL_API_ROUTE}/${EXTERNAL_CHECK_SLACK_CONNECTION}`,
    {
      method: 'GET',
      headers: getAuthHeaders({ accessToken: accessToken, contentType: '' }),
    },
  );

  if (!response.ok) {
    throw new Error('Failed to check Slack connection');
  }

  return response.json();
};

export const disconnectSlack = async (accessToken: string) => {
  const response = await fetch(
    `${API_PREFIX}/${EXTERNAL_API_ROUTE}/${EXTERNAL_DISCONNECT_SLACK}/`,
    {
      method: 'POST',
      headers: getAuthHeaders({ accessToken: accessToken, contentType: '' }),
    },
  );

  if (!response.ok) {
    throw new Error('Failed to disconnect Slack');
  }

  return response.json();
};

// ---------------------------
// Slack routing/config APIs
// ---------------------------

export const getSlackRoutes = async (accessToken: string): Promise<SlackRoutesResponse> => {
  const res = await fetch(`${API_PREFIX}/${EXTERNAL_API_ROUTE}/${EXTERNAL_SLACK_ROUTES}`, {
    method: 'GET',
    headers: getAuthHeaders({ accessToken: accessToken, contentType: '' }),
  });
  if (!res.ok) throw new Error('Failed to fetch Slack routes');
  return res.json();
};

export const setSlackDefaultRoute = async (
  accessToken: string,
  body: SlackSetDefaultRouteBody,
): Promise<SlackRoutesResponse> => {
  const res = await fetch(`${API_PREFIX}/${EXTERNAL_API_ROUTE}/${EXTERNAL_SLACK_ROUTES_DEFAULT}`, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error('Failed to set default Slack route');
  return res.json();
};

export const upsertSlackChannelRoute = async (
  accessToken: string,
  body: SlackUpsertChannelRouteBody,
): Promise<SlackRoutesResponse> => {
  const res = await fetch(`${API_PREFIX}/${EXTERNAL_API_ROUTE}/${EXTERNAL_SLACK_ROUTES_CHANNEL}`, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error('Failed to upsert Slack channel route');
  return res.json();
};

export const deleteSlackChannelRoute = async (
  accessToken: string,
  payload: SlackDeleteChannelRoutePayload,
): Promise<SlackRoutesResponse> => {
  const bodyObj = typeof payload === 'string' ? { channel_id: payload } : payload;
  const res = await fetch(
    `${API_PREFIX}/${EXTERNAL_API_ROUTE}/${EXTERNAL_SLACK_ROUTES_CHANNEL_DELETE}`,
    {
      method: 'POST',
      headers: getAuthHeaders({ accessToken: accessToken }),
      body: JSON.stringify(bodyObj),
    },
  );
  if (!res.ok) throw new Error('Failed to delete Slack channel route');
  return res.json();
};

export const listSlackChannels = async (
  accessToken: string,
  params?: { types?: string; limit?: number; cursor?: string; q?: string },
): Promise<SlackChannelsResponse> => {
  const url = new URL(`${API_PREFIX}/${EXTERNAL_API_ROUTE}/${EXTERNAL_SLACK_CHANNELS}`);
  if (params?.types) url.searchParams.set('types', params.types);
  if (params?.limit) url.searchParams.set('limit', String(params.limit));
  if (params?.cursor) url.searchParams.set('cursor', params.cursor);
  if (params?.q) url.searchParams.set('q', params.q);

  const res = await fetch(url.toString(), {
    method: 'GET',
    headers: getAuthHeaders({ accessToken: accessToken, contentType: '' }),
  });
  if (!res.ok) throw new Error('Failed to list Slack channels');
  return res.json();
};

export const checkZendeskConnection = async (accessToken: string) => {
  const response = await fetch(
    `${API_PREFIX}/${EXTERNAL_API_ROUTE}/${EXTERNAL_CHECK_ZENDESK_CONNECTION}`,
    {
      headers: getAuthHeaders({ accessToken: accessToken, contentType: '' }),
    },
  );
  return response.json();
};

export const disconnectZendesk = async (accessToken: string) => {
  const response = await fetch(
    `${API_PREFIX}/${EXTERNAL_API_ROUTE}/${EXTERNAL_DISCONNECT_ZENDESK}`,
    {
      method: 'POST',
      headers: getAuthHeaders({ accessToken: accessToken, contentType: '' }),
    },
  );
  return response.json();
};
