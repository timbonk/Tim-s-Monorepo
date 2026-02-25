import { useQuery, useQueryClient, useMutation } from '@tanstack/react-query';
// Actions
import {
  getAllKnowledgeBases,
  getDocuments,
  getDocumentVersions,
  deleteDocuments,
  updateDocument,
  createKnowledgeBase,
  deleteKnowledgeBase,
  listUrlConfigs,
  createUrlConfigs,
  updateUrlConfig,
  deleteUrlConfig,
} from './actions';
import {
  DocumentFilter,
  DocumentResponse,
  DocumentVersionsResponse,
  KBDocumentsTaskStatus,
  KBDocument,
  KnowledgeBase,
  UrlConfig,
  CreateUrlConfigsRequest,
  UpdateUrlConfigRequest,
} from './types';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { useActiveTeamHeader } from '@/hooks/useTeams';
import { useAtomValue } from 'jotai';
import { activeKnowledgeBaseTaskStatusAtom } from '@/jotai/knowledgeBase';

// Query keys are unique identifiers for cached data
// Include all API dependencies (params, filters, etc) in the key array
const QUERY_KEYS = {
  KNOWLEDGE_BASES: 'knowledge.bases',
  DOCUMENTS: 'knowledge.documents',
  DOCUMENT_VERSIONS: 'knowledge.document_versions',
} as const;

// Query keys for URL configs
const URL_CONFIG_KEYS = {
  URL_CONFIGS: 'knowledge.url_configs',
} as const;

export const useKnowledgeBases = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();

  const queryClient = useQueryClient();
  const queryKey = [QUERY_KEYS.KNOWLEDGE_BASES, accessToken, activeTeamId]; // Refetch on team change

  // Check if we already have data in the cache
  const cachedData = queryClient.getQueryData<KnowledgeBase[]>(queryKey);

  return useQuery({
    queryKey, // Unique key for caching
    queryFn: async () => {
      if (!accessToken) throw new Error('No access token available');
      const result = await getAllKnowledgeBases(accessToken as string, activeTeamId);
      return result;
    },
    staleTime: 5 * 60 * 1000, // Data stays fresh for 5 minutes
    refetchOnMount: false, // Don't refetch when component mounts
    refetchOnWindowFocus: false, // Don't refetch when window gets focus
    placeholderData: (previousData) => previousData, // Keep old data visible during token refresh
    initialData: cachedData, // Use cached data immediately if available
  });
};

export const useDocuments = (kbId: string, filter: DocumentFilter) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeKnowledgeBaseTaskStatus = useAtomValue(activeKnowledgeBaseTaskStatusAtom);

  return useQuery<DocumentResponse>({
    queryKey: [QUERY_KEYS.DOCUMENTS, kbId, filter],
    queryFn: () => getDocuments(accessToken as string, kbId, filter),
    enabled: !!kbId,
    // Add refetchInterval when processing is happening
    refetchInterval: [KBDocumentsTaskStatus.PROCESSING, KBDocumentsTaskStatus.STARTED].includes(
      activeKnowledgeBaseTaskStatus,
    )
      ? 5000
      : false,
    refetchOnMount: false,
    refetchOnWindowFocus: false,
    staleTime: 5 * 60 * 1000,
  });
};

export const useDeleteDocuments = (kbId: string) => {
  const queryClient = useQueryClient();
  const activeTeamId = useActiveTeamHeader();

  return useMutation({
    mutationFn: async ({
      documentIds,
      accessToken,
    }: {
      documentIds: string[];
      accessToken: string;
    }) => {
      if (!kbId || !accessToken) throw new Error('Missing required parameters');
      return deleteDocuments(accessToken, kbId, documentIds, activeTeamId);
    },
    // Optimistically update UI before the actual deletion happens
    onMutate: async ({ documentIds }) => {
      // Cancel any outgoing refetches to avoid overwriting our optimistic update
      await queryClient.cancelQueries({
        queryKey: [QUERY_KEYS.DOCUMENTS, kbId],
        exact: false,
      });

      // Store the current state to restore on error
      const previousData = queryClient.getQueriesData({
        queryKey: [QUERY_KEYS.DOCUMENTS, kbId],
        exact: false,
      });

      // Optimistically update the UI
      queryClient.setQueriesData(
        { queryKey: [QUERY_KEYS.DOCUMENTS, kbId], exact: false },
        (old: DocumentResponse | undefined) => {
          if (!old) return old;
          return {
            ...old,
            documents: old.documents.filter((doc) => !documentIds.includes(doc.id)),
          };
        },
      );

      // Return context with the previous data
      return { previousData };
    },
    // If the deletion fails, revert back to the previous state
    onError: (error, variables, context) => {
      if (context?.previousData) {
        queryClient.setQueryData([QUERY_KEYS.DOCUMENTS, kbId], context.previousData);
      }
    },
  });
};

export const useUpdateDocument = (kbId: string) => {
  const queryClient = useQueryClient();
  const activeTeamId = useActiveTeamHeader();

  return useMutation({
    mutationFn: async ({
      document,
      accessToken,
    }: {
      document: KBDocument;
      accessToken: string;
    }) => {
      if (!kbId || !accessToken) throw new Error('Missing required parameters');
      return updateDocument(accessToken, kbId, document, activeTeamId);
    },
    onSuccess: (_, { document }) => {
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.DOCUMENTS, kbId],
        exact: false,
      });
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.DOCUMENT_VERSIONS, kbId, document.id],
        exact: false,
      });
    },
  });
};

