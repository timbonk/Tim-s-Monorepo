import { API_PREFIX } from '@/config';
import { EXTERNAL_API_ROUTE } from '@/constants/apis.ts/internal-routes/routes';
import { getAuthHeaders } from '@/lib/api-headers';
import {
  EXTERNAL_EMAIL_ROUTES_LIST,
  EXTERNAL_EMAIL_ROUTES_CREATE,
  EXTERNAL_EMAIL_ROUTES_DELETE,
} from '@/constants/apis.ts/internal-routes/external';
import type {
  EmailRoute,
  EmailRoutesResponse,
  CreateEmailRoutePayload,
} from '@/app/(dashboard)/external/domains/types';

interface ListEmailRoutesArgsIface {
  accessToken: string;
  teamId?: string;
  domainId?: string;
}

export const listEmailRoutes = async (
  args: ListEmailRoutesArgsIface,
): Promise<EmailRoutesResponse> => {
  const { accessToken, teamId, domainId } = args;
  const url = new URL(`${API_PREFIX}/${EXTERNAL_API_ROUTE}/${EXTERNAL_EMAIL_ROUTES_LIST}`);
  if (domainId) url.searchParams.set('domain_id', domainId);

  const res = await fetch(url.toString(), {
    method: 'GET',
    headers: getAuthHeaders({ accessToken: accessToken, contentType: '', teamId: teamId }),
  });
  if (!res.ok) throw await res.json();
  return res.json();
};

export const upsertEmailRoute = async (
  accessToken: string,
  payload: CreateEmailRoutePayload,
  teamId?: string,
): Promise<EmailRoute> => {
  const url = new URL(`${API_PREFIX}/${EXTERNAL_API_ROUTE}/${EXTERNAL_EMAIL_ROUTES_CREATE}`);

  const res = await fetch(url.toString(), {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken, teamId: teamId }),
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw await res.json();
  return res.json();
};

export const deleteEmailRoute = async (
  accessToken: string,
  routeId: string,
  teamId?: string,
): Promise<{ success: boolean }> => {
  const url = new URL(
    `${API_PREFIX}/${EXTERNAL_API_ROUTE}/${EXTERNAL_EMAIL_ROUTES_DELETE}/${routeId}/delete`,
  );

  const res = await fetch(url.toString(), {
    method: 'DELETE',
    headers: getAuthHeaders({ accessToken: accessToken, contentType: '', teamId: teamId }),
  });
  if (!res.ok) throw await res.json();
  return res.json();
};
