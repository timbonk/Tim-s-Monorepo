import { useEffect, useMemo, useState } from 'react';
import { useQuery, useMutation } from '@tanstack/react-query';
import { useAtomValue } from 'jotai';
import { useSearchParams } from 'next/navigation';
import { useDebounceAccessToken } from '@/hooks/auth/debounceAccessToken';
import { useActiveTeamHeader } from '@/hooks/useTeams';
import { DateRangeValue } from '@/components/ui/date-range-picker';
import { activeOrgTokenAtom, orgConfigsAtom } from '@/jotai/auth';
import {
  ticketsTicketFilterAtom,
  selectedViewIdSyncAtom,
  selectedTicketAtom,
  selectedTicketSetIdAtom,
  trpcEnabledAtom,
} from '@/jotai/tickets';
import { globalTicketFilterAtom, salesModeAtom } from '@/jotai/dashboard';
import { buildLuceneQuery } from './utils/build-lucene-query';
import { GlobalTicketFilter, TicketFilter } from '../dashboard/types';
import { updateTimeRangeEndDateToNow } from '@/lib/dates/updateTimeRangeEndDateToNow';
import { trpc } from '@/lib/trpc/client';
import {
  getTickets,
  getTicketTypes,
  getFilters,
  getVoiceRecordingPresignedURL,
  getVoiceTicketHistory,
  getTicketSetTickets,
  listTicketSets,
  deleteTicketSet,
  getSingleTicketWithFullDetails,
} from './actions';
import { Filters, VoiceTicket, TicketMedium, HallucinationSeverity } from './types';

// Query keys are unique identifiers for cached data
// Include all API dependencies (params, filters, etc) in the key array
const QUERY_KEYS = {
  DASHBOARD_CHARTS: 'dashboard.charts',
  TICKETS_TABLE: 'tickets.table',
  VOICE_RECORDINGS: 'voice-recordings',
  FILTERS: 'filters', // Added for tag operations
  VOICE_TICKET_HISTORY: 'voice.ticket.history',
  TICKET_SETS: 'ticket.sets',
  SINGLE_TICKET_FULL_DETAILS: 'ticket.full.details',
} as const;

export const useTicketTypes = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const ticketFilter = useAtomValue(ticketsTicketFilterAtom);

  const debouncedToken = useDebounceAccessToken(accessToken);

  const queryKey = [QUERY_KEYS.DASHBOARD_CHARTS, debouncedToken, ticketFilter.ticket_medium]; // Refetches whenever accessToken changes

  return useQuery({
    queryKey,
    queryFn: async () => {
      if (!accessToken) throw new Error('No access token available');

      const filter = {
        ...ticketFilter,
        time_range: updateTimeRangeEndDateToNow(ticketFilter.time_range),
      };

      const ticketTypesResult = await getTicketTypes({
        accessToken: accessToken as string,
        timeRange: {
          ...filter?.time_range,
          lookback: filter?.time_range?.lookback || DateRangeValue.LAST_1_MONTH,
        },
        ticketMedium: filter.ticket_medium,
        ticketTypes: filter.ticket_types,
      });

      return ticketTypesResult;
    },
    enabled: !!accessToken,
  });
};

