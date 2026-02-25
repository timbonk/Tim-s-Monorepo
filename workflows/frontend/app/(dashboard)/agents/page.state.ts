import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { activeOrgIdAtom, activeOrgTokenAtom } from '@/jotai/auth';
import { useAtomValue } from 'jotai';
import {
  getAllAgentTemplates,
  deleteAgent,
  createAgent,
  getVoices,
  getExperiments,
  deleteExperiment,
  createOrUpdateExperiment,
  getAgentVersions,
  runCodeBlock,
  uploadScenarioFiles,
  duplicateAgent,
} from './actions';
import {
  AgentType,
  AgentFilter,
  AgentVoicesFilter,
  ExperimentStatus,
  Experiment,
  GetExperimentsResponse,
  Agent,
  AgentVersionResponse,
  AgentVersionsResponse,
} from './types';
import { toast } from 'sonner';
import { DEFAULT_AGENTS_TABLE_FILTER } from './constants';
import { useDebounceAccessToken } from '@/hooks/auth/debounceAccessToken';
import { ImportItemKind } from './types';
import { useActiveTeamHeader } from '@/hooks/useTeams';

export const QUERY_KEYS = {
  AGENTS: 'agents.list',
  EXPERIMENTS: 'experiments.list',
  AGENT_VERSIONS: 'agent.versions',
} as const;

// Hook for fetching all agents with pagination
export const useAgents = (filter: AgentFilter = DEFAULT_AGENTS_TABLE_FILTER) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debouncedToken = useDebounceAccessToken(accessToken);
  const activeTeamId = useActiveTeamHeader();
  return useQuery({
    queryKey: [QUERY_KEYS.AGENTS, debouncedToken, filter, activeTeamId],
    queryFn: async () => {
      if (!debouncedToken) return null;
      return getAllAgentTemplates(debouncedToken, { ...filter, team_id: activeTeamId });
    },
    placeholderData: (prev) => prev,
  });
};

// Hook for deleting an agent
export const useDeleteAgent = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const queryClient = useQueryClient();
  const activeTeamId = useActiveTeamHeader();

  return useMutation({
    mutationFn: async (agentId: string) => {
      if (!accessToken) throw new Error('No access token');

      // Add artificial delay
      await new Promise((resolve) => setTimeout(resolve, 2000));

      return deleteAgent(accessToken, agentId, activeTeamId);
    },
    onSuccess: () => {
      // Invalidate the agents query to trigger a refetch
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.AGENTS],
        exact: false,
      });
    },
  });
};

// Hook for creating an agent
export const useCreateAgent = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const queryClient = useQueryClient();
  const activeTeamId = useActiveTeamHeader();

  return useMutation({
    mutationFn: async ({
      agentType,
      name,
      fullName,
      description,
      documents = [],
    }: {
      agentType: AgentType;
      name: string;
      fullName: string;
      description: string;
      documents?: File[];
    }) => {
      if (!accessToken) throw new Error('No access token');

      // Add artificial delay
      await new Promise((resolve) => setTimeout(resolve, 2000));

      return createAgent({
        accessToken: accessToken,
        agent_type: agentType,
        name: name,
        fullName: fullName,
        description: description,
        documents: documents,
        teamId: activeTeamId,
      });
    },
    onSuccess: (newAgent) => {
      queryClient.invalidateQueries({ queryKey: [QUERY_KEYS.AGENTS] });
    },
  });
};

// Hook for getting available agent voices
export const useGetAgentVoices = (filter: AgentVoicesFilter) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debouncedToken = useDebounceAccessToken(accessToken);

  return useQuery({
    queryKey: [QUERY_KEYS.AGENTS, debouncedToken, filter],
    queryFn: async () => {
      if (!accessToken) throw new Error('No access token');

      return getVoices(accessToken, filter);
    },
    placeholderData: (prev) => prev,
  });
};

