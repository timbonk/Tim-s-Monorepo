'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { useDebounceAccessToken } from '@/hooks/auth/debounceAccessToken';
import { useActiveTeamHeader } from '@/hooks/useTeams';
import {
  getSharedCodeTemplate,
  listSharedCodeVersions,
  publishSharedCodeVersion,
  createSharedCodeVersion,
} from '../actions';
import type { SharedCodeTemplate, SharedCodeVersion, PaginatedResponse } from '../types';
import { toast } from 'sonner';

const QUERY_KEYS = {
  CODE_BLOCK_TEMPLATE: 'code_blocks.template.get',
  CODE_BLOCK_VERSIONS: 'code_blocks.template.versions',
} as const;

const VERSIONS_PER_PAGE = 100; // Get all versions for the sidebar

/**
 * Fetch template metadata by ID
 */
export const useSharedCodeTemplate = (templateId: string) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debouncedToken = useDebounceAccessToken(accessToken);
  const teamId = useActiveTeamHeader();

  return useQuery<SharedCodeTemplate | null>({
    queryKey: [QUERY_KEYS.CODE_BLOCK_TEMPLATE, debouncedToken, templateId, teamId],
    queryFn: async () => {
      if (!debouncedToken || !templateId) return null;
      return getSharedCodeTemplate(debouncedToken, templateId);
    },
    enabled: !!debouncedToken && !!templateId,
  });
};

/**
 * Fetch all versions for a template
 */
export const useSharedCodeVersions = (templateId: string) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debouncedToken = useDebounceAccessToken(accessToken);
  const teamId = useActiveTeamHeader();

  return useQuery<PaginatedResponse<SharedCodeVersion> | null>({
    queryKey: [QUERY_KEYS.CODE_BLOCK_VERSIONS, debouncedToken, templateId, teamId],
    queryFn: async () => {
      if (!debouncedToken || !templateId) return null;
      return listSharedCodeVersions(debouncedToken, templateId, {
        page: 1,
        items_per_page: VERSIONS_PER_PAGE,
      });
    },
    enabled: !!debouncedToken && !!templateId,
  });
};

/**
 * Publish a draft version by template ID
 */
export const usePublishVersion = () => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);

  return useMutation({
    mutationFn: async (templateId: string) => {
      if (!accessToken) throw new Error('No access token');
      return publishSharedCodeVersion(accessToken, templateId);
    },
    onSuccess: () => {
      toast.success('Version published');
      queryClient.invalidateQueries({ queryKey: [QUERY_KEYS.CODE_BLOCK_VERSIONS] });
    },
    onError: (err: any) => {
      toast.error(err?.message || 'Failed to publish version');
    },
  });
};

/**
 * Fork a version to create a new draft
 */
export const useForkVersion = (
  templateId: string,
  selectedVersion: SharedCodeVersion | undefined,
) => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);

  return useMutation<SharedCodeVersion, Error, void>({
    mutationFn: async () => {
      if (!accessToken) throw new Error('No access token');
      if (!selectedVersion) throw new Error('No version selected');
      return createSharedCodeVersion(accessToken, {
        template_id: templateId,
        code: selectedVersion.code,
        input_schema: selectedVersion.input_schema,
        commit_message: selectedVersion.is_draft
          ? 'Forked from draft'
          : `Forked from v${selectedVersion.version}`,
      });
    },
    onSuccess: () => {
      toast.success('Draft version created from fork');
      queryClient.invalidateQueries({ queryKey: [QUERY_KEYS.CODE_BLOCK_VERSIONS] });
    },
    onError: (err: Error) => {
      toast.error(err?.message || 'Failed to fork version');
    },
  });
};