export const useDocumentVersions = (
  kbId: string,
  documentId: string,
  page: number = 1,
  itemsPerPage: number = 20,
  enabled: boolean = true,
) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();

  return useQuery<DocumentVersionsResponse>({
    queryKey: [QUERY_KEYS.DOCUMENT_VERSIONS, kbId, documentId, page, itemsPerPage, activeTeamId],
    queryFn: () =>
      getDocumentVersions(
        accessToken as string,
        kbId,
        documentId,
        page,
        itemsPerPage,
        activeTeamId,
      ),
    enabled: Boolean(accessToken && kbId && documentId && enabled),
    refetchOnMount: false,
    refetchOnWindowFocus: false,
    staleTime: 60 * 1000,
  });
};

// Hook for creating a new knowledge base
export const useCreateKnowledgeBase = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (data: { name: string; description?: string }) => {
      if (!accessToken) throw new Error('No access token');
      const payload = { ...data, team_id: activeTeamId } as any;
      return createKnowledgeBase(accessToken, payload);
    },

    onSuccess: (newKnowledgeBase) => {
      // Update the cache with the real data
      queryClient.setQueryData<KnowledgeBase[]>(
        [QUERY_KEYS.KNOWLEDGE_BASES, accessToken, activeTeamId],
        (old = []) => [newKnowledgeBase, ...old],
      );
    },

    onError: (err) => {
      console.error('Failed to create knowledge base:', err);
    },

    onSettled: () => {
      // Sync with server
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.KNOWLEDGE_BASES, accessToken, activeTeamId],
      });
    },
  });
};

// Hook for deleting a knowledge base with optimistic updates
export const useDeleteKnowledgeBase = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (kbId: string) => {
      if (!accessToken) throw new Error('No access token');
      return deleteKnowledgeBase(accessToken, kbId, activeTeamId);
    },

    onMutate: async (kbId) => {
      // Prevent race conditions
      await queryClient.cancelQueries({
        queryKey: [QUERY_KEYS.KNOWLEDGE_BASES, accessToken, activeTeamId],
      });

      // Snapshot current state
      const previousKnowledgeBases = queryClient.getQueryData<KnowledgeBase[]>([
        QUERY_KEYS.KNOWLEDGE_BASES,
        accessToken,
        activeTeamId,
      ]);

      // Optimistically remove the knowledge base
      queryClient.setQueryData<KnowledgeBase[]>(
        [QUERY_KEYS.KNOWLEDGE_BASES, accessToken, activeTeamId],
        (old = []) => old?.filter((kb) => kb.id !== kbId) ?? [],
      );

      return { previousKnowledgeBases };
    },

    onError: (err, kbId, context) => {
      // Revert on error
      if (context?.previousKnowledgeBases) {
        queryClient.setQueryData(
          [QUERY_KEYS.KNOWLEDGE_BASES, accessToken, activeTeamId],
          context.previousKnowledgeBases,
        );
      }
    },

    onSettled: () => {
      // Sync with server
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.KNOWLEDGE_BASES, accessToken, activeTeamId],
      });
    },
  });
};

// Hook to list all URL configs for a KB
export const useUrlConfigs = (kbId: string) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const queryKey = [URL_CONFIG_KEYS.URL_CONFIGS, kbId, accessToken];

  return useQuery({
    queryKey,
    queryFn: async () => {
      if (!accessToken) throw new Error('No access token available');
      return listUrlConfigs(accessToken, kbId);
    },
    enabled: !!kbId && !!accessToken,
    staleTime: 5 * 60 * 1000,
    refetchOnMount: false,
    refetchOnWindowFocus: false,
    placeholderData: (previousData) => previousData,
  });
};

// Hook to create one or multiple URL configs
export const useCreateUrlConfigs = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (request: CreateUrlConfigsRequest) => {
      if (!accessToken) throw new Error('No access token');
      return createUrlConfigs(accessToken, request);
    },
    onSuccess: (data, request) => {
      queryClient.invalidateQueries({
        queryKey: [URL_CONFIG_KEYS.URL_CONFIGS, request.knowledge_base_id],
      });
    },
  });
};

// Hook to update a single URL config
export const useUpdateUrlConfig = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async ({
      urlConfigId,
      config,
      kbId,
    }: {
      urlConfigId: number;
      config: UpdateUrlConfigRequest;
      kbId: string;
    }) => {
      if (!accessToken) throw new Error('No access token');
      return updateUrlConfig(accessToken, urlConfigId, config);
    },
    onSuccess: (data, { kbId }) => {
      queryClient.invalidateQueries({
        queryKey: [URL_CONFIG_KEYS.URL_CONFIGS, kbId],
      });
    },
  });
};

// Hook to delete a single URL config
export const useDeleteUrlConfig = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async ({ urlConfigId, kbId }: { urlConfigId: number; kbId: string }) => {
      if (!accessToken) throw new Error('No access token');
      return deleteUrlConfig(accessToken, urlConfigId);
    },
    onSuccess: (data, { kbId }) => {
      queryClient.invalidateQueries({
        queryKey: [URL_CONFIG_KEYS.URL_CONFIGS, kbId],
      });
    },
  });
};
