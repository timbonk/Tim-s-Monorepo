import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { actionTestStateAtom } from '@/jotai/actions';
import { useAtom, useAtomValue } from 'jotai';
import {
  listTemplates,
  getTemplate,
  createTemplate,
  updateTemplate,
  publishTemplate,
  deleteTemplate,
  getTemplateVersions,
  testActionByTemplate,
} from './actions';
import { TestActionResponse } from './types';
import { useActiveTeamHeader } from '@/hooks/useTeams';

const QUERY_KEYS = {
  TEMPLATES: 'actions.templates',
  TEMPLATE_DETAIL: 'actions.template_detail',
  TEMPLATE_VERSIONS: 'actions.template_versions',
} as const;

export const useTemplates = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const teamId = useActiveTeamHeader();

  return useQuery({
    queryKey: [QUERY_KEYS.TEMPLATES, accessToken, teamId],
    queryFn: async () => {
      if (!accessToken) return null;
      return listTemplates(accessToken, teamId);
    },
  });
};

export const useTemplate = (template_id: string | null) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);

  return useQuery({
    queryKey: [QUERY_KEYS.TEMPLATE_DETAIL, template_id, accessToken],
    queryFn: async () => {
      if (!accessToken || !template_id) return null;
      return getTemplate(accessToken, template_id);
    },
    enabled: !!accessToken && !!template_id,
  });
};

export const useCreateTemplate = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const queryClient = useQueryClient();
  const teamId = useActiveTeamHeader();

  return useMutation({
    mutationFn: async (payload: { name: string; description?: string }) => {
      if (!accessToken) throw new Error('No access token');
      return createTemplate(accessToken, payload);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [QUERY_KEYS.TEMPLATES, accessToken, teamId] });
    },
  });
};

export const useUpdateTemplate = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const queryClient = useQueryClient();
  const teamId = useActiveTeamHeader();

  return useMutation({
    mutationFn: async ({
      template_id,
      ...payload
    }: {
      template_id: string;
      name?: string;
      description?: string;
      method?: string;
      url?: string;
      headers?: { key: string; value: string }[];
      input_schema?: Record<string, any>;
      tested_fields?: string[];
    }) => {
      if (!accessToken) throw new Error('No access token');
      return updateTemplate(accessToken, template_id, payload);
    },
    onSuccess: (updatedTemplate) => {
      // Update single-template cache directly from the response
      queryClient.setQueryData(
        [QUERY_KEYS.TEMPLATE_DETAIL, updatedTemplate.id, accessToken],
        updatedTemplate,
      );
      // Mark list as stale (will refetch on next mount, not immediately)
      queryClient.invalidateQueries({ queryKey: [QUERY_KEYS.TEMPLATES, accessToken, teamId] });
    },
  });
};

export const usePublishTemplate = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const queryClient = useQueryClient();
  const teamId = useActiveTeamHeader();

  return useMutation({
    mutationFn: async (template_id: string) => {
      if (!accessToken) throw new Error('No access token');
      return publishTemplate(accessToken, template_id);
    },
    onSuccess: (_data, template_id) => {
      // Invalidate detail (versions_count changed)
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.TEMPLATE_DETAIL, template_id, accessToken],
      });
      // Invalidate version history
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.TEMPLATE_VERSIONS, template_id, accessToken],
      });
      // Mark list as stale (status changes from DRAFT to LIVE)
      queryClient.invalidateQueries({ queryKey: [QUERY_KEYS.TEMPLATES, accessToken, teamId] });
    },
  });
};

export const useDeleteTemplate = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const queryClient = useQueryClient();
  const teamId = useActiveTeamHeader();

  return useMutation({
    mutationFn: async (template_id: string) => {
      if (!accessToken) throw new Error('No access token');
      return deleteTemplate(accessToken, template_id);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: [QUERY_KEYS.TEMPLATES, accessToken, teamId] });
    },
  });
};

export const useTemplateVersions = (template_id: string | null) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);

  return useQuery({
    queryKey: [QUERY_KEYS.TEMPLATE_VERSIONS, template_id, accessToken],
    queryFn: async () => {
      if (!accessToken || !template_id) return null;
      return getTemplateVersions(accessToken, template_id);
    },
    enabled: !!accessToken && !!template_id,
  });
};

export const useTestActionByTemplate = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const [testState, setTestState] = useAtom(actionTestStateAtom);
  const queryClient = useQueryClient();

  return useMutation<TestActionResponse, Error, { template_id: string; testValues: string }>({
    mutationFn: async ({ template_id, testValues }) => {
      if (!accessToken) throw new Error('No access token');
      const result = await testActionByTemplate(accessToken, template_id, JSON.parse(testValues));

      setTestState({
        lastTestedConfig: result.status_code >= 200 && result.status_code < 300 ? template_id : '',
        wasSuccessful: result.status_code >= 200 && result.status_code < 300,
      });

      return result;
    },
    onSuccess: (_data, { template_id }) => {
      // Only the draft's tested status changed — invalidate detail only
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.TEMPLATE_DETAIL, template_id, accessToken],
      });
    },
  });
};
