import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useAtomValue } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { QATicket, QATicketFilters } from './types';
import {
  getAllQATickets,
  getQAAttributes,
  updateQATicket,
  deleteQATicket,
  autoAssignQATickets,
} from './actions';
import { toast } from 'sonner';
import { useDebounceAccessToken } from '@/hooks/auth/debounceAccessToken';
import { AutoAssignPayload } from './types';
import { useTeams } from '@/hooks/useTeams';

// Query keys for caching
const QUERY_KEYS = {
  QA_TICKETS: 'qa_tickets',
  QA_ATTRIBUTES: 'qa_attributes',
} as const;

// Get all QA tickets with filters
export const useGetAllQATickets = (filters: QATicketFilters = {}) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debouncedToken = useDebounceAccessToken(accessToken);
  const { currentTeam } = useTeams();

  return useQuery({
    queryKey: [QUERY_KEYS.QA_TICKETS, debouncedToken, currentTeam?.id, JSON.stringify(filters)],
    queryFn: async () => {
      if (!debouncedToken) throw new Error('No access token available');

      // Add team_id to filters
      const filtersWithTeam = {
        ...filters,
        team_id: currentTeam?.id,
      };

      return getAllQATickets(debouncedToken as string, filtersWithTeam);
    },
    enabled: !!debouncedToken,
  });
};

// Get QA attributes (reviewers, agents, statuses, priorities)
export const useGetQAAttributes = (ticketMedium?: string) => {
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debouncedToken = useDebounceAccessToken(accessToken);
  const { currentTeam } = useTeams();

  return useQuery({
    queryKey: [QUERY_KEYS.QA_ATTRIBUTES, debouncedToken, ticketMedium, currentTeam?.id],
    queryFn: async () => {
      if (!debouncedToken) throw new Error('No access token available');
      return getQAAttributes({
        accessToken: debouncedToken as string,
        ticketMedium: ticketMedium,
        teamId: currentTeam?.id,
      });
    },
    enabled: !!debouncedToken,
  });
};

// Update QA ticket with optimistic updates
export const useUpdateQATicket = () => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debouncedToken = useDebounceAccessToken(accessToken);
  const { currentTeam } = useTeams();

  return useMutation({
    mutationFn: async (qaTicketData: Partial<QATicket>) => {
      if (!debouncedToken) throw new Error('No access token');
      return updateQATicket(debouncedToken as string, qaTicketData);
    },
    onMutate: async (updatedQATicketData) => {
      if (updatedQATicketData.call_notes || updatedQATicketData.review_comments) return;

      // Cancel any outgoing refetches for all QA ticket queries
      await queryClient.cancelQueries({
        queryKey: [QUERY_KEYS.QA_TICKETS, debouncedToken, currentTeam?.id],
      });

      // Get all QA ticket queries and update them optimistically
      const queryCache = queryClient.getQueryCache();
      const qaTicketQueries = queryCache.findAll({
        queryKey: [QUERY_KEYS.QA_TICKETS, debouncedToken, currentTeam?.id],
      });

      const previousQueries: Array<{ queryKey: any; data: any }> = [];

      // Update each query optimistically
      qaTicketQueries.forEach((query) => {
        const previousData = query.state.data as any;
        if (previousData?.qa_tickets) {
          const updatedQATickets = {
            ...previousData,
            qa_tickets: previousData.qa_tickets.map((ticket: QATicket) =>
              ticket.id === updatedQATicketData.id ? { ...ticket, ...updatedQATicketData } : ticket,
            ),
          };

          queryClient.setQueryData(query.queryKey, updatedQATickets);
          previousQueries.push({ queryKey: query.queryKey, data: previousData });
        }
      });

      // Return the snapshots so we can rollback in case of error
      return { previousQueries };
    },
    onError: (err, updatedQATicketData, context) => {
      // If the mutation fails, use the context returned from onMutate to rollback
      if (context?.previousQueries) {
        context.previousQueries.forEach(({ queryKey, data }) => {
          queryClient.setQueryData(queryKey, data);
        });
      }
      toast.error(`Failed to update QA ticket: ${err.message}`);
    },
    onSuccess: (data, updatedQATicketData) => {
      if (updatedQATicketData.call_notes || updatedQATicketData.review_comments) return;

      // Explicitly invalidate queries to ensure data is in sync with server
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.QA_TICKETS, debouncedToken, currentTeam?.id],
        exact: false,
      });
    },
  });
};

// Delete QA ticket with optimistic updates
export const useDeleteQATicket = () => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debouncedToken = useDebounceAccessToken(accessToken);
  const { currentTeam } = useTeams();

  return useMutation({
    mutationFn: async (qaTicketId: string) => {
      if (!debouncedToken) throw new Error('No access token');
      return deleteQATicket(debouncedToken as string, qaTicketId);
    },
    onMutate: async (qaTicketIdToDelete) => {
      // Cancel any outgoing refetches for all QA ticket queries
      await queryClient.cancelQueries({
        queryKey: [QUERY_KEYS.QA_TICKETS, debouncedToken, currentTeam?.id],
      });

      // Get all QA ticket queries and update them optimistically
      const queryCache = queryClient.getQueryCache();
      const qaTicketQueries = queryCache.findAll({
        queryKey: [QUERY_KEYS.QA_TICKETS, debouncedToken, currentTeam?.id],
      });

      const previousQueries: Array<{ queryKey: any; data: any }> = [];

      // Update each query optimistically
      qaTicketQueries.forEach((query) => {
        const previousData = query.state.data as any;
        if (previousData?.qa_tickets) {
          const filteredQATickets = {
            ...previousData,
            qa_tickets: previousData.qa_tickets.filter(
              (ticket: QATicket) => ticket.id !== qaTicketIdToDelete,
            ),
            pagination: {
              ...previousData.pagination,
              total: previousData.pagination.total - 1,
            },
          };

          queryClient.setQueryData(query.queryKey, filteredQATickets);
          previousQueries.push({ queryKey: query.queryKey, data: previousData });
        }
      });

      // Return the snapshots so we can rollback in case of error
      return { previousQueries };
    },
    onError: (err, qaTicketIdToDelete, context) => {
      // If the mutation fails, use the context returned from onMutate to rollback
      if (context?.previousQueries) {
        context.previousQueries.forEach(({ queryKey, data }) => {
          queryClient.setQueryData(queryKey, data);
        });
      }
      toast.error(`Failed to delete QA ticket: ${err.message}`);
    },
    onSuccess: (data, qaTicketIdToDelete) => {
      toast.success('QA ticket deleted successfully');

      // Explicitly invalidate queries to ensure data is in sync with server
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.QA_TICKETS, debouncedToken, currentTeam?.id],
        exact: false,
      });
    },
  });
};

// Bulk auto assign hook
export const useAutoAssignQATickets = () => {
  const queryClient = useQueryClient();
  const accessToken = useAtomValue(activeOrgTokenAtom);
  const debouncedToken = useDebounceAccessToken(accessToken);
  const { currentTeam } = useTeams();

  return useMutation({
    mutationFn: async (payload: AutoAssignPayload) => {
      if (!debouncedToken) throw new Error('No access token');
      return autoAssignQATickets(debouncedToken as string, payload);
    },
    onSuccess: () => {
      toast.success('QA tickets populated successfully');
      queryClient.invalidateQueries({
        queryKey: [QUERY_KEYS.QA_TICKETS, debouncedToken, currentTeam?.id],
        exact: false,
      });
    },
    onError: (err: any) => {
      toast.error(err.message);
    },
  });
};