// Hook for fetching all experiments
export const useExperiments = (agent_template_id: string) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debouncedToken = useDebounceAccessToken(accessToken);

  return useQuery({
    queryKey: [QUERY_KEYS.EXPERIMENTS, agent_template_id],
    queryFn: async () => {
      if (!debouncedToken) return null;
      return getExperiments(debouncedToken, agent_template_id);
    },
    placeholderData: (prev) => prev,
  });
};

// Hook for deleting an experiment
export const useDeleteExperiment = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debouncedToken = useDebounceAccessToken(accessToken);
  const activeOrgId = useAtomValue(activeOrgIdAtom);
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (experimentId: string) => {
      if (!debouncedToken) throw new Error('No access token');

      // Add artificial delay
      await new Promise((resolve) => setTimeout(resolve, 2000));

      return deleteExperiment(debouncedToken, experimentId);
    },
    onMutate: async (experimentId) => {
      // Cancel any outgoing refetches
      await queryClient.cancelQueries({
        queryKey: [QUERY_KEYS.EXPERIMENTS],
        exact: false,
      });

      // Snapshot the previous value
      const previousExperiments = queryClient.getQueryData<GetExperimentsResponse>([
        QUERY_KEYS.EXPERIMENTS,
        activeOrgId,
      ]);

      // Optimistically update the experiments
      if (previousExperiments) {
        const updatedExperiments = {
          ...previousExperiments,
          active_experiments: previousExperiments.active_experiments.filter(
            (exp) => exp.id !== experimentId,
          ),
          inactive_experiments: previousExperiments.inactive_experiments.filter(
            (exp) => exp.id !== experimentId,
          ),
        };

        queryClient.setQueryData([QUERY_KEYS.EXPERIMENTS, activeOrgId], updatedExperiments);
      }

      return { previousExperiments };
    },
    onError: (err, experimentId, context) => {
      // Revert to the previous value on error
      if (context?.previousExperiments) {
        queryClient.setQueryData(
          [QUERY_KEYS.EXPERIMENTS, activeOrgId],
          context.previousExperiments,
        );
      }
    },
    onSettled: () => {
      // Invalidate the experiments query to trigger a refetch
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.EXPERIMENTS],
        exact: false,
      });
    },
  });
};

// Hook for creating an agent
export const useCreateOrUpdateExperiment = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debouncedToken = useDebounceAccessToken(accessToken);
  const activeOrgId = useAtomValue(activeOrgIdAtom);
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async ({ experiment, fullName }: { experiment: Experiment; fullName: string }) => {
      if (!debouncedToken) throw new Error('No access token');
      return createOrUpdateExperiment(debouncedToken, experiment, fullName);
    },
    onMutate: async ({ experiment: newExperiment }) => {
      // Cancel any outgoing refetches
      await queryClient.cancelQueries({
        queryKey: [QUERY_KEYS.EXPERIMENTS],
        exact: false,
      });

      // Snapshot the previous value
      const previousExperiments = queryClient.getQueryData<GetExperimentsResponse>([
        QUERY_KEYS.EXPERIMENTS,
        activeOrgId,
      ]);

      // Optimistically update the experiments
      if (previousExperiments) {
        const isActive = newExperiment.status === ExperimentStatus.RUNNING;
        const isExisting = newExperiment.id !== '';

        if (isExisting) {
          // Update existing experiment
          const updatedExperiments = {
            ...previousExperiments,
            active_experiments: isActive
              ? previousExperiments.active_experiments.map((exp: Experiment) =>
                  exp.id === newExperiment.id ? newExperiment : exp,
                )
              : previousExperiments.active_experiments.filter(
                  (exp: Experiment) => exp.id !== newExperiment.id,
                ),
            inactive_experiments: !isActive
              ? previousExperiments.inactive_experiments.map((exp: Experiment) =>
                  exp.id === newExperiment.id ? newExperiment : exp,
                )
              : previousExperiments.inactive_experiments.filter(
                  (exp: Experiment) => exp.id !== newExperiment.id,
                ),
          };

          queryClient.setQueryData([QUERY_KEYS.EXPERIMENTS, activeOrgId], updatedExperiments);
        } else {
          // Add new experiment
          const updatedExperiments = {
            ...previousExperiments,
            active_experiments: isActive
              ? [...previousExperiments.active_experiments, newExperiment]
              : previousExperiments.active_experiments,
            inactive_experiments: !isActive
              ? [...previousExperiments.inactive_experiments, newExperiment]
              : previousExperiments.inactive_experiments,
          };

          queryClient.setQueryData([QUERY_KEYS.EXPERIMENTS, activeOrgId], updatedExperiments);
        }
      }

      return { previousExperiments };
    },
    onError: (err, newExperiment, context) => {
      // Revert to the previous value on error
      if (context?.previousExperiments) {
        queryClient.setQueryData(
          [QUERY_KEYS.EXPERIMENTS, activeOrgId],
          context.previousExperiments,
        );
      }
    },
    onSettled: () => {
      // Invalidate both experiments and agent versions queries
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.EXPERIMENTS],
        exact: false,
      });
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.AGENT_VERSIONS],
        exact: false,
      });
    },
  });
};

