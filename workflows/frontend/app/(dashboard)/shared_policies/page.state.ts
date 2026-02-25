'use client';

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import {
  listSharedPolicyTemplates,
  createSharedPolicyTemplate,
  updateSharedPolicyTemplate,
  publishSharedPolicyTemplate,
  getTemplateVersions,
  attachSharedPolicy,
  detachSharedPolicy,
  deleteSharedPolicyTemplate,
  updateVersionInternalMetadata,
} from './actions';
import type { CreateSharedPolicyTemplatePayload, UpdateSharedPolicyTemplatePayload } from './types';
import { toast } from 'sonner';
import { useActiveTeamHeader } from '@/hooks/useTeams';

export const QUERY_KEYS = {
  TEMPLATES: 'shared_policy_templates',
  VERSIONS: 'shared_policy_template_versions',
} as const;

export const useListTemplates = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();
  return useQuery({
    queryKey: [QUERY_KEYS.TEMPLATES, accessToken, activeTeamId],
    queryFn: async () => {
      if (!accessToken) throw new Error('No access token');
      try {
        const templates = await listSharedPolicyTemplates(accessToken, activeTeamId);
        return templates || [];
      } catch (e: any) {
        // Graceful empty state when backend tables aren't migrated yet
        toast.error(e?.message || 'Failed to load shared policy templates');
        return [];
      }
    },
    enabled: !!accessToken,
    placeholderData: (previousData) => previousData,
    refetchOnMount: true,
  });
};

export const useCreateTemplate = () => {
  const qc = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  return useMutation({
    mutationFn: async (payload: CreateSharedPolicyTemplatePayload) => {
      if (!accessToken) throw new Error('No access token');
      return createSharedPolicyTemplate(accessToken, payload);
    },
    onSuccess: () => {
      toast.success('Template created');
      qc.invalidateQueries({ queryKey: [QUERY_KEYS.TEMPLATES] });
    },
    onError: (e: any) => toast.error(e?.message || 'Failed to create'),
  });
};

export const useUpdateTemplate = () => {
  const qc = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  return useMutation({
    mutationFn: async ({
      templateId,
      payload,
    }: {
      templateId: string;
      payload: UpdateSharedPolicyTemplatePayload;
    }) => {
      if (!accessToken) throw new Error('No access token');
      return updateSharedPolicyTemplate(accessToken, templateId, payload);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: [QUERY_KEYS.TEMPLATES] });
    },
    onError: (e: any) => toast.error(e?.message || 'Failed to update'),
  });
};

export const usePublishTemplate = () => {
  const qc = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  return useMutation({
    mutationFn: async (templateId: string) => {
      if (!accessToken) throw new Error('No access token');
      return publishSharedPolicyTemplate(accessToken, templateId);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: [QUERY_KEYS.TEMPLATES] });
      qc.invalidateQueries({ queryKey: [QUERY_KEYS.VERSIONS] });
    },
    onError: (e: any) => toast.error(e?.message || 'Failed to publish'),
  });
};

export const useDeleteTemplate = () => {
  const qc = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  return useMutation({
    mutationFn: async (templateId: string) => {
      if (!accessToken) throw new Error('No access token');
      return deleteSharedPolicyTemplate(accessToken, templateId);
    },
    onSuccess: () => {
      toast.success('Template deleted');
      qc.invalidateQueries({ queryKey: [QUERY_KEYS.TEMPLATES] });
    },
    onError: (e: any) => toast.error(e?.message || 'Failed to delete'),
  });
};

export const useGetVersions = (templateId: string | null) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  return useQuery({
    queryKey: [QUERY_KEYS.VERSIONS, accessToken, templateId],
    enabled: !!accessToken && !!templateId,
    queryFn: async () => {
      if (!accessToken || !templateId) throw new Error('Missing args');
      try {
        return await getTemplateVersions(accessToken, templateId);
      } catch (e: any) {
        toast.error(e?.message || 'Failed to load template versions');
        return [];
      }
    },
    staleTime: 5 * 60 * 1000, // 5 minutes - cache versions longer to reduce refetches
    placeholderData: (prev) => prev,
  });
};

export const useAttachSharedPolicy = () => {
  const qc = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  return useMutation({
    mutationFn: async (payload: { agent_id: string; template_id: string; version_id: string }) => {
      if (!accessToken) throw new Error('No access token');
      return attachSharedPolicy(accessToken, payload);
    },
    onSuccess: () => {
      toast.success('Attached to agent');
      qc.invalidateQueries({ queryKey: [QUERY_KEYS.TEMPLATES] });
    },
    onError: (e: any) => toast.error(e?.message || 'Failed to attach'),
  });
};

export const useDetachSharedPolicy = () => {
  const qc = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  return useMutation({
    mutationFn: async (payload: { agent_id: string; template_id: string }) => {
      if (!accessToken) throw new Error('No access token');
      return detachSharedPolicy(accessToken, payload);
    },
    onSuccess: () => {
      toast.success('Detached from agent');
      qc.invalidateQueries({ queryKey: [QUERY_KEYS.TEMPLATES] });
    },
    onError: (e: any) => toast.error(e?.message || 'Failed to detach'),
  });
};

export const useUpdateVersionInternalMetadata = () => {
  const qc = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  return useMutation({
    mutationFn: async (payload: {
      version_id: string;
      summary?: string;
      scenario_prompt?: string;
      runtime_condition_expr?: string;
    }) => {
      if (!accessToken) throw new Error('No access token');
      return updateVersionInternalMetadata(accessToken, payload);
    },
    onSuccess: () => {
      toast.success('Metadata updated');
      qc.invalidateQueries({ queryKey: [QUERY_KEYS.VERSIONS] });
    },
    onError: (e: any) => toast.error(e?.message || 'Failed to update'),
  });
};
