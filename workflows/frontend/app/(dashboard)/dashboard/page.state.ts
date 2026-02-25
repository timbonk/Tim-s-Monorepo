// Actions
import {
  createOrUpdateChart,
  CreateOrUpdateChartBody,
  deleteChart,
  getAccountConfigs,
  getAvailableChartFieldsAndData,
  getCharts,
  getDashboardChartPreview,
  updateDashboardViewLayout,
} from './actions';
import { GlobalTicketFilter, TicketMedium } from './types';
import { useDebounceAccessToken } from '@/hooks/auth/debounceAccessToken';
import { useActiveTeamHeader } from '@/hooks/useTeams';
import { activeOrgTokenAtom, orgConfigsAtom } from '@/jotai/auth';
import { globalTicketFilterAtom } from '@/jotai/dashboard';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useAtomValue } from 'jotai';
import { useMemo, useRef, useCallback } from 'react';
import { useTimezone } from '@/hooks/use-timezone';
import { Layout } from 'react-grid-layout';
import { debounce } from 'lodash-es';
import { Chart, DashboardData } from '@/app/utils/charts';
import { useDebouncedValue } from '../utils';

// Query keys are unique identifiers for cached data
// Include all API dependencies (params, filters, etc) in the key array
const QUERY_KEYS = {
  ACCOUNTS: 'account.configs',
  DASHBOARD_CHARTS: 'dashboard.charts',
  CHART_FIELDS: 'chart.fields', // Added unique key for chart fields
  TICKETS_TABLE: 'tickets.table',
  VOICE_RECORDINGS: 'voice-recordings',
  DASHBOARD_CHART_PREVIEW: 'dashboard.chart.preview',
} as const;

export const useConfigs = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();
  const queryKey = [QUERY_KEYS.ACCOUNTS, accessToken, activeTeamId]; // Refetch on team change

  return useQuery({
    queryKey, // Unique key for caching
    queryFn: async () => {
      if (!accessToken) throw new Error('No access token available');
      const result = await getAccountConfigs(accessToken as string, activeTeamId);
      return result;
    },
  });
};