// Hook for fetching agent versions
export const useAgentVersions = (
  agentTemplateId: string | undefined,
  page: number,
  ticketMedium?: string,
) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debouncedToken = useDebounceAccessToken(accessToken);

  return useQuery<AgentVersionsResponse | null>({
    queryKey: [QUERY_KEYS.AGENT_VERSIONS, agentTemplateId, page, ticketMedium],
    queryFn: async () => {
      if (!debouncedToken || !agentTemplateId) return null;
      const response = await getAgentVersions({
        accessToken: debouncedToken,
        agent_template_id: agentTemplateId,
        page: page,
        include_ticket_counts: true,
        ticket_medium: ticketMedium,
      });
      // Return agents and pagination with version as-is from backend (number | null)
      return {
        agents:
          response?.agents?.map((version: AgentVersionResponse) => ({
            ...version,
            version: version?.version,
          })) || [],
        pagination: response.pagination,
      };
    },
    // Prevent query from running until we have valid token and agentTemplateId
    enabled: !!debouncedToken && !!agentTemplateId,
    placeholderData: (prev) => prev,
  });
};

// Hook for running code block
export const useRunCodeBlock = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debouncedToken = useDebounceAccessToken(accessToken);

  return useMutation({
    mutationFn: async ({
      activeCodeBlock,
      selectedAgent,
      testInput,
    }: {
      activeCodeBlock: string;
      selectedAgent: Agent;
      testInput: any;
    }) => {
      if (!debouncedToken) throw new Error('No access token');
      return runCodeBlock(debouncedToken, activeCodeBlock, testInput, selectedAgent);
    },
  });
};

// Hook for uploading scenario files
export const useUploadScenarioFiles = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debouncedToken = useDebounceAccessToken(accessToken);

  return useMutation({
    mutationFn: async ({
      files,
      agentId,
      name,
      kind,
    }: {
      files: File[];
      agentId: string;
      name: string;
      kind: ImportItemKind;
    }) => {
      if (!debouncedToken) throw new Error('No access token');
      return uploadScenarioFiles(debouncedToken, files, agentId, name, kind);
    },
  });
};

// Hook for duplicating an agent
export const useDuplicateAgent = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debouncedToken = useDebounceAccessToken(accessToken);
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async ({
      agentId,
      fullName,
      agentType,
      name,
    }: {
      agentId: string;
      fullName: string;
      agentType: AgentType;
      name: string;
    }) => {
      if (!debouncedToken) throw new Error('No access token');
      return duplicateAgent(debouncedToken, agentId, fullName, agentType, name);
    },
    onSuccess: (newAgent) => {
      // Invalidate the agents query to trigger a refetch
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.AGENTS],
        exact: false,
      });
      toast.success('Agent duplicated successfully');
    },
    onError: (error) => {
      toast.error(error.message || 'Failed to duplicate agent');
    },
  });
};
