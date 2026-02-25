import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { Tag, Intent } from './types';
import {
  addTag,
  deleteTag,
  getAllTags,
  updateTag,
  getAllIntents,
  addIntent,
  updateIntent,
  deleteIntent,
} from './actions';
import { getAllAgentTemplates } from '../agents/actions';
import { DEFAULT_AGENTS_TABLE_FILTER } from '../agents/constants';
import { toast } from 'sonner';
import { useDebounceAccessToken } from '@/hooks/auth/debounceAccessToken';
import { useActiveTeamHeader } from '@/hooks/useTeams';

// Query keys for caching
const QUERY_KEYS = {
  TAGS: 'tags',
  ALL_TAGS: 'all_tags',
  INTENTS: 'intents',
  ALL_INTENTS: 'all_intents',
  AGENT_TEMPLATES: 'agent_templates',
} as const;

// Add tag with optimistic updates
export const useAddTag = () => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();

  return useMutation({
    mutationFn: async (tagData: Tag) => {
      if (!accessToken) throw new Error('No access token');
      return addTag(accessToken, tagData, activeTeamId);
    },
    onMutate: async (newTagData) => {
      // Cancel any outgoing refetches
      await queryClient.cancelQueries({ queryKey: [QUERY_KEYS.ALL_TAGS, accessToken] });

      // Snapshot the previous tags value
      const previousTags =
        queryClient.getQueryData<Tag[]>([QUERY_KEYS.ALL_TAGS, accessToken]) || [];

      // Return the snapshot so we can restore it in case of error
      return { previousTags };
    },
    onError: (err, newTagData, context) => {
      // If the mutation fails, use the context returned from onMutate to rollback
      if (context?.previousTags) {
        queryClient.setQueryData<Tag[]>([QUERY_KEYS.ALL_TAGS, accessToken], context.previousTags);
      }
      toast.error(`Failed to add tag: ${err.message}`);
    },
    onSuccess: (data, tagData) => {
      toast.success(`Tag "${tagData.name}" added successfully`);

      // Explicitly invalidate queries to refetch latest data with server-assigned IDs
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.ALL_TAGS],
        exact: false,
      });
    },
  });
};

// Delete tag with optimistic updates
export const useDeleteTag = () => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();

  return useMutation({
    mutationFn: async (tagData: Tag) => {
      if (!accessToken) throw new Error('No access token');
      return deleteTag(accessToken, tagData, activeTeamId);
    },
    onMutate: async (tagToDelete) => {
      // Cancel any outgoing refetches
      await queryClient.cancelQueries({ queryKey: [QUERY_KEYS.ALL_TAGS, accessToken] });

      // Snapshot the previous tags value
      const previousTags =
        queryClient.getQueryData<Tag[]>([QUERY_KEYS.ALL_TAGS, accessToken]) || [];

      // Optimistically update by removing the tag
      const filteredTags = previousTags.filter((tag) => tag.id !== tagToDelete.id);

      // Update the cache with our optimistic result
      queryClient.setQueryData<Tag[]>([QUERY_KEYS.ALL_TAGS, accessToken], filteredTags);

      // Return the snapshot so we can rollback in case of error
      return { previousTags };
    },
    onError: (err, tagToDelete, context) => {
      // If the mutation fails, use the context returned from onMutate to rollback
      if (context?.previousTags) {
        queryClient.setQueryData<Tag[]>([QUERY_KEYS.ALL_TAGS, accessToken], context.previousTags);
      }
      toast.error(`Failed to delete tag: ${err.message}`);
    },
    onSuccess: (data, tagData) => {
      toast.success(`Tag "${tagData.name}" deleted successfully`);

      // Explicitly invalidate queries to ensure data is in sync with server
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.ALL_TAGS],
        exact: false,
      });
    },
  });
};

// Update tag with optimistic updates
export const useUpdateTag = () => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();

  return useMutation({
    mutationFn: async (tagData: Tag) => {
      if (!accessToken) throw new Error('No access token');
      return updateTag(accessToken, tagData, activeTeamId);
    },
    onMutate: async (tagData) => {
      // Cancel any outgoing refetches
      await queryClient.cancelQueries({ queryKey: [QUERY_KEYS.ALL_TAGS, accessToken] });

      // Snapshot the previous tags value
      const previousTags =
        queryClient.getQueryData<Tag[]>([QUERY_KEYS.ALL_TAGS, accessToken]) || [];

      // Optimistically update the tag with the new data
      const updatedTags = previousTags.map((tag) =>
        tag.id === tagData.id ? { ...tag, ...tagData } : tag,
      );

      // Update the cache with our optimistic result
      queryClient.setQueryData<Tag[]>([QUERY_KEYS.ALL_TAGS, accessToken], updatedTags);

      // Return the snapshot so we can rollback in case of error
      return { previousTags };
    },
    onError: (err, tagData, context) => {
      // If the mutation fails, use the context returned from onMutate to rollback
      if (context?.previousTags) {
        queryClient.setQueryData<Tag[]>([QUERY_KEYS.ALL_TAGS, accessToken], context.previousTags);
      }
      toast.error(`Failed to update tag: ${err.message}`);
    },
    onSuccess: (data, tagData) => {
      toast.success(`Tag updated successfully`);

      // Explicitly invalidate queries to ensure data is in sync with server
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.ALL_TAGS],
        exact: false,
      });
    },
  });
};