export const useDashboardViewsWithData = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const orgConfigs = useAtomValue(orgConfigsAtom);
  const globalTicketFilter = useAtomValue<GlobalTicketFilter>(globalTicketFilterAtom);
  const activeTeamId = useActiveTeamHeader();
  const debouncedToken = useDebounceAccessToken(accessToken);
  const timezone = useTimezone();

  // Stringify relevant parts of the filter to create a stable dependency
  const filterKey = useMemo(
    () =>
      JSON.stringify({
        time_range: {
          lookback: globalTicketFilter.time_range.lookback,
          start_time: globalTicketFilter.time_range.start_time,
        },
        ticket_medium: globalTicketFilter.ticket_medium,
        team_id: activeTeamId,
        globalTicketFilter,
        debouncedToken,
      }),
    [globalTicketFilter, debouncedToken, activeTeamId],
  );

  const queryKey = [
    QUERY_KEYS.DASHBOARD_CHARTS,
    filterKey,
    globalTicketFilter.selected_agent_template_id,
  ];

  const {
    data,
    isLoading: reactQueryIsLoading,
    isFetching,
    error,
    refetch,
    isPlaceholderData,
  } = useQuery({
    queryKey,
    queryFn: async () => {
      if (!accessToken) throw new Error('No access token available');

      const ticketMedium =
        globalTicketFilter.ticket_medium === TicketMedium.VOICE &&
        orgConfigs.ticket_mediums?.includes(TicketMedium.VOICE)
          ? TicketMedium.VOICE
          : globalTicketFilter.ticket_medium === TicketMedium.CHAT &&
              orgConfigs.ticket_mediums?.includes(TicketMedium.CHAT)
            ? TicketMedium.CHAT
            : globalTicketFilter.ticket_medium === TicketMedium.EMAIL &&
                orgConfigs.ticket_mediums?.includes(TicketMedium.EMAIL)
              ? TicketMedium.EMAIL
              : null;

      if (!ticketMedium) throw new Error('Invalid ticket medium');

      // Find view ID, validating it matches the current medium if it exists in config
      let dashboardViewId = globalTicketFilter?.dashboard_view_id;
      const allViews = orgConfigs?.dashboard_views || [];
      const viewConfig = allViews.find((v) => v.id === dashboardViewId);

      if (!dashboardViewId || (viewConfig && viewConfig.ticket_medium !== ticketMedium)) {
        const viewsForMedium = allViews.filter((v) => v.ticket_medium === ticketMedium);
        dashboardViewId =
          viewsForMedium.find((v) => v.name === 'Operations')?.id || viewsForMedium[0]?.id || '';
      }
      dashboardViewId = dashboardViewId || '';

      // Validate and adjust time range
      const now = Date.now();
      let adjustedFilter = { ...globalTicketFilter };

      // If end_time is beyond now, set it to now
      if (adjustedFilter.time_range.end_time > now) {
        adjustedFilter.time_range.end_time = now;
      }

      // If not a custom lookback, adjust start_time based on lookback
      if (adjustedFilter.time_range.lookback && adjustedFilter.time_range.lookback !== 'custom') {
        const lookbackMap: Record<string, number> = {
          last1hour: 60 * 60 * 1000,
          last6hours: 6 * 60 * 60 * 1000,
          last1day: 24 * 60 * 60 * 1000,
          last1week: 7 * 24 * 60 * 60 * 1000,
          last1month: 30 * 24 * 60 * 60 * 1000,
        };

        const lookbackMs = lookbackMap[adjustedFilter.time_range.lookback];
        if (lookbackMs) {
          adjustedFilter.time_range.start_time = adjustedFilter.time_range.end_time - lookbackMs;
        }
      }

      // Fetch charts for the selected view
      const charts = await getCharts(accessToken, adjustedFilter, dashboardViewId, activeTeamId);
      return charts;
    },
    placeholderData: (previousData) => {
      // Only keep previous data if we are still on the same view (id)
      // This prevents showing old charts when switching views, but keeps data when filtering
      if (previousData && previousData.id === globalTicketFilter.dashboard_view_id) {
        return previousData;
      }
      return undefined;
    },
    staleTime: 30 * 1000,
    refetchOnWindowFocus: true,
    retry: 2,
    retryDelay: 1000,
    enabled: !!accessToken,
  });

  // Calculate the desired isLoading state (loading, no data, OR filters changed)
  const isLoading = useMemo(() => {
    return reactQueryIsLoading || !data;
  }, [reactQueryIsLoading, data]);

  return {
    data,
    timezone,
    isLoading,
    isFetching,
    error,
    refetch,
  };
};

export const useSaveLayout = (dashboardViewId: string, isEditMode: boolean) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const previousLayout = useRef<string>('');

  const { mutate: saveLayout } = useMutation({
    mutationFn: async (layouts: { [key: string]: Layout[] }) => {
      if (!accessToken) throw new Error('No access token available');
      if (!dashboardViewId) throw new Error('No dashboard view ID provided');
      if (!isEditMode) throw new Error('Edit mode is disabled');

      // Convert layout to string for comparison
      const layoutString = JSON.stringify(layouts);

      // Only update if layout has actually changed
      if (layoutString !== previousLayout.current) {
        previousLayout.current = layoutString;
        return updateDashboardViewLayout(accessToken, dashboardViewId, layouts);
      }
    },
    onError: (error) => {
      console.error('Error saving layout:', error);
    },
  });

  // Debounced saveLayout to only executes every 5 seconds
  const debouncedSaveLayout = useCallback(
    debounce((layouts: { [key: string]: Layout[] }) => {
      if (!dashboardViewId) return;
      saveLayout(layouts);
    }, 1000),
    [dashboardViewId, saveLayout],
  );

  return { saveLayout: debouncedSaveLayout };
};

