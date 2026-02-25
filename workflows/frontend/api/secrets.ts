/**
 * API client for team-scoped secrets management (ENG-4761)
 */

import { API_PREFIX } from '@/config';
import { getAuthHeaders } from '@/lib/api-headers';
import type {
  Secret,
  SecretAuditLog,
  CreateSecretParams,
  RotateSecretParams,
  SecretsListResponse,
  SecretResponse,
  AuditLogsResponse,
} from '@/app/(dashboard)/secrets/types';

export * from '@/app/(dashboard)/secrets/types';

const SECRETS_BASE = 'secrets';

/**
 * List all secrets for the current team
 */
export const listSecrets = async (
  accessToken: string,
  teamId: string,
  includeDisabled: boolean = false,
): Promise<Secret[]> => {
  const url = new URL(`${API_PREFIX}/${SECRETS_BASE}/`);
  if (includeDisabled) {
    url.searchParams.set('include_disabled', 'true');
  }

  const res = await fetch(url.toString(), {
    method: 'GET',
    headers: getAuthHeaders({ accessToken, teamId }),
  });
  if (!res.ok) {
    const error = await res.json();
    throw error;
  }
  const data: SecretsListResponse = await res.json();
  return data.secrets;
};

/**
 * Get a single secret by ID
 */
export const getSecret = async (
  accessToken: string,
  secretId: string,
  teamId: string,
): Promise<Secret> => {
  const url = new URL(`${API_PREFIX}/${SECRETS_BASE}/${secretId}/`);

  const res = await fetch(url.toString(), {
    method: 'GET',
    headers: getAuthHeaders({ accessToken, teamId }),
  });
  if (!res.ok) {
    const error = await res.json();
    throw error;
  }
  const data: SecretResponse = await res.json();
  return data.secret;
};

/**
 * Create a new secret
 */
export const createSecret = async (
  accessToken: string,
  params: CreateSecretParams,
  teamId: string,
): Promise<Secret> => {
  const url = new URL(`${API_PREFIX}/${SECRETS_BASE}/create`);

  const res = await fetch(url.toString(), {
    method: 'POST',
    headers: getAuthHeaders({ accessToken, contentType: 'application/json', teamId }),
    body: JSON.stringify(params),
  });
  if (!res.ok) {
    const error = await res.json();
    throw error;
  }
  const data: SecretResponse = await res.json();
  return data.secret;
};

/**
 * Rotate (update) a secret's value
 */
export const rotateSecret = async (
  accessToken: string,
  secretId: string,
  params: RotateSecretParams,
  teamId: string,
): Promise<Secret> => {
  const url = new URL(`${API_PREFIX}/${SECRETS_BASE}/${secretId}/rotate`);

  const res = await fetch(url.toString(), {
    method: 'POST',
    headers: getAuthHeaders({ accessToken, contentType: 'application/json', teamId }),
    body: JSON.stringify(params),
  });
  if (!res.ok) {
    const error = await res.json();
    throw error;
  }
  const data: SecretResponse = await res.json();
  return data.secret;
};

/**
 * Disable a secret
 */
export const disableSecret = async (
  accessToken: string,
  secretId: string,
  teamId: string,
): Promise<Secret> => {
  const url = new URL(`${API_PREFIX}/${SECRETS_BASE}/${secretId}/disable`);

  const res = await fetch(url.toString(), {
    method: 'POST',
    headers: getAuthHeaders({ accessToken, teamId }),
  });
  if (!res.ok) {
    const error = await res.json();
    throw error;
  }
  const data: SecretResponse = await res.json();
  return data.secret;
};

/**
 * Enable a previously disabled secret
 */
export const enableSecret = async (
  accessToken: string,
  secretId: string,
  teamId: string,
): Promise<Secret> => {
  const url = new URL(`${API_PREFIX}/${SECRETS_BASE}/${secretId}/enable`);

  const res = await fetch(url.toString(), {
    method: 'POST',
    headers: getAuthHeaders({ accessToken, teamId }),
  });
  if (!res.ok) {
    const error = await res.json();
    throw error;
  }
  const data: SecretResponse = await res.json();
  return data.secret;
};

/**
 * Get audit logs for a secret
 */
export const getSecretAuditLogs = async (
  accessToken: string,
  secretId: string,
  teamId: string,
  limit: number = 50,
): Promise<SecretAuditLog[]> => {
  const url = new URL(`${API_PREFIX}/${SECRETS_BASE}/${secretId}/audit_logs`);
  url.searchParams.set('limit', limit.toString());

  const res = await fetch(url.toString(), {
    method: 'GET',
    headers: getAuthHeaders({ accessToken, teamId }),
  });
  if (!res.ok) {
    const error = await res.json();
    throw error;
  }
  const data: AuditLogsResponse = await res.json();
  return data.audit_logs;
};
