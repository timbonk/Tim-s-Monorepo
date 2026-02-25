// Actions
import { useDebounceAccessToken } from '@/hooks/auth/debounceAccessToken';
import { getInsightRuns } from './actions';
import { activeOrgIdAtom, activeOrgTokenAtom } from '@/jotai/auth';
import { useQuery } from '@tanstack/react-query';
import { useAtomValue } from 'jotai';
import { insightsTicketFilterAtom } from '@/jotai/insights';
import { globalTicketFilterAtom } from '@/jotai/dashboard';
import { GetInsightsResponse, TicketMedium, SortBy, SortOrder } from './types';
import { getTickets } from '../tickets/actions';
import { DEFAULT_TICKETS_TABLE_FILTER } from '../dashboard/constants';
import { DateRangeValue } from '@/components/ui/date-range-picker';
import { TicketFilter } from '../dashboard/types';
import { useTimezone } from '@/hooks/use-timezone';
import { getOrgInsights } from './actions';
import { OrgInsightItem } from './types';
import { useActiveTeamHeader } from '@/hooks/useTeams';

// Query keys are unique identifiers for cached data
// Include all API dependencies (params, filters, etc) in the key array
const QUERY_KEYS = {
  INSIGHTS: 'insights',
  INSIGHT_TICKETS: 'insight.tickets',
  ORG_INSIGHTS: 'org.insights',
} as const;

export const useInsights = () => {
  const activeOrgId = useAtomValue(activeOrgIdAtom);
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debounceAccessToken = useDebounceAccessToken(accessToken);

  const insightsTicketTableFilter = useAtomValue(insightsTicketFilterAtom);
  const globalTicketFilter = useAtomValue(globalTicketFilterAtom);

  const timezone = useTimezone();
  const activeTeamId = useActiveTeamHeader();

  return useQuery<GetInsightsResponse>({
    queryKey: [
      QUERY_KEYS.INSIGHTS,
      activeOrgId,
      globalTicketFilter.ticket_medium,
      insightsTicketTableFilter.time_period,
      insightsTicketTableFilter.run_id,
      insightsTicketTableFilter.insight_id,
      activeTeamId,
    ],
    queryFn: async () => {
      if (!debounceAccessToken) throw new Error('No access token available');

      const data = await getInsightRuns(debounceAccessToken, activeOrgId ?? undefined, {
        ...insightsTicketTableFilter,
        ticket_medium: globalTicketFilter.ticket_medium,
        tz_str: timezone,
        team_id: activeTeamId,
      });

      return data;
    },
    placeholderData: (prev) => prev,
  });
};

interface UseInsightTicketsArgsIface {
  customer_org_id: string;
  ticketMedium: TicketMedium;
  ticketIds: string[];
  page?: number;
  salesMode?: boolean;
  sortBy?: SortBy;
  sortOrder?: SortOrder;
  itemsPerPage?: number;
}

export const useInsightTickets = (args: UseInsightTicketsArgsIface) => {
  const {
    customer_org_id,
    ticketMedium,
    ticketIds,
    page,
    salesMode,
    sortBy,
    sortOrder,
    itemsPerPage,
  } = { page: 1, salesMode: false, itemsPerPage: 10, ...args };
  const activeOrgId = useAtomValue(activeOrgIdAtom);
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debounceAccessToken = useDebounceAccessToken(accessToken);

  const timezone = useTimezone();

  return useQuery({
    queryKey: [
      QUERY_KEYS.INSIGHT_TICKETS,
      activeOrgId,
      ticketMedium,
      ticketIds,
      page,
      salesMode,
      sortBy,
      sortOrder,
      itemsPerPage,
    ],
    queryFn: async () => {
      if (!debounceAccessToken) throw new Error('No access token available');

      // When sales mode is active and no ticket IDs, fetch by medium only
      const fetchParams: any = {
        ...DEFAULT_TICKETS_TABLE_FILTER,
        customer_org_id: customer_org_id,
        ticket_medium: ticketMedium,
        page,
        items_per_page: itemsPerPage,
        sort_by: sortBy,
        sort_order: sortOrder,
        time_range: {
          start_time: Date.now() - 90 * 24 * 60 * 60 * 1000, // 90 days ago
          end_time: Date.now(),
          timezone: timezone,
          lookback: DateRangeValue.LAST_1_MONTH,
        },
      };

      // Only add conversation_ids if we have ticket IDs and not in sales mode
      if (!salesMode && ticketIds.length > 0) {
        fetchParams.conversation_ids = ticketIds;
      }

      fetchParams.include_full_details = false;

      const data = await getTickets(debounceAccessToken, fetchParams);

      return {
        tickets: data?.tickets || [],
        pagination: data?.pagination,
      };
    },
    // Enable query if we have ticket IDs OR if we're in sales mode
    enabled: ticketIds.length > 0 || salesMode,
  });
};

// ---------------------------------------------------------------------------
// Fetch active Insight definitions for the organisation
// ---------------------------------------------------------------------------

export const useOrgInsights = () => {
  const activeOrgId = useAtomValue(activeOrgIdAtom);
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debounceAccessToken = useDebounceAccessToken(accessToken);
  const globalTicketFilter = useAtomValue(globalTicketFilterAtom);
  const activeTeamId = useActiveTeamHeader();

  const ticketMedium = globalTicketFilter.ticket_medium;

  return useQuery<OrgInsightItem[]>({
    queryKey: [QUERY_KEYS.ORG_INSIGHTS, activeOrgId, ticketMedium, activeTeamId],
    queryFn: async () => {
      if (!debounceAccessToken) throw new Error('No access token available');

      return await getOrgInsights(
        debounceAccessToken,
        activeOrgId ?? undefined,
        ticketMedium,
        activeTeamId,
      );
    },
    placeholderData: (prev) => prev,
    staleTime: 5 * 60 * 1000, // Consider data fresh for 5 minutes to reduce refetches
  });
};
