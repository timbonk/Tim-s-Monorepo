import { useQuery } from '@tanstack/react-query';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { GlobalTicketFilter } from '../../dashboard/types';
import { AgentNameOption } from '../../tickets/types';
import { DashboardData } from '@/app/utils/charts';
import { getQADashboardView, getQADashboardCharts, getQAMetrics } from '../actions';
import { QADashboardViewResponse, QAMetricsResponse } from '../types';

export const useQADashboardView = (teamId: string | null, ticketMedium: string) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);

  return useQuery<QADashboardViewResponse>({
    queryKey: ['qa-dashboard-view', teamId, ticketMedium],
    queryFn: async () => {
      if (!accessToken) throw new Error('No access token');
      return getQADashboardView(accessToken, teamId, ticketMedium);
    },
    // teamId can be null for org-level queries, only require accessToken and ticketMedium
    enabled: !!accessToken && !!ticketMedium,
  });
};

export const useQADashboardCharts = (
  dashboardViewId: string | undefined,
  globalTicketFilter: GlobalTicketFilter,
  agents: AgentNameOption[] | undefined,
  teamId: string | null,
) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);

  return useQuery<DashboardData>({
    queryKey: ['qa-dashboard-charts', dashboardViewId, globalTicketFilter, agents, teamId],
    queryFn: async () => {
      if (!accessToken || !dashboardViewId) throw new Error('Missing required data');
      return getQADashboardCharts(accessToken, globalTicketFilter, agents, dashboardViewId, teamId);
    },
    // teamId can be null for org-level queries
    enabled: !!accessToken && !!dashboardViewId,
  });
};

export const useQAMetrics = (
  globalTicketFilter: GlobalTicketFilter,
  agents: AgentNameOption[] | undefined,
  teamId: string | null,
) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);

  return useQuery<QAMetricsResponse>({
    queryKey: ['qa-metrics', globalTicketFilter, agents, teamId],
    queryFn: async () => {
      if (!accessToken) throw new Error('No access token');
      return getQAMetrics(accessToken, globalTicketFilter, agents, teamId);
    },
    // teamId can be null for org-level queries
    enabled: !!accessToken,
  });
};
