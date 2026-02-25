// Actions
import { useDebounceAccessToken } from '@/hooks/auth/debounceAccessToken';
import { getJourneys } from './actions';
import { activeOrgIdAtom, activeOrgTokenAtom } from '@/jotai/auth';
import { useQuery } from '@tanstack/react-query';
import { useAtom, useAtomValue } from 'jotai';
import { journeysTicketFilterAtom } from '@/jotai/journeys';
import { globalTicketFilterAtom } from '@/jotai/dashboard';
import { GetJourneysResponse, TicketMedium } from './types';
import { getTickets } from '../tickets/actions';
import { DEFAULT_TICKETS_TABLE_FILTER } from '../dashboard/constants';
import { DateRangeValue } from '@/components/ui/date-range-picker';
import { TicketFilter } from '../dashboard/types';
import { useTimezone } from '@/hooks/use-timezone';
import { updateTimeRangeEndDateToNow } from '@/lib/dates/updateTimeRangeEndDateToNow';
import { useMemo } from 'react';

// Query keys are unique identifiers for cached data
// Include all API dependencies (params, filters, etc) in the key array
const QUERY_KEYS = {
  JOURNEYS: 'journeys',
  JOURNEY_TICKETS: 'journey.tickets',
} as const;

export const useJourneys = () => {
  const activeOrgId = useAtomValue(activeOrgIdAtom);
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debounceAccessToken = useDebounceAccessToken(accessToken);
  const [globalTicketFilter] = useAtom(globalTicketFilterAtom);
  const [journeysTicketTableFilter] = useAtom(journeysTicketFilterAtom);
  const timezone = useTimezone();

  // Update time range to now like tickets table does
  const updatedTimeRange = useMemo(
    () => updateTimeRangeEndDateToNow(globalTicketFilter.time_range),
    [
      globalTicketFilter.time_range.lookback,
      globalTicketFilter.time_range.start_time,
      globalTicketFilter.time_range.end_time,
    ],
  );

  return useQuery({
    queryKey: [
      'journeys',
      activeOrgId,
      globalTicketFilter.ticket_medium,
      updatedTimeRange,
      timezone,
      journeysTicketTableFilter,
    ],
    queryFn: () => {
      // Create filter with updated time range like tickets table
      const filter = {
        ...journeysTicketTableFilter,
        time_range: {
          start_time: updatedTimeRange.start_time,
          end_time: updatedTimeRange.end_time,
          lookback: (updatedTimeRange.lookback || 'last_1_month') as DateRangeValue,
          timezone: updatedTimeRange.timezone,
        },
      };

      return getJourneys(debounceAccessToken || '', activeOrgId || undefined, filter);
    },
    enabled: !!debounceAccessToken && !!activeOrgId,
  });
};

export const useJourneyTickets = (
  customer_org_id: string,
  ticketMedium: TicketMedium,
  ticketIds: string[],
  page: number = 1,
) => {
  const activeOrgId = useAtomValue(activeOrgIdAtom);
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debounceAccessToken = useDebounceAccessToken(accessToken);
  const [journeysTicketTableFilter] = useAtom(journeysTicketFilterAtom);
  const [globalTicketFilter] = useAtom(globalTicketFilterAtom);
  const timezone = useTimezone();

  // Update time range to now like tickets table does
  const updatedTimeRange = useMemo(
    () => updateTimeRangeEndDateToNow(globalTicketFilter.time_range),
    [
      globalTicketFilter.time_range.lookback,
      globalTicketFilter.time_range.start_time,
      globalTicketFilter.time_range.end_time,
    ],
  );

  return useQuery({
    queryKey: [
      QUERY_KEYS.JOURNEY_TICKETS,
      activeOrgId,
      ticketMedium,
      ticketIds,
      page,
      journeysTicketTableFilter,
    ],
    queryFn: async () => {
      if (!debounceAccessToken) throw new Error('No access token available');

      const data = await getTickets(debounceAccessToken, {
        ...DEFAULT_TICKETS_TABLE_FILTER,
        ...journeysTicketTableFilter,
        keywords: journeysTicketTableFilter.keywords
          ? [journeysTicketTableFilter.keywords]
          : undefined,
        ticket_medium: ticketMedium,
        conversation_ids: ticketIds,
        page,
        items_per_page: journeysTicketTableFilter.items_per_page || 10,
        sort_by: journeysTicketTableFilter.sort_by,
        sort_order: journeysTicketTableFilter.sort_order,
        time_range: {
          start_time: updatedTimeRange.start_time,
          end_time: updatedTimeRange.end_time,
          lookback: updatedTimeRange.lookback,
          timezone: timezone,
        },
        include_full_details: false,
      });

      return {
        tickets: data?.tickets || [],
        pagination: data?.pagination,
      };
    },
    enabled: ticketIds.length > 0,
  });
};
