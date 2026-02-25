/**
 * React Query hooks for team-scoped secrets management (ENG-4761)
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useAtomValue } from 'jotai';
import { toast } from 'sonner';

import { activeOrgTokenAtom } from '@/jotai/auth';
import { useActiveTeamHeader } from '@/hooks/useTeams';
import {
  listSecrets,
  getSecret,
  createSecret,
  rotateSecret,
  disableSecret,
  enableSecret,
  getSecretAuditLogs,
} from '@/api/secrets';
import type { Secret, SecretAuditLog, CreateSecretParams } from './types';

const QUERY_KEYS = {
  SECRETS: 'secrets.list',
  SECRET_DETAIL: 'secrets.detail',
  AUDIT_LOGS: 'secrets.audit_logs',
} as const;

// TODO(coffeeflux): This is a UI-level workaround. Long-term, normalize API errors in the
// API layer to always throw Error with a string message (handles non-JSON responses too).
const formatSecretError = (err: unknown, fallback: string): string => {
  if (!err) return fallback;
  const raw = (err as any)?.error ?? (err as any)?.message ?? err;
  if (typeof raw === 'string') return raw;
  if (Array.isArray(raw)) return raw.map(String).join(', ');
  if (raw && typeof raw === 'object') {
    return Object.entries(raw as Record<string, unknown>)
      .map(
        ([key, value]) =>
          `${key}: ${Array.isArray(value) ? value.map(String).join(', ') : String(value)}`,
      )
      .join(' • ');
  }
  return fallback;
};

/**
 * List all secrets for the current team
 */
export function useSecrets(includeDisabled: boolean = false) {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const teamId = useActiveTeamHeader();

  return useQuery<Secret[]>({
    queryKey: [QUERY_KEYS.SECRETS, accessToken, teamId, includeDisabled],
    queryFn: () => {
      if (!accessToken || !teamId) {
        throw new Error('Missing access token or team');
      }
      return listSecrets(accessToken, teamId, includeDisabled);
    },
    enabled: Boolean(accessToken && teamId),
  });
}

/**
 * Get a single secret by ID
 */
export function useSecretDetail(secretId: string | null | undefined) {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const teamId = useActiveTeamHeader();

  return useQuery<Secret>({
    queryKey: [QUERY_KEYS.SECRET_DETAIL, accessToken, teamId, secretId],
    queryFn: () => {
      if (!accessToken || !teamId || !secretId) {
        throw new Error('Missing access token, team, or secret ID');
      }
      return getSecret(accessToken, secretId, teamId);
    },
    enabled: Boolean(accessToken && teamId && secretId),
  });
}

/**
 * Get audit logs for a secret
 */
export function useSecretAuditLogs(secretId: string | null | undefined, limit: number = 50) {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const teamId = useActiveTeamHeader();

  return useQuery<SecretAuditLog[]>({
    queryKey: [QUERY_KEYS.AUDIT_LOGS, accessToken, teamId, secretId, limit],
    queryFn: () => {
      if (!accessToken || !teamId || !secretId) {
        throw new Error('Missing access token, team, or secret ID');
      }
      return getSecretAuditLogs(accessToken, secretId, teamId, limit);
    },
    enabled: Boolean(accessToken && teamId && secretId),
  });
}

/**
 * Create a new secret
 */
export function useCreateSecret() {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const teamId = useActiveTeamHeader();

  return useMutation({
    mutationFn: async (params: CreateSecretParams) => {
      if (!accessToken || !teamId) {
        throw new Error('Missing access token or team');
      }
      return createSecret(accessToken, params, teamId);
    },
    onSuccess: (data) => {
      toast.success(`Secret "${data.name}" created`);
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.SECRETS],
      });
    },
    onError: (err: any) => {
      const message = formatSecretError(err, 'Failed to create secret');
      toast.error(message);
    },
  });
}

/**
 * Rotate (update) a secret's value
 */
export function useRotateSecret() {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const teamId = useActiveTeamHeader();

  return useMutation({
    mutationFn: async ({ secretId, value }: { secretId: string; value: string }) => {
      if (!accessToken || !teamId) {
        throw new Error('Missing access token or team');
      }
      return rotateSecret(accessToken, secretId, { value }, teamId);
    },
    onSuccess: (data) => {
      toast.success(`Secret "${data.name}" rotated`);
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.SECRETS],
      });
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.SECRET_DETAIL],
      });
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.AUDIT_LOGS],
      });
    },
    onError: (err: any) => {
      const message = formatSecretError(err, 'Failed to rotate secret');
      toast.error(message);
    },
  });
}

/**
 * Disable a secret
 */
export function useDisableSecret() {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const teamId = useActiveTeamHeader();

  return useMutation({
    mutationFn: async (secretId: string) => {
      if (!accessToken || !teamId) {
        throw new Error('Missing access token or team');
      }
      return disableSecret(accessToken, secretId, teamId);
    },
    onSuccess: (data) => {
      toast.success(`Secret "${data.name}" disabled`);
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.SECRETS],
      });
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.SECRET_DETAIL],
      });
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.AUDIT_LOGS],
      });
    },
    onError: (err: any) => {
      const message = formatSecretError(err, 'Failed to disable secret');
      toast.error(message);
    },
  });
}

/**
 * Enable a previously disabled secret
 */
export function useEnableSecret() {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const teamId = useActiveTeamHeader();

  return useMutation({
    mutationFn: async (secretId: string) => {
      if (!accessToken || !teamId) {
        throw new Error('Missing access token or team');
      }
      return enableSecret(accessToken, secretId, teamId);
    },
    onSuccess: (data) => {
      toast.success(`Secret "${data.name}" enabled`);
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.SECRETS],
      });
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.SECRET_DETAIL],
      });
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.AUDIT_LOGS],
      });
    },
    onError: (err: any) => {
      const message = formatSecretError(err, 'Failed to enable secret');
      toast.error(message);
    },
  });
}