export const useTickets = (options?: { enabled?: boolean }) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const globalTicketFilter = useAtomValue<GlobalTicketFilter>(globalTicketFilterAtom);
  const ticketFilter = useAtomValue(ticketsTicketFilterAtom);
  const selectedTicket = useAtomValue(selectedTicketAtom);
  const orgConfigs = useAtomValue(orgConfigsAtom);
  const selectedTicketsTableViewId = useAtomValue(selectedViewIdSyncAtom);
  const selectedTicketSetId = useAtomValue(selectedTicketSetIdAtom);
  const activeTeamId = useActiveTeamHeader();
  const salesMode = useAtomValue(salesModeAtom);

  const searchParams = useSearchParams();
  const callId = searchParams.get('call_id');
  const conversationId = searchParams.get('conversation_id');

  const debouncedToken = useDebounceAccessToken(accessToken);

  return useQuery({
    queryKey: [
      QUERY_KEYS.TICKETS_TABLE,
      debouncedToken,
      ticketFilter,
      globalTicketFilter,
      selectedTicketsTableViewId,
      selectedTicketSetId,
      activeTeamId,
      salesMode,
    ],
    queryFn: async () => {
      if (!accessToken) throw new Error('No access token available');

      // If a ticket set is selected, use the dedicated endpoint
      if (selectedTicketSetId) {
        const data = await getTicketSetTickets(
          accessToken,
          selectedTicketSetId,
          activeTeamId,
          ticketFilter.page,
          ticketFilter.items_per_page,
        );

        return {
          tickets: data?.tickets || [],
          additional_tickets: data?.additional_tickets || [],
          pagination: data?.pagination,
        };
      }

      // Otherwise, use the regular ticket fetching with filters
      const filter = {
        ...ticketFilter,
        time_range: updateTimeRangeEndDateToNow(globalTicketFilter.time_range),
        sales_mode: salesMode,
      };

      // Apply view-specific filters if a view is selected
      let finalFilter = filter;
      if (selectedTicketsTableViewId && orgConfigs?.tickets_table_views) {
        const selectedView = orgConfigs.tickets_table_views.find(
          (view) => view.id === selectedTicketsTableViewId,
        );

        if (selectedView?.filters && selectedView.filters.length > 0) {
          // Apply view filters by converting them to filter properties
          const viewFilters = selectedView.filters.reduce((acc, viewFilter) => {
            if (!viewFilter.values || viewFilter.values.length === 0) {
              return acc;
            }

            if (viewFilter.field === 'has_human_transcript') {
              const normalized = viewFilter.values[0]?.toLowerCase();
              if (normalized === 'true') {
                acc.has_human_transcript = true;
              } else if (normalized === 'false') {
                acc.has_human_transcript = false;
              }
              return acc;
            }

            (acc as Record<string, unknown>)[viewFilter.field] = viewFilter.values;
            return acc;
          }, {} as Partial<TicketFilter>);

          finalFilter = { ...finalFilter, ...viewFilters };
        }
      }

      // Check if Atlas has provided specific ticket IDs to filter
      const isAtlasFilter = (finalFilter.additional_conversation_ids?.length ?? 0) > 0;

      const data = await getTickets(accessToken, {
        ...finalFilter,
        agents: finalFilter.agents?.map((agent) =>
          typeof agent === 'string' ? { agent_id: '', agent_name: agent } : agent,
        ),
        time_range: isAtlasFilter
          ? {
              // Atlas: Use wide time range to show all tickets
              timezone: finalFilter.time_range.timezone || 'UTC',
              start_time: 0,
              end_time: Date.now(),
              lookback: finalFilter.time_range.lookback || DateRangeValue.LAST_1_MONTH,
            }
          : {
              ...finalFilter.time_range,
              lookback: finalFilter.time_range.lookback || DateRangeValue.LAST_1_MONTH,
            },
        // Atlas uses conversation_ids, URL uses additional_conversation_ids
        conversation_ids: isAtlasFilter ? finalFilter.additional_conversation_ids : undefined,
        additional_conversation_ids: isAtlasFilter
          ? undefined
          : callId
            ? [callId]
            : conversationId
              ? [conversationId]
              : [],
        team_id: activeTeamId,
        include_full_details: false,
      });

      return {
        tickets: data?.tickets || [],
        additional_tickets: data?.additional_tickets || [],
        pagination: data?.pagination,
      };
    },
    placeholderData: (prev) => prev,
    staleTime: 0, // Set staleTime to 0 to ensure immediate refetch when filter changes
    refetchOnMount: true,
    refetchOnWindowFocus: !selectedTicket, // Disable refetch on window focus when sheet is open
    refetchOnReconnect: !selectedTicket, // Disable refetch on reconnect when sheet is open
    enabled: !!accessToken && (options?.enabled ?? true),
  });
};

/**
 * Hook to fetch full ticket details when opening a ticket sheet.
 * Only fetches if the ticket doesn't already have messages (i.e., was loaded in table view mode).
 * Returns the full ticket data with messages, agent_config, etc.
 */
interface UseTicketFullDetailsParams {
  ticketId: string | null;
  ticketMedium: TicketMedium;
  hasMessages: boolean; // Whether the ticket already has messages (full details)
}

const useTicketFullDetails = ({
  ticketId,
  ticketMedium,
  hasMessages,
}: UseTicketFullDetailsParams) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);

  return useQuery({
    queryKey: [QUERY_KEYS.SINGLE_TICKET_FULL_DETAILS, ticketId, ticketMedium],
    queryFn: async () => {
      if (!accessToken || !ticketId) return null;

      const data = await getSingleTicketWithFullDetails(accessToken, ticketId, ticketMedium);

      // Return the first ticket from the response
      return data?.tickets?.[0] || null;
    },
    // Only fetch if we have a ticket ID and the ticket doesn't already have messages
    enabled: !!accessToken && !!ticketId && !hasMessages,
    // Chat tickets change frequently (especially processing), use shorter cache
    staleTime: ticketMedium === TicketMedium.CHAT ? 1 * 60 * 1000 : 5 * 60 * 1000,
  });
};