// Get all tags
export const useGetAllTags = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debouncedToken = useDebounceAccessToken(accessToken);
  const activeTeamId = useActiveTeamHeader();

  return useQuery({
    queryKey: [QUERY_KEYS.ALL_TAGS, debouncedToken, activeTeamId],
    queryFn: async () => {
      if (!debouncedToken) throw new Error('No access token available');
      // Pass active team id so backend can filter tags by intent->team
      return getAllTags(debouncedToken as string, activeTeamId);
    },
    enabled: !!debouncedToken,
  });
};

// Intent hooks

// Get all intents
export const useGetAllIntents = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debouncedToken = useDebounceAccessToken(accessToken);
  const activeTeamId = useActiveTeamHeader();

  return useQuery({
    queryKey: [QUERY_KEYS.ALL_INTENTS, debouncedToken, activeTeamId],
    queryFn: async () => {
      if (!debouncedToken) throw new Error('No access token available');
      return getAllIntents({
        accessToken: debouncedToken as string,
        fetchAllTemplates: true,
        teamId: activeTeamId,
      });
    },
    enabled: !!debouncedToken,
  });
};

// Add intent with optimistic updates
export const useAddIntent = () => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);

  return useMutation({
    mutationFn: async (intentData: Intent) => {
      if (!accessToken) throw new Error('No access token');
      return addIntent(accessToken, intentData);
    },
    onMutate: async (newIntentData) => {
      await queryClient.cancelQueries({ queryKey: [QUERY_KEYS.ALL_INTENTS, accessToken] });
      const previousIntents =
        queryClient.getQueryData<Intent[]>([QUERY_KEYS.ALL_INTENTS, accessToken]) || [];
      return { previousIntents };
    },
    onError: (err, newIntentData, context) => {
      if (context?.previousIntents) {
        queryClient.setQueryData<Intent[]>(
          [QUERY_KEYS.ALL_INTENTS, accessToken],
          context.previousIntents,
        );
      }
      toast.error(`Failed to add intent: ${err.message}`);
    },
    onSuccess: (data, intentData) => {
      toast.success(`Intent "${intentData.name}" added successfully`);
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.ALL_INTENTS],
        exact: false,
      });
    },
  });
};

// Update intent with optimistic updates
export const useUpdateIntent = () => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();

  return useMutation({
    mutationFn: async (intentData: Intent) => {
      if (!accessToken) throw new Error('No access token');
      return updateIntent(accessToken, { ...intentData, team_id: activeTeamId });
    },
    onMutate: async (intentData) => {
      await queryClient.cancelQueries({ queryKey: [QUERY_KEYS.ALL_INTENTS, accessToken] });
      const previousIntents =
        queryClient.getQueryData<Intent[]>([QUERY_KEYS.ALL_INTENTS, accessToken]) || [];
      const updatedIntents = previousIntents.map((intent) =>
        intent.id === intentData.id ? { ...intent, ...intentData } : intent,
      );
      queryClient.setQueryData<Intent[]>([QUERY_KEYS.ALL_INTENTS, accessToken], updatedIntents);
      return { previousIntents };
    },
    onError: (err, intentData, context) => {
      if (context?.previousIntents) {
        queryClient.setQueryData<Intent[]>(
          [QUERY_KEYS.ALL_INTENTS, accessToken],
          context.previousIntents,
        );
      }
      toast.error(`Failed to update intent: ${err.message}`);
    },
    onSuccess: (data, intentData) => {
      toast.success(`Intent "${intentData.name}" updated successfully`);
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.ALL_INTENTS],
        exact: false,
      });
    },
  });
};

// Delete intent with optimistic updates
export const useDeleteIntent = () => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();

  return useMutation({
    mutationFn: async (intentData: Intent) => {
      if (!accessToken) throw new Error('No access token');
      return deleteIntent(accessToken, { ...intentData, team_id: activeTeamId });
    },
    onMutate: async (intentToDelete) => {
      await queryClient.cancelQueries({ queryKey: [QUERY_KEYS.ALL_INTENTS, accessToken] });
      const previousIntents =
        queryClient.getQueryData<Intent[]>([QUERY_KEYS.ALL_INTENTS, accessToken]) || [];
      const filteredIntents = previousIntents.filter((intent) => intent.id !== intentToDelete.id);
      queryClient.setQueryData<Intent[]>([QUERY_KEYS.ALL_INTENTS, accessToken], filteredIntents);
      return { previousIntents };
    },
    onError: (err, intentToDelete, context) => {
      if (context?.previousIntents) {
        queryClient.setQueryData<Intent[]>(
          [QUERY_KEYS.ALL_INTENTS, accessToken],
          context.previousIntents,
        );
      }
      toast.error(`Failed to delete intent: ${err.message}`);
    },
    onSuccess: (data, intentData) => {
      toast.success(`Intent "${intentData.name}" deleted successfully`);
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.ALL_INTENTS],
        exact: false,
      });
    },
  });
};

// Hook for fetching all agent templates
export const useAgentTemplates = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();

  return useQuery({
    queryKey: [QUERY_KEYS.AGENT_TEMPLATES, accessToken, activeTeamId],
    queryFn: () => {
      if (!accessToken) throw new Error('No access token');
      // Request templates for the active team with generous page size to fill dropdown
      return getAllAgentTemplates(
        accessToken as string,
        {
          ...DEFAULT_AGENTS_TABLE_FILTER,
          page: 1,
          items_per_page: 500,
          keywords: [],
          team_id: activeTeamId,
        } as any,
      );
    },
    enabled: !!accessToken,
  });
};
