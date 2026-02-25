import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { useActiveTeamHeader } from '@/hooks/useTeams';
import { createDomain, getDomain, listDomains, verifyDomain, deleteDomain } from '@/api/domains';
import { listEmailRoutes, upsertEmailRoute, deleteEmailRoute } from '@/api/email-routing';
import { getAllAgentTemplates, getAgentVersions } from '@/app/(dashboard)/agents/actions';
import { DEFAULT_AGENTS_TABLE_FILTER } from '@/app/(dashboard)/agents/constants';
import { AgentType, AgentVersionsResponse } from '@/app/(dashboard)/agents/types';
import type {
  Domain,
  DomainDeleteResponse,
  EmailRoute,
  EmailRoutesResponse,
  CreateEmailRoutePayload,
} from '@/app/(dashboard)/external/domains/types';
import { toast } from 'sonner';

const QUERY_KEYS = {
  DOMAINS: 'resend.domains',
  DOMAIN_DETAIL: 'resend.domain_detail',
  EMAIL_ROUTES: 'email.routes',
  MULTI_MODAL_AGENTS: 'multimodal.agents',
  AGENT_VERSIONS: 'agent.versions',
} as const;

export const useDomains = (teamScoped: boolean) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();
  const teamId = teamScoped ? activeTeamId : undefined;

  const queryKey = [QUERY_KEYS.DOMAINS, accessToken, teamId];

  return useQuery<Domain[]>({
    queryKey,
    queryFn: () => {
      if (!accessToken) throw new Error('No access token');
      return listDomains(accessToken as string, teamId);
    },
    enabled: Boolean(accessToken),
  });
};

export const useCreateDomain = (teamScoped: boolean) => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();
  const teamId = teamScoped ? activeTeamId : undefined;

  return useMutation({
    mutationFn: async ({ name }: { name: string }) => {
      if (!accessToken) throw new Error('No access token');
      return createDomain(accessToken as string, {
        name,
        team_id: teamId || undefined,
        capabilities: { receiving: 'enabled' },
      });
    },
    onSuccess: (data) => {
      toast.success(`Domain ${data.name} created`);
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.DOMAINS, accessToken, teamId],
      });
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.DOMAIN_DETAIL],
      });
    },
    onError: (err: any) => {
      const message = err?.error || err?.message || 'Failed to create domain';
      toast.error(message);
    },
  });
};

export const useVerifyDomain = (teamScoped: boolean) => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();
  const teamId = teamScoped ? activeTeamId : undefined;

  return useMutation({
    mutationFn: async (domainId: string) => {
      if (!accessToken) throw new Error('No access token');
      return verifyDomain(accessToken as string, domainId, teamId);
    },
    onSuccess: (data) => {
      toast.success(`Verification triggered for ${data.name}`);
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.DOMAINS, accessToken, teamId],
      });
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.DOMAIN_DETAIL],
      });
    },
    onError: (err: any) => {
      const message = err?.error || err?.message || 'Failed to verify domain';
      toast.error(message);
    },
  });
};

export const useRefreshDomain = (teamScoped: boolean) => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();
  const teamId = teamScoped ? activeTeamId : undefined;

  return useMutation({
    mutationFn: async (domainId: string) => {
      if (!accessToken) throw new Error('No access token');
      return getDomain(accessToken as string, domainId, teamId);
    },
    onSuccess: (data) => {
      toast.success(`Refreshed ${data.name}`);
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.DOMAINS, accessToken, teamId],
      });
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.DOMAIN_DETAIL],
      });
    },
    onError: (err: any) => {
      const message = err?.error || err?.message || 'Failed to refresh domain';
      toast.error(message);
    },
  });
};

export const useDeleteDomain = (teamScoped: boolean) => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();
  const teamId = teamScoped ? activeTeamId : undefined;

  return useMutation<DomainDeleteResponse, any, string>({
    mutationFn: async (domainId: string) => {
      if (!accessToken) throw new Error('No access token');
      return deleteDomain(accessToken as string, domainId, teamId);
    },
    onSuccess: (resp) => {
      toast.success(`Deleted ${resp.domain.name}`);
      if (resp.warning) toast.warning(resp.warning);
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.DOMAINS, accessToken, teamId],
      });
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.DOMAIN_DETAIL],
      });
    },
    onError: (err: any) => {
      const message = err?.error || err?.message || 'Failed to delete domain';
      toast.error(message);
    },
  });
};