interface UseTicketSheetDataParams<T> {
  ticketId: string | null;
  ticketMedium: TicketMedium;
  ticketFromAtom: T | null;
  hasMessages: boolean;
}

/** REST/ES path: fetches full ticket details and merges with atom data. */
export const useTicketSheetData = <T>({
  ticketId,
  ticketMedium,
  ticketFromAtom,
  hasMessages,
}: UseTicketSheetDataParams<T>) => {
  const { data: fullTicketData, isLoading: isLoadingFullDetails } = useTicketFullDetails({
    ticketId,
    ticketMedium,
    hasMessages,
  });

  const ticket = useMemo((): T | null => {
    if (fullTicketData == null) return ticketFromAtom;
    return { ...ticketFromAtom, ...fullTicketData } as T;
  }, [ticketFromAtom, fullTicketData]);

  return { ticket, isLoadingFullDetails };
};

// Map frontend sort field names to SQL column names with table alias prefix
const SORT_FIELD_TO_COLUMN: Record<string, string> = {
  created_at: 'c.created_at',
  'session_analysis.sentiment': 'a.sentiment',
  'session_analysis.resolution_status': 'a.resolution_status',
  ticket_type: 'c.ticket_type',
  from_number: 'c.from_number',
  duration_seconds: 'c.call_duration_ms',
  status: 'c.status',
  subject: 'c.email_subject',
};

/** tRPC hook for the tickets table — replaces useTickets when toggle is on. */
export const useTrpcTickets = () => {
  const ticketFilter = useAtomValue(ticketsTicketFilterAtom);
  const globalFilter = useAtomValue<GlobalTicketFilter>(globalTicketFilterAtom);
  const trpcEnabled = useAtomValue(trpcEnabledAtom);
  const selectedTicketSetId = useAtomValue(selectedTicketSetIdAtom);

  const query = useMemo(() => {
    if (!trpcEnabled) return '';
    return buildLuceneQuery({
      ...ticketFilter,
      time_range: updateTimeRangeEndDateToNow(globalFilter.time_range),
    });
  }, [trpcEnabled, ticketFilter, globalFilter]);

  const sortBy = SORT_FIELD_TO_COLUMN[ticketFilter.sort_by] ?? 'c.created_at';
  const sortOrder = ticketFilter.sort_order === 'asc' ? 'ASC' : 'DESC';

  return trpc.tickets.list.useQuery(
    {
      query,
      page: ticketFilter.page ?? 1,
      itemsPerPage: ticketFilter.items_per_page ?? 50,
      sortBy,
      sortOrder,
    },
    { enabled: trpcEnabled && selectedTicketSetId == null },
  );
};

/** Direct tRPC hook for the new sheet components — returns TicketSheetIface with no mapping. */
export const useTrpcTicketSheet = (conversationId: string | null) => {
  const result = trpc.tickets.getById.useQuery(
    { conversationId: conversationId! },
    { enabled: conversationId != null },
  );
  return {
    ticket: result.data?.ticket ?? null,
    isLoading: result.isLoading,
    isError: result.isError,
  };
};

export const useFilters = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const ticketFilter = useAtomValue(ticketsTicketFilterAtom);
  const activeTeamId = useActiveTeamHeader();

  return useQuery({
    queryKey: [QUERY_KEYS.FILTERS, accessToken, ticketFilter.ticket_medium, activeTeamId],
    queryFn: async () => {
      const data = await getFilters(
        accessToken as string,
        ticketFilter.ticket_medium,
        activeTeamId,
      );
      return {
        unique_agents: data?.unique_agents || [],
        unique_ticket_type: data?.unique_ticket_type || [],
        unique_status: data?.unique_status || [],
        unique_experiments: data?.unique_experiments || [],
        unique_versions: data?.unique_versions || [],
        unique_reason: data?.unique_reason || [],
        // unique_signal removed
        unique_groups: data?.unique_groups || [],
        unique_api_names: data?.unique_api_names || [],
        unique_intents: data?.unique_intents || [],
        unique_sub_intents: data?.unique_sub_intents || [],
        unique_api_statuses: data?.unique_api_statuses || [],
        unique_sentiments: data?.unique_sentiments || [],
        unique_hallucination_severity: data?.unique_hallucination_severity || [
          HallucinationSeverity.HIGH,
          HallucinationSeverity.LOW,
          HallucinationSeverity.NONE,
        ],
        unique_languages: data?.unique_languages || [],
        unique_tags: data?.unique_tags || [],
        unique_to_numbers: data?.unique_to_numbers || [],
        unique_resolution_statuses: data?.unique_resolution_statuses || [],
        unique_repeat_sessions: data?.unique_repeat_sessions || [],
        unique_sms_success: data?.unique_sms_success || [],
        unique_environments: data?.unique_environments || [],
        custom_fields: data?.custom_fields || [],
      } as Filters;
    },
    enabled: !!accessToken,
  });
};