export const useGetAvailableChartFieldsAndData = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();
  const globalTicketFilter = useAtomValue<GlobalTicketFilter>(globalTicketFilterAtom);
  const debouncedToken = useDebounceAccessToken(accessToken);

  // Stringify relevant parts of the filter to create a stable dependency
  const ticketMedium = globalTicketFilter.ticket_medium;
  const filterKey = useMemo(
    () =>
      JSON.stringify({
        ticket_medium: ticketMedium,
        debouncedToken,
        activeTeamId,
      }),
    [ticketMedium, debouncedToken, activeTeamId],
  );

  const queryKey = [QUERY_KEYS.CHART_FIELDS, filterKey]; // Use unique key

  const {
    data,
    isLoading: reactQueryIsLoading,
    isFetching,
    error,
    refetch,
  } = useQuery({
    queryKey,
    queryFn: async () => {
      if (!accessToken) throw new Error('No access token available');

      const charts = await getAvailableChartFieldsAndData(accessToken, ticketMedium, activeTeamId);
      return charts;
    },
  });

  // Calculate the desired isLoading state (loading, no data, OR filters changed)
  const isLoading = useMemo(() => {
    return reactQueryIsLoading || !data || isFetching;
  }, [reactQueryIsLoading, data, isFetching]);

  return {
    data,
    isLoading,
    isFetching,
    error,
    refetch,
  };
};

// Hook for creating an agent
export const useCreateOrUpdateChart = () => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debouncedToken = useDebounceAccessToken(accessToken);

  return useMutation({
    mutationFn: async (chart: CreateOrUpdateChartBody) => {
      if (!debouncedToken) throw new Error('No access token');
      return createOrUpdateChart(debouncedToken, chart);
    },
    onSettled: () => {
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.DASHBOARD_CHARTS],
        exact: false,
      });
    },
  });
};

// Hook for deleting an experiment
export const useDeleteChart = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debouncedToken = useDebounceAccessToken(accessToken);
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: async (chartId: string) => {
      if (!debouncedToken) throw new Error('No access token');

      return deleteChart(debouncedToken, chartId);
    },
    onMutate: async () => {
      await queryClient.cancelQueries({
        queryKey: [QUERY_KEYS.DASHBOARD_CHARTS],
        exact: false,
      });
    },
    onSettled: () => {
      // Invalidate the experiments query to trigger a refetch
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.DASHBOARD_CHARTS],
        exact: false,
      });
    },
  });
};

export const useDashboardChartPreview = (chart: CreateOrUpdateChartBody | null | undefined) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debouncedToken = useDebounceAccessToken(accessToken);
  const globalTicketFilter = useAtomValue<GlobalTicketFilter>(globalTicketFilterAtom);
  const ticketMedium = globalTicketFilter.ticket_medium;

  const debouncedChart = useDebouncedValue(chart, 500);
  const chartKey = useMemo(
    () => (debouncedChart ? JSON.stringify(debouncedChart) : 'null'),
    [debouncedChart],
  );

  const queryKey = useMemo(
    () => [QUERY_KEYS.DASHBOARD_CHART_PREVIEW, debouncedToken, globalTicketFilter, chartKey],
    [debouncedToken, globalTicketFilter, chartKey],
  );

  return useQuery<{ chart: Chart }, Error>({
    queryKey,
    queryFn: async () => {
      if (!debouncedToken) throw new Error('No access token available');
      if (!ticketMedium) throw new Error('Ticket medium is required for preview');
      if (!debouncedChart) throw new Error('Chart configuration is required for preview');
      return getDashboardChartPreview(
        debouncedToken,
        ticketMedium,
        debouncedChart,
        globalTicketFilter,
      );
    },
    enabled: !!debouncedToken && !!ticketMedium && !!debouncedChart,
  });
};
