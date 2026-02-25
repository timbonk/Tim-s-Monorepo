import { API_PREFIX } from '@/config';
import { EXTERNAL_API_ROUTE } from '@/constants/apis.ts/internal-routes/routes';
import { getAuthHeaders } from '@/lib/api-headers';
import {
  EXTERNAL_RESEND_DOMAINS_LIST,
  EXTERNAL_RESEND_DOMAINS_CREATE,
  EXTERNAL_RESEND_DOMAIN_DETAIL,
  EXTERNAL_RESEND_DOMAIN_DELETE,
  EXTERNAL_RESEND_DOMAIN_VERIFY,
} from '@/constants/apis.ts/internal-routes/external';
import type {
  Domain,
  DomainCapability,
  DomainDeleteResponse,
  DomainRecord,
  DomainStatus,
} from '@/app/(dashboard)/external/domains/types';

export * from '@/app/(dashboard)/external/domains/types';

export const listDomains = async (accessToken: string, teamId?: string): Promise<Domain[]> => {
  const url = new URL(`${API_PREFIX}/${EXTERNAL_API_ROUTE}/${EXTERNAL_RESEND_DOMAINS_LIST}`);
  if (teamId) url.searchParams.set('team_id', teamId);

  const res = await fetch(url.toString(), {
    method: 'GET',
    headers: getAuthHeaders({ accessToken: accessToken, contentType: '', teamId: teamId }),
  });
  if (!res.ok) throw await res.json();
  return res.json();
};

export const createDomain = async (
  accessToken: string,
  params: {
    name: string;
    team_id?: string;
    custom_return_path?: string;
    capabilities?: DomainCapability;
  },
): Promise<Domain> => {
  const url = new URL(`${API_PREFIX}/${EXTERNAL_API_ROUTE}/${EXTERNAL_RESEND_DOMAINS_CREATE}`);
  if (params.team_id) url.searchParams.set('team_id', params.team_id);

  const res = await fetch(url.toString(), {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken, teamId: params.team_id }),
    body: JSON.stringify(params),
  });
  if (!res.ok) throw await res.json();
  return res.json();
};

export const getDomain = async (
  accessToken: string,
  domainId: string,
  teamId?: string,
): Promise<Domain> => {
  const url = new URL(
    `${API_PREFIX}/${EXTERNAL_API_ROUTE}/${EXTERNAL_RESEND_DOMAIN_DETAIL}/${domainId}`,
  );
  if (teamId) url.searchParams.set('team_id', teamId);

  const res = await fetch(url.toString(), {
    method: 'GET',
    headers: getAuthHeaders({ accessToken: accessToken, contentType: '', teamId: teamId }),
  });
  if (!res.ok) throw await res.json();
  return res.json();
};

export const verifyDomain = async (
  accessToken: string,
  domainId: string,
  teamId?: string,
): Promise<Domain> => {
  const url = new URL(
    `${API_PREFIX}/${EXTERNAL_API_ROUTE}/${EXTERNAL_RESEND_DOMAIN_VERIFY}/${domainId}/verify`,
  );
  if (teamId) url.searchParams.set('team_id', teamId);

  const res = await fetch(url.toString(), {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken, contentType: '', teamId: teamId }),
  });
  if (!res.ok) throw await res.json();
  return res.json();
};

export const deleteDomain = async (
  accessToken: string,
  domainId: string,
  teamId?: string,
): Promise<DomainDeleteResponse> => {
  const url = new URL(
    `${API_PREFIX}/${EXTERNAL_API_ROUTE}/${EXTERNAL_RESEND_DOMAIN_DELETE}/${domainId}/delete`,
  );
  if (teamId) url.searchParams.set('team_id', teamId);

  const res = await fetch(url.toString(), {
    method: 'DELETE',
    headers: getAuthHeaders({ accessToken: accessToken, contentType: '', teamId: teamId }),
  });
  if (!res.ok) throw await res.json();
  return res.json();
};