export const useVoiceRecordingPresignedURL = ({
  selectedTicket,
}: {
  selectedTicket: VoiceTicket;
}) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const orgId = sessionStorage.getItem('active-org-id-state');
  const debouncedToken = useDebounceAccessToken(accessToken);

  // Add state for the debounced ticket
  const [debouncedTicket, setDebouncedTicket] = useState<VoiceTicket | null>(null);

  // Debounce the ticket selection
  useEffect(() => {
    if (!selectedTicket) {
      setDebouncedTicket(null);
      return;
    }

    const handler = setTimeout(() => {
      setDebouncedTicket(selectedTicket);
    }, 300);

    return () => {
      clearTimeout(handler);
    };
  }, [selectedTicket]);

  // Only process recording URL when debounced ticket is stable
  const isVoiceTicket = debouncedTicket && 'recording_url' in debouncedTicket;
  const recordingUrl = isVoiceTicket ? debouncedTicket.recording_url : '';

  const queryKey = [QUERY_KEYS.VOICE_RECORDINGS, debouncedToken, recordingUrl, orgId];

  return useQuery({
    queryKey,
    queryFn: async () => {
      if (!recordingUrl || !orgId) {
        throw new Error('No voice recording available');
      }
      return getVoiceRecordingPresignedURL(debouncedToken as string, recordingUrl, orgId);
    },
    enabled: !!debouncedToken && !!recordingUrl && !!orgId && !!debouncedTicket,
    refetchOnWindowFocus: false,
    retry: 1,
  });
};

export const useLazyVoiceRecordingPresignedURL = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const orgId = sessionStorage.getItem('active-org-id-state');
  const debouncedToken = useDebounceAccessToken(accessToken);

  return useMutation({
    mutationFn: async (recordingUrl: string) => {
      if (!recordingUrl || !orgId || !debouncedToken) {
        throw new Error('Missing required parameters for voice recording');
      }
      return getVoiceRecordingPresignedURL(debouncedToken, recordingUrl, orgId);
    },
  });
};

// Fetches high level summary analytics

interface UseVoiceTicketHistoryArgsIface {
  fromNumber?: string | null;
  currentCallId?: string | null;
  anchorCreatedAt?: number | null;
  limit?: number;
}

export const useVoiceTicketHistory = (args: UseVoiceTicketHistoryArgsIface) => {
  const { fromNumber, currentCallId, anchorCreatedAt, limit } = { limit: 4, ...args };
  const accessToken = useAtomValue(activeOrgTokenAtom);

  return useQuery({
    queryKey: [
      QUERY_KEYS.VOICE_TICKET_HISTORY,
      accessToken,
      fromNumber,
      currentCallId,
      anchorCreatedAt,
      limit,
    ],
    enabled: !!accessToken && !!fromNumber && anchorCreatedAt != null,
    queryFn: async () => {
      if (
        !accessToken ||
        !fromNumber ||
        anchorCreatedAt === null ||
        anchorCreatedAt === undefined
      ) {
        throw new Error('Missing required parameters');
      }
      return getVoiceTicketHistory(accessToken, {
        from_number: fromNumber,
        anchor_created_at: anchorCreatedAt,
        current_call_id: currentCallId || undefined,
        limit: limit,
      });
    },
  });
};

export const useTicketSets = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const globalTicketFilter = useAtomValue<GlobalTicketFilter>(globalTicketFilterAtom);
  const activeTeamId = useActiveTeamHeader();

  return useQuery({
    queryKey: [QUERY_KEYS.TICKET_SETS, accessToken, globalTicketFilter.ticket_medium, activeTeamId],
    queryFn: async () => {
      if (!accessToken) return { ticket_sets: [] };
      return listTicketSets(accessToken, globalTicketFilter.ticket_medium, activeTeamId);
    },
    enabled: !!accessToken,
  });
};

export const useDeleteTicketSet = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const activeTeamId = useActiveTeamHeader();

  return useMutation({
    mutationFn: async (setId: string) => {
      if (!accessToken) throw new Error('No access token');
      return deleteTicketSet(accessToken, setId, activeTeamId);
    },
  });
};