export const useDomainDetail = (domainId?: string | null) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();

  return useQuery<Domain>({
    queryKey: [QUERY_KEYS.DOMAIN_DETAIL, accessToken, domainId, activeTeamId],
    enabled: Boolean(accessToken && domainId),
    queryFn: async () => {
      if (!accessToken || !domainId) {
        throw new Error('Missing access token or domain id');
      }

      try {
        return await getDomain(accessToken as string, domainId);
      } catch (primaryError: any) {
        if (!activeTeamId) {
          throw primaryError;
        }

        // Fallback: try again with the active team id for team-scoped domains
        return await getDomain(accessToken as string, domainId, activeTeamId);
      }
    },
  });
};

// ============================================================================
// Email Routing Hooks
// ============================================================================

interface UseEmailRoutesArgsIface {
  domainId?: string;
  teamId?: string | null;
}

export const useEmailRoutes = (args: UseEmailRoutesArgsIface) => {
  const { domainId, teamId } = args;
  const accessToken = useAtomValue(activeOrgTokenAtom);

  return useQuery<EmailRoutesResponse>({
    queryKey: [QUERY_KEYS.EMAIL_ROUTES, accessToken, teamId, domainId],
    queryFn: async () => {
      if (!accessToken) throw new Error('No access token');
      // Only pass teamId if it's defined (domain is team-scoped)
      return listEmailRoutes({
        accessToken: accessToken as string,
        teamId: teamId || undefined,
        domainId: domainId,
      });
    },
    enabled: Boolean(accessToken),
  });
};

export const useMultiModalAgents = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();

  return useQuery({
    queryKey: [QUERY_KEYS.MULTI_MODAL_AGENTS, accessToken, activeTeamId],
    queryFn: async () => {
      if (!accessToken) throw new Error('No access token');
      const filter = { ...DEFAULT_AGENTS_TABLE_FILTER, team_id: activeTeamId };
      const agents = await getAllAgentTemplates(accessToken as string, filter);
      return agents?.agent_templates?.filter(
        (agent) => agent.agent_type === AgentType.MULTI_MODAL && Boolean(agent.live_agent_id),
      );
    },
    enabled: Boolean(accessToken),
  });
};

export const useAgentVersions = (agentTemplateId?: string) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);

  return useQuery<AgentVersionsResponse>({
    queryKey: [QUERY_KEYS.AGENT_VERSIONS, accessToken, agentTemplateId],
    queryFn: () =>
      getAgentVersions({
        accessToken: accessToken as string,
        agent_template_id: agentTemplateId as string,
        page: 1,
        include_ticket_counts: false,
      }),
    enabled: Boolean(accessToken && agentTemplateId),
  });
};

export const useCreateEmailRoute = (teamScoped: boolean) => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();
  const teamId = teamScoped ? activeTeamId : undefined;

  return useMutation({
    mutationFn: async (payload: CreateEmailRoutePayload) => {
      if (!accessToken) throw new Error('No access token');
      return upsertEmailRoute(accessToken as string, payload, teamId);
    },
    onSuccess: (data) => {
      toast.success(`Email route for ${data.email} saved`);
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.EMAIL_ROUTES],
      });
    },
    onError: (err: any) => {
      const message = err?.error || err?.message || 'Failed to save email route';
      toast.error(message);
    },
  });
};

export const useDeleteEmailRoute = (teamScoped: boolean) => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();
  const teamId = teamScoped ? activeTeamId : undefined;

  return useMutation({
    mutationFn: async (routeId: string) => {
      if (!accessToken) throw new Error('No access token');
      return deleteEmailRoute(accessToken as string, routeId, teamId);
    },
    onSuccess: () => {
      toast.success('Email route deleted');
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.EMAIL_ROUTES],
      });
    },
    onError: (err: any) => {
      const message = err?.error || err?.message || 'Failed to delete email route';
      toast.error(message);
    },
  });
};
