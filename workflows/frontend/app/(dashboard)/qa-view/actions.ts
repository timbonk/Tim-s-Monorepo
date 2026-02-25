import { SERVER_ROUTES } from '@/app/routes';
import { GlobalTicketFilter } from '../dashboard/types';
import { AgentNameOption } from '../tickets/types';
import { getCharts } from '../dashboard/actions';
import { DashboardData } from '@/app/utils/charts';
import { QADashboardViewResponse, QAMetricsResponse } from './types';
import { getAuthHeaders } from '@/lib/api-headers';

export const getQADashboardView = async (
  accessToken: string,
  teamId: string | null,
  ticketMedium: string,
): Promise<QADashboardViewResponse> => {
  const response = await fetch(SERVER_ROUTES.QA.GET_DASHBOARD_VIEW, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify({
      team_id: teamId,
      ticket_medium: ticketMedium,
    }),
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.error || 'Failed to get QA dashboard view');
  }

  return response.json();
};

export const getQADashboardCharts = async (
  accessToken: string,
  globalTicketFilter: GlobalTicketFilter,
  agents: AgentNameOption[] | undefined,
  dashboardViewId: string,
  teamId: string | null,
): Promise<DashboardData> => {
  // Extract agent template IDs from agents array
  // Note: Despite the field name being 'agent_id', it contains agent_template_id values
  const agentTemplateIds = agents?.map((a) => a.agent_id);

  // Merge global and QA-specific filters
  // Charts service expects agent_template_ids
  // Empty array is treated as undefined to show all agents
  const combinedFilter = {
    ...globalTicketFilter,
    agent_template_ids: agentTemplateIds?.length ? agentTemplateIds : undefined,
  };

  return getCharts(accessToken, combinedFilter, dashboardViewId, teamId ?? undefined);
};

export const getQAMetrics = async (
  accessToken: string,
  globalTicketFilter: GlobalTicketFilter,
  agents: AgentNameOption[] | undefined,
  teamId: string | null,
): Promise<QAMetricsResponse> => {
  // Extract agent template IDs from agents array
  // Note: Despite the field name being 'agent_id', it contains agent_template_id values
  const agentTemplateIds = agents?.map((a) => a.agent_id);

  const response = await fetch(SERVER_ROUTES.QA.GET_METRICS, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify({
      team_id: teamId,
      ticket_medium: globalTicketFilter.ticket_medium,
      time_range: globalTicketFilter.time_range,
      agent_template_ids: agentTemplateIds?.length ? agentTemplateIds : undefined,
    }),
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.error || 'Failed to get QA metrics');
  }

  return response.json();
};
