'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { useDebounceAccessToken } from '@/hooks/auth/debounceAccessToken';
import { useActiveTeamHeader } from '@/hooks/useTeams';
import { createSharedCodeTemplate, listSharedCodeTemplates } from './actions';
import type {
  PaginatedResponse,
  SharedCodeTemplate,
  CodeBlocksFilter,
  SharedCodeKind,
} from './types';
import { toast } from 'sonner';

const QUERY_KEYS = {
  CODE_BLOCK_TEMPLATES: 'code_blocks.templates.list',
} as const;

export const DEFAULT_CODE_BLOCKS_FILTER: Required<
  Pick<CodeBlocksFilter, 'page' | 'items_per_page'>
> &
  Pick<CodeBlocksFilter, 'search' | 'kind' | 'include_inactive'> = {
  page: 1,
  items_per_page: 50,
  search: '',
  kind: undefined,
  include_inactive: false,
};

export const useSharedCodeTemplates = (filter: CodeBlocksFilter = DEFAULT_CODE_BLOCKS_FILTER) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debouncedToken = useDebounceAccessToken(accessToken);
  const activeTeamId = useActiveTeamHeader();

  return useQuery<PaginatedResponse<SharedCodeTemplate> | null>({
    queryKey: [QUERY_KEYS.CODE_BLOCK_TEMPLATES, debouncedToken, filter, activeTeamId],
    queryFn: async () => {
      if (!debouncedToken) return null;
      return listSharedCodeTemplates(debouncedToken, {
        ...filter,
        team_id: activeTeamId,
      });
    },
    placeholderData: (prev) => prev,
  });
};

// Create shared code template
export const useCreateSharedCodeTemplate = () => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();

  return useMutation({
    mutationFn: async (params: { name: string; kind: SharedCodeKind; description?: string }) => {
      if (!accessToken) throw new Error('No access token');
      return createSharedCodeTemplate(accessToken, {
        name: params.name,
        kind: params.kind,
        description: params.description,
        team_id: activeTeamId,
      });
    },
    onSuccess: (data) => {
      toast.success(`Created template "${data.name}"`);
      queryClient.invalidateQueries({ queryKey: [QUERY_KEYS.CODE_BLOCK_TEMPLATES] });
    },
    onError: (err: any) => {
      toast.error(err?.message || 'Failed to create shared code template');
    },
  });
};
