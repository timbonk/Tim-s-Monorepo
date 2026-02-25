import { SERVER_ROUTES } from '@/app/routes';
import { Chart, DashboardChart, DashboardData } from '@/app/utils/charts';
import { OrgConfigs } from '@/types/auth';
import { Layout } from 'react-grid-layout';
import { TicketMedium, ViewChartFilter, GlobalTicketFilter } from './types';
import { ChartFormData, ChartType } from '../custom_fields/components/dialogs/types';
import { Percentile } from '../custom_fields/components/dialogs/CreateDashboardItemDialog';
import { getAuthHeaders } from '@/lib/api-headers';

export const getAccountConfigs = async (
  accessToken: string,
  teamId?: string,
): Promise<OrgConfigs> => {
  const response = await fetch(SERVER_ROUTES.ACCOUNTS.GET_CONFIGS, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify({ team_id: teamId }),
  });

  const data = await response.json();
  return data;
};

export const getCharts = async (
  accessToken: string,
  globalTicketFilter: GlobalTicketFilter,
  dashboardViewId: string,
  teamId?: string,
): Promise<DashboardData> => {
  const body = {
    filter: globalTicketFilter,
    view_id: dashboardViewId,
    team_id: teamId,
  };

  const response = await fetch(SERVER_ROUTES.ANALYTICS.GET_DASHBOARD_VIEW_WITH_DATA, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(body),
  });

  const data = await response.json();
  return data;
};

export const updateDashboardViewLayout = async (
  accessToken: string,
  viewId: string,
  layouts: { [key: string]: Layout[] },
): Promise<void> => {
  const response = await fetch(SERVER_ROUTES.ANALYTICS.UPDATE_DASHBOARD_VIEW_LAYOUT, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify({
      view_id: viewId,
      layout: layouts,
    }),
  });

  if (!response.ok) {
    throw new Error('Failed to save layout');
  }

  return response.json();
};

interface UpdateDashboardViewNameArgsIface {
  accessToken: string;
  viewId: string;
  name: string;
  teamId?: string;
  chartFilters?: ViewChartFilter[];
}

export const updateDashboardViewName = async (
  args: UpdateDashboardViewNameArgsIface,
): Promise<{ message: string; view_id: string; name: string }> => {
  const { accessToken, viewId, name, teamId, chartFilters } = args;
  const body: {
    view_id: string;
    name: string;
    team_id?: string;
    chart_filters?: ViewChartFilter[];
  } = {
    view_id: viewId,
    name: name,
  };

  if (teamId) {
    body.team_id = teamId;
  }

  if (chartFilters !== undefined) {
    body.chart_filters = chartFilters;
  }

  const response = await fetch(SERVER_ROUTES.ANALYTICS.UPDATE_DASHBOARD_VIEW, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.error || 'Failed to update view name');
  }

  return response.json();
};

interface CreateDashboardViewArgsIface {
  accessToken: string;
  name: string;
  ticketMedium: TicketMedium;
  chartFilters?: ViewChartFilter[];
  teamId?: string;
}

export const createDashboardView = async (
  args: CreateDashboardViewArgsIface,
): Promise<{
  id: string;
  name: string;
  ticket_medium: string;
  team_id: string | null;
  chart_filters: Array<{ field: string; values: string[] }>;
  created_at: string;
}> => {
  const { accessToken, name, ticketMedium, chartFilters, teamId } = args;
  const body: {
    name: string;
    ticket_medium: TicketMedium;
    chart_filters?: ViewChartFilter[];
    team_id?: string;
  } = {
    name: name,
    ticket_medium: ticketMedium,
  };

  if (chartFilters !== undefined) {
    body.chart_filters = chartFilters;
  }

  if (teamId) {
    body.team_id = teamId;
  }

  const response = await fetch(SERVER_ROUTES.ANALYTICS.CREATE_DASHBOARD_VIEW, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.error || 'Failed to create dashboard view');
  }

  return response.json();
};

export const getAvailableChartFieldsAndData = async (
  accessToken: string,
  ticketMedium: TicketMedium,
  teamId?: string,
): Promise<ChartFormData> => {
  const body = {
    ticket_medium: ticketMedium,
    team_id: teamId,
  };

  const response = await fetch(SERVER_ROUTES.ANALYTICS.GET_AVAILABLE_CHART_FIELDS_AND_DATA, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(body),
  });

  const data = await response.json();
  return data;
};

export type Position = Pick<Layout, 'h' | 'w' | 'x' | 'y'>;

export interface CreateOrUpdateChartBody {
  view_id: string;
  chart_type: ChartType | Percentile;
  chart_id?: string; // Optional for creating a new chart
  title: string;
  position: Position;
  is_show_legend?: boolean;
  is_show_prior_period?: boolean;
  metric_types?: string[]; // TODO: Implement
  filters: {
    field: string;
    values?: string[];
  }[];
}

export const createOrUpdateChart = async (
  accessToken: string,
  chart: CreateOrUpdateChartBody,
): Promise<DashboardData[]> => {
  try {
    const response = await fetch(SERVER_ROUTES.ANALYTICS.CREATE_OR_UPDATE_DASHBOARD_CHART, {
      method: 'POST',
      headers: getAuthHeaders({ accessToken: accessToken }),
      body: JSON.stringify(chart),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || 'Failed to create or update chart');
    }

    const data = await response.json();
    return data;
  } catch (error) {
    console.error('Error in creating or update chart:', error);
    throw error;
  }
};

export const deleteChart = async (
  accessToken: string,
  chart_id: string,
): Promise<{ message: string }> => {
  try {
    const response = await fetch(SERVER_ROUTES.ANALYTICS.DELETE_DASHBOARD_CHART, {
      method: 'POST',
      headers: getAuthHeaders({ accessToken: accessToken }),
      body: JSON.stringify({
        chart_id: chart_id,
      }),
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.error || 'Failed to delete chart');
    }

    const data = await response.json();
    return data;
  } catch (error) {
    console.error('Error in deleting chart:', error);
    throw error;
  }
};

export const getDashboardChartPreview = async (
  accessToken: string,
  ticketMedium: TicketMedium,
  chart: CreateOrUpdateChartBody,
  globalTicketFilter?: GlobalTicketFilter,
): Promise<{ chart: Chart }> => {
  const body = {
    filter: globalTicketFilter,
    ...chart,
  };

  const response = await fetch(SERVER_ROUTES.ANALYTICS.GET_DASHBOARD_CHART_PREVIEW, {
    method: 'POST',
    headers: getAuthHeaders({ accessToken: accessToken }),
    body: JSON.stringify(body),
  });

  const data = await response.json();
  return data;
};
