import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import {
  getMobileNumbers,
  deleteMobileNumber,
  getAvailableMobileNumbers,
  updateMobileNumber,
  createWhatsAppSender,
} from './actions';
import { CountryCodes, Providers } from './types';
import { getAgentVersions } from '../agents/actions';
import { getAllAgentTemplates } from '../agents/actions';
import { DEFAULT_AGENTS_TABLE_FILTER } from '../agents/constants';
import {
  AgentType,
  Agent,
  AgentVersionResponse,
  AgentVersionsResponse,
} from '@/app/(dashboard)/agents/types';
import { createMobileNumber } from './actions';
import { useActiveTeamHeader } from '@/hooks/useTeams';

// Query keys for caching
const QUERY_KEYS = {
  MOBILE_NUMBERS: 'mobile.numbers',
  LIVE_AGENTS: 'agents.live',
  AVAILABLE_NUMBERS: 'available.numbers',
  AGENT_VERSIONS: 'agent.versions',
} as const;

// Hook for fetching mobile numbers
export const useMobileNumbers = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();

  const queryKey = [QUERY_KEYS.MOBILE_NUMBERS, accessToken, activeTeamId] as const;

  return useQuery({
    queryKey,
    queryFn: () => {
      if (!accessToken) throw new Error('No access token');
      return getMobileNumbers(accessToken as string, activeTeamId);
    },
  });
};

// Hook for fetching all agents with live versions
// Use this single hook and filter client-side for voice-specific needs
export const useLiveAgents = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();

  const queryKey = [QUERY_KEYS.LIVE_AGENTS, accessToken, activeTeamId] as const;

  return useQuery({
    queryKey,
    queryFn: () => {
      if (!accessToken) throw new Error('No access token');
      const filter = { ...DEFAULT_AGENTS_TABLE_FILTER, team_id: activeTeamId };
      return getAllAgentTemplates(accessToken as string, filter).then((agents) =>
        agents?.agent_templates?.filter((agent) => Boolean(agent.live_agent_id)),
      );
    },
  });
};

// Mutation for creating a new mobile number
export const useCreateMobileNumber = () => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();

  return useMutation({
    mutationFn: async (params: {
      phoneNumber: string;
      agentTemplateId: string;
      agentName: string;
      provider: Providers;
      countryCode: CountryCodes;
      agentId?: string;
      defaultInitializationValues?: Record<string, any>;
      description?: string;
    }) => {
      if (!accessToken) throw new Error('No access token');
      return createMobileNumber({
        accessToken: accessToken,
        mobileNumber: params.phoneNumber,
        agentTemplateId: params.agentTemplateId,
        agentName: params.agentName,
        provider: params.provider,
        countryCode: params.countryCode,
        agentId: params.agentId,
        teamId: activeTeamId,
        defaultInitializationValues: params.defaultInitializationValues,
        description: params.description,
      });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.MOBILE_NUMBERS, accessToken, activeTeamId],
      });
    },
  });
};

// Mutation for deleting mobile numbers
export const useDeleteMobileNumber = () => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();

  return useMutation({
    mutationFn: async ({ numberId, provider }: { numberId: string; provider: Providers }) => {
      if (!accessToken) throw new Error('No access token');
      return deleteMobileNumber(accessToken, numberId, provider, activeTeamId);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.MOBILE_NUMBERS, accessToken, activeTeamId],
      });
    },
  });
};

interface UseAvailableNumbersArgsIface {
  countryCode?: string;
  provider?: Providers;
}

// New hook for available numbers
export const useAvailableNumbers = (args: UseAvailableNumbersArgsIface) => {
  const { countryCode, provider } = args;
  const accessToken = useAtomValue(activeOrgTokenAtom);

  return useQuery({
    queryKey: [QUERY_KEYS.AVAILABLE_NUMBERS, countryCode, provider],
    queryFn: () =>
      getAvailableMobileNumbers(
        accessToken as string,
        countryCode as string,
        provider as Providers,
      ),
    enabled: !!accessToken && !!countryCode && !!provider,
  });
};

// New hook for agent versions
export const useAgentVersions = (agentId?: string) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);

  return useQuery<AgentVersionsResponse>({
    queryKey: [QUERY_KEYS.AGENT_VERSIONS, agentId],
    queryFn: () =>
      getAgentVersions({
        accessToken: accessToken as string,
        agent_template_id: agentId as string,
        page: 1,
        include_ticket_counts: false,
      }),
    enabled: !!accessToken && !!agentId,
  });
};

// Add this mutation
export const useUpdateMobileNumber = () => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();

  return useMutation({
    mutationFn: async ({
      numberId,
      agentTemplateId,
      agentName,
      agentId,
      defaultInitializationValues,
      description,
    }: {
      numberId: string;
      agentTemplateId: string;
      agentName: string;
      agentId?: string;
      defaultInitializationValues?: Record<string, any>;
      description?: string;
    }) => {
      if (!accessToken) throw new Error('No access token');
      return updateMobileNumber({
        accessToken: accessToken,
        mobileNumberId: numberId,
        agentTemplateId: agentTemplateId,
        agentName: agentName,
        agentId: agentId,
        teamId: activeTeamId,
        defaultInitializationValues: defaultInitializationValues,
        description: description,
      });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.MOBILE_NUMBERS, accessToken, activeTeamId],
      });
    },
  });
};

export const useCreateWhatsAppSender = () => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();

  return useMutation({
    mutationFn: async ({
      wabaId,
      phoneNumber,
      profileName,
      agentTemplateId,
    }: {
      wabaId: string;
      phoneNumber: string;
      profileName: string;
      agentTemplateId?: string;
    }) => {
      return createWhatsAppSender({
        accessToken: accessToken as string,
        wabaId: wabaId,
        phoneNumber: phoneNumber,
        profileName: profileName,
        agentTemplateId: agentTemplateId,
        teamId: activeTeamId,
      });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.MOBILE_NUMBERS, accessToken, activeTeamId],
      });
    },
  });
};
