import {
  GetInsightsResponse,
  InsightsTicketTableFilter,
  GetInsightRunsResponse,
  CreateInsightPayload,
  CreateInsightResponse,
  OrgInsightItem,
  TicketMedium,
} from './types';
import { SERVER_ROUTES } from '@/app/routes';
import { getAuthHeaders } from '@/lib/api-headers';

export const getInsightRuns = async (
  accessToken: string,
  orgId: string | undefined,
  filter: InsightsTicketTableFilter,
): Promise<GetInsightsResponse> => {
  // New simplified logic – request all runs for the organisation and
  // optionally narrow by ticket medium and/or run_id.

  const body = {
    team_id: filter.team_id,
    filter: {
      ticket_medium: filter.ticket_medium,
      run_id: filter.run_id ?? undefined,
      insight_id: filter.insight_id ?? undefined,
      time_period: filter.time_period,
      timezone: filter.tz_str,
    },
  };

  const response = await fetch(SERVER_ROUTES.ANALYTICS.GET_INSIGHT_RUNS, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    throw new Error(`Failed to fetch insight runs: ${response.status} ${response.statusText}`);
  }

  const data: GetInsightRunsResponse = await response.json();

  const transformedRuns = data.runs.map((runData) => ({
    ...runData,
    org_id: runData.org_id ?? orgId,
  }));

  const selectedRun = filter.run_id
    ? transformedRuns.find((run) => run.id === filter.run_id) || transformedRuns[0]
    : transformedRuns[0] || null;

  return {
    tickets: data.tickets,
    pagination: data.pagination,
    runs: transformedRuns,
    selectedRun,
  };
};

export const createInsightRun = async (
  accessToken: string,
  insight: OrgInsightItem,
): Promise<boolean> => {
  const response = await fetch(SERVER_ROUTES.ANALYTICS.CREATE_INSIGHT_RUN, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(insight),
  });

  if (!response.ok) {
    throw new Error(`Failed to create insight run: ${response.status} ${response.statusText}`);
  }

  return true;
};

export const createInsight = async (
  accessToken: string,
  payload: CreateInsightPayload,
): Promise<CreateInsightResponse> => {
  const response = await fetch(SERVER_ROUTES.ANALYTICS.CREATE_INSIGHT, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(
      `Failed to create insight: ${response.status} ${response.statusText}. ${errorText}`,
    );
  }

  // Return parsed JSON so caller can inspect clarification vs success
  return (await response.json()) as CreateInsightResponse;
};

// Update an existing Insight definition (partial fields)
export const updateInsight = async (
  accessToken: string,
  insightId: string,
  payload: Partial<CreateInsightPayload>,
  teamId?: string,
): Promise<CreateInsightResponse> => {
  const response = await fetch(SERVER_ROUTES.ANALYTICS.UPDATE_INSIGHT(insightId), {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify({ ...(teamId ? { team_id: teamId } : {}), ...payload }),
  });

  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(
      `Failed to update insight: ${response.status} ${response.statusText}. ${errorText}`,
    );
  }

  // Backend may return clarification-needed shape or updated Insight JSON.
  return (await response.json()) as CreateInsightResponse;
};

// Fetch active insights for an organisation
export const getOrgInsights = async (
  accessToken: string,
  orgId: string | undefined,
  ticketMedium: TicketMedium,
  teamId?: string,
): Promise<OrgInsightItem[]> => {
  // Build request body – always include ticket_medium filter
  const requestBody: Record<string, string> = {
    ticket_medium: ticketMedium,
    ...(teamId ? { team_id: teamId } : {}),
  };

  const response = await fetch(SERVER_ROUTES.ANALYTICS.GET_ORG_INSIGHTS, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(requestBody),
  });

  if (!response.ok) {
    throw new Error(`Failed to fetch insights list: ${response.status} ${response.statusText}`);
  }

  const data: { insights: OrgInsightItem[] } = await response.json();

  return orgId ? data.insights.filter((i) => i.org_id === orgId) : data.insights;
};

// New: preview dashboard insights for a specific run with optional filters
export const getDashboardInsightPreview = async (
  accessToken: string,
  params: { run_id: string; intent?: string; sub_intents?: string[] },
): Promise<any> => {
  const response = await fetch(SERVER_ROUTES.ANALYTICS.GET_DASHBOARD_INSIGHTS, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(params),
  });

  if (!response.ok) {
    const text = await response.text();
    throw new Error(`Failed to fetch dashboard insight preview: ${response.status} ${text}`);
  }

  return await response.json();
};
