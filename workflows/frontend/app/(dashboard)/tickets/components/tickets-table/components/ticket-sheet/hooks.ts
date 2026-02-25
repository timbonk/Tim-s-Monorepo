import { useAtomValue, useSetAtom } from 'jotai';
import {
  selectedTicketAtom as defaultSelectedTicketAtom,
  selectedTicketIndexAtom,
} from '@/jotai/tickets';
import { useState, useEffect, useCallback, useRef } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { useTickets } from '@/app/(dashboard)/tickets/page.state';
import { debounce } from 'lodash';
import type { ChatTicket, EmailTicket, VoiceTicket } from '@/app/(dashboard)/tickets/types';
import { WritableAtom } from 'jotai';
import { activeOrgTokenAtom } from '@/jotai/auth';
import { Agent } from '@/app/(dashboard)/agents/types';
import { toast } from 'sonner';
import { getAgent } from '@/app/(dashboard)/agents/actions';
import { CustomFieldType } from '@/app/(dashboard)/custom_fields/types';
import {
  submitCustomFieldFeedback,
  getFeedbackByTicket,
} from '@/app/(dashboard)/custom_fields/actions';
import type { Medium } from '@analytics-service/dal/psql/Analytics';
import { MEDIUM_LABELS, FIELD_TYPE_TO_CUSTOM_FIELD_TYPE } from './trpc-types';
import type { ResolvedCustomField } from './trpc-types';

interface UseTicketNavigationProps {
  pagination: {
    currentPage: number;
    totalPages: number;
    onPageChange: (page: number) => void;
    rowsPerPage: number;
  };
  ticketIndexAtom?: WritableAtom<number | null, [number | null], void>;
  selectedTicketAtom?: WritableAtom<
    ChatTicket | VoiceTicket | EmailTicket | null,
    [ChatTicket | VoiceTicket | EmailTicket | null],
    void
  >;
  tickets?: Array<ChatTicket | VoiceTicket | EmailTicket>;
  enabled?: boolean;
}

// Helper function to update URL with ticket ID
export const updateUrlWithTicketId = (
  ticket: ChatTicket | VoiceTicket | EmailTicket,
  searchParams: URLSearchParams,
  router: any,
) => {
  if (!ticket) return;

  // Create a new URLSearchParams object with all existing parameters
  const params = new URLSearchParams(searchParams.toString());

  // Only update the relevant ID parameter based on ticket type
  if ('call_id' in ticket) {
    params.set('call_id', ticket.call_id);
    // Only remove the conversation_id if it exists
    if (params.has('conversation_id')) {
      params.delete('conversation_id');
    }
  } else if ('conversation_id' in ticket) {
    params.set('conversation_id', ticket.conversation_id);
    // Only remove the call_id if it exists
    if (params.has('call_id')) {
      params.delete('call_id');
    }
  }

  // Update URL preserving all other parameters
  router.push(`?${params.toString()}`, { scroll: false });
};

// Custom hook for keyboard navigation
export const useTicketNavigation = ({
  pagination,
  ticketIndexAtom = selectedTicketIndexAtom,
  selectedTicketAtom = defaultSelectedTicketAtom,
  tickets: providedTickets,
  enabled = true,
}: UseTicketNavigationProps) => {
  const ticketIndex = useAtomValue(ticketIndexAtom);
  const setTicketIndex = useSetAtom(ticketIndexAtom);
  const setSelectedTicket = useSetAtom(selectedTicketAtom);
  const { data, isFetching } = useTickets();
  const fetchedTickets = data?.tickets || [];
  const tickets = providedTickets || fetchedTickets;
  const router = useRouter();
  const searchParams = useSearchParams();

  // Create a debounced version of the URL update function
  const debouncedUpdateUrl = useRef(
    debounce(
      (
        ticket: ChatTicket | VoiceTicket | EmailTicket,
        params: URLSearchParams,
        routerInstance: any,
      ) => {
        updateUrlWithTicketId(ticket, params, routerInstance);
      },
      300,
    ),
  ).current;

  // Cleanup debounce on unmount
  useEffect(() => {
    return () => {
      debouncedUpdateUrl.cancel();
    };
  }, [debouncedUpdateUrl]);

  // Add keyboard navigation
  useEffect(() => {
    if (!enabled) return;
    const handleKeyDown = async (e: KeyboardEvent) => {
      // Only handle arrow keys if we have a valid ticket index and the sheet is open
      if (ticketIndex === undefined || ticketIndex === null) return;

      if (e.key === 'ArrowUp') {
        e.preventDefault();

        // If going up from the first ticket and not on the first page
        if (ticketIndex === 0 && pagination.currentPage !== 1) {
          await pagination.onPageChange(pagination.currentPage - 1);
          setTicketIndex(pagination.rowsPerPage - 1);
          // Navigate to previous ticket if available
        } else if (ticketIndex > 0) {
          await updateUrlWithTicketId(tickets[ticketIndex - 1], searchParams, router);
          setTicketIndex(ticketIndex - 1);
        }
      } else if (e.key === 'ArrowDown') {
        e.preventDefault();

        // If going down from the last ticket on page and not on the last page
        if (
          ticketIndex === pagination.rowsPerPage - 1 &&
          pagination.currentPage !== pagination.totalPages
        ) {
          await pagination.onPageChange(pagination.currentPage + 1);
          setTicketIndex(0);
          // Navigate to next ticket if available
        } else if (ticketIndex < tickets.length - 1) {
          await updateUrlWithTicketId(tickets[ticketIndex + 1], searchParams, router);
          setTicketIndex(ticketIndex + 1);
        }
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => {
      window.removeEventListener('keydown', handleKeyDown);
    };
  }, [
    ticketIndex,
    pagination.currentPage,
    pagination.totalPages,
    pagination.rowsPerPage,
    pagination.onPageChange,
    setTicketIndex,
    enabled,
  ]);

  // Update selected ticket when index changes
  useEffect(() => {
    if (!enabled) return;
    if (ticketIndex !== null && tickets && tickets.length > 0 && ticketIndex < tickets.length) {
      setSelectedTicket(tickets[ticketIndex]);
    }
  }, [ticketIndex, setSelectedTicket, enabled]); // Removed tickets from dependencies to prevent infinite re-renders

  // Update URL when loading completes after page change
  useEffect(() => {
    if (!enabled) return;
    const isPaginationChange = ticketIndex === 0 || ticketIndex === pagination.rowsPerPage - 1;

    // Only run after loading completes and we have tickets data
    if (
      (!isFetching || providedTickets) &&
      isPaginationChange &&
      tickets &&
      tickets.length > 0 &&
      ticketIndex !== null &&
      ticketIndex < tickets.length
    ) {
      updateUrlWithTicketId(tickets[ticketIndex], searchParams, router);
    }
  }, [isFetching, providedTickets, tickets, ticketIndex, pagination.rowsPerPage, enabled]);
};

// Hook to handle URL updates when ticket sheet opens/closes
export const useTicketSheetUrlSync = (
  isOpen: boolean,
  selectedTicket: ChatTicket | VoiceTicket | EmailTicket | null,
  tickets: Array<ChatTicket | VoiceTicket | EmailTicket>,
  setTicketIndex: (index: number) => void,
) => {
  const router = useRouter();
  const searchParams = useSearchParams();
  const previousIsOpenRef = useRef(isOpen);
  const isUpdatingRef = useRef(false);

  // Set ticket index when a ticket is selected (including from URL)
  useEffect(() => {
    if (selectedTicket && tickets.length > 0) {
      // Find the index of the selected ticket in the tickets array
      let index = -1;

      if ('call_id' in selectedTicket) {
        index = tickets.findIndex(
          (ticket) => 'call_id' in ticket && ticket.call_id === selectedTicket.call_id,
        );
      } else if ('conversation_id' in selectedTicket) {
        index = tickets.findIndex(
          (ticket) =>
            'conversation_id' in ticket &&
            ticket.conversation_id === selectedTicket.conversation_id,
        );
      }

      // Set the index if found
      if (index !== -1) {
        setTicketIndex(index);
      }
    }
  }, [selectedTicket, tickets, setTicketIndex]);

  // Update URL when ticket is opened or closed
  useEffect(() => {
    // Prevent circular updates
    if (isUpdatingRef.current) {
      return;
    }

    // Only update URL if the isOpen state has changed
    if (previousIsOpenRef.current !== isOpen) {
      previousIsOpenRef.current = isOpen;
      isUpdatingRef.current = true;

      if (isOpen && selectedTicket) {
        updateUrlWithTicketId(selectedTicket, searchParams, router);
      } else if (!isOpen) {
        // Remove IDs from URL when closing
        const params = new URLSearchParams(searchParams.toString());
        params.delete('call_id');
        params.delete('conversation_id');
        // Preserve all other parameters
        router.push(`?${params.toString()}`, { scroll: false });
      }

      // Reset the flag after a short delay to allow the URL update to complete
      setTimeout(() => {
        isUpdatingRef.current = false;
      }, 100);
    }
  }, [isOpen, selectedTicket]); // Removed router and searchParams from dependencies

  return { router, searchParams };
};

/**
 * Loads an agent for test case creation with proper error handling
 */
const loadAgentForTestCase = async (accessToken: string, agentId: string): Promise<Agent> => {
  const agent = await getAgent(accessToken, agentId, false);
  if (!agent) throw new Error('Agent not found');
  return agent as Agent;
};

// Hook to centralize handleCreateTestCase logic
export const useCreateTestCaseHandler = () => {
  const accessToken = useAtomValue(activeOrgTokenAtom);

  return async (
    agentId: string | undefined,
    setAgent: (agent: Agent) => void,
    setOpen: (open: boolean) => void,
  ) => {
    if (!agentId) {
      toast.error('Missing agent information to create test case');
      return;
    }
    if (!accessToken) {
      toast.error('Authentication required to create test case');
      return;
    }
    try {
      const agent = await loadAgentForTestCase(accessToken, agentId);
      setAgent(agent);
      setOpen(true);
    } catch (error) {
      toast.error('Failed to load agent data');
    }
  };
};

// ── Custom field feedback ──

interface UseCustomFieldFeedbackArgsIface {
  conversationId: string | undefined;
  medium: Medium | undefined;
  accessToken: string | null;
}

export const useCustomFieldFeedback = ({
  conversationId,
  medium,
  accessToken,
}: UseCustomFieldFeedbackArgsIface) => {
  const [feedbackDialogOpen, setFeedbackDialogOpen] = useState(false);
  const [feedbackReason, setFeedbackReason] = useState('');
  const [selectedCustomField, setSelectedCustomField] = useState<ResolvedCustomField | null>(null);
  const [feedbackSubmitting, setFeedbackSubmitting] = useState<Record<string, boolean>>({});
  const [existingFeedback, setExistingFeedback] = useState<
    Record<string, { is_correct: boolean; reason: string }>
  >({});

  useEffect(() => {
    const loadExistingFeedback = async () => {
      if (conversationId == null || accessToken == null) return;
      try {
        const feedbacks = await getFeedbackByTicket(accessToken, conversationId);
        const feedbackMap: Record<string, { is_correct: boolean; reason: string }> = {};
        for (const fb of feedbacks) {
          feedbackMap[fb.custom_field_name] = {
            is_correct: fb.is_correct,
            reason: fb.reason,
          };
        }
        setExistingFeedback(feedbackMap);
      } catch (error) {
        console.error('Error loading existing feedback:', error);
      }
    };
    loadExistingFeedback();
  }, [conversationId, accessToken]);

  const submitFeedback = useCallback(
    async (cf: ResolvedCustomField, isCorrect: boolean, reason?: string) => {
      if (conversationId == null || medium == null || accessToken == null) {
        toast.error('Missing ticket or authentication');
        return;
      }
      const fieldKey = cf.field_name;
      setFeedbackSubmitting((prev) => ({ ...prev, [fieldKey]: true }));
      try {
        const response = await submitCustomFieldFeedback(
          accessToken,
          {
            name: cf.field_name,
            field_type:
              cf.field_type != null
                ? FIELD_TYPE_TO_CUSTOM_FIELD_TYPE[cf.field_type]
                : CustomFieldType.STRING,
            string_val: cf.field_type === 'string' ? (cf.value as string) : undefined,
            number_val: cf.field_type === 'number' ? (cf.value as number) : undefined,
            boolean_val: cf.field_type === 'boolean' ? (cf.value as boolean) : undefined,
            json_val:
              cf.field_type === 'object' ? (cf.value as Record<string, unknown>) : undefined,
          },
          conversationId,
          MEDIUM_LABELS[medium] ?? 'unknown',
          isCorrect,
          reason,
        );
        setExistingFeedback((prev) => ({
          ...prev,
          [fieldKey]: { is_correct: isCorrect, reason: reason ?? '' },
        }));
        toast.success(response.updated ? 'Feedback updated!' : 'Feedback submitted!');
      } catch (error) {
        console.error('Error submitting feedback:', error);
        toast.error(error instanceof Error ? error.message : 'Failed to submit feedback');
        throw error;
      } finally {
        setFeedbackSubmitting((prev) => ({ ...prev, [fieldKey]: false }));
      }
    },
    [conversationId, medium, accessToken],
  );

  const handleThumbsUp = useCallback(
    async (cf: ResolvedCustomField) => {
      try {
        await submitFeedback(cf, true);
      } catch {
        // toast already shown
      }
    },
    [submitFeedback],
  );

  const handleThumbsDown = useCallback((cf: ResolvedCustomField) => {
    setSelectedCustomField(cf);
    setFeedbackReason('');
    setFeedbackDialogOpen(true);
  }, []);

  const onDialogSubmit = useCallback(async () => {
    if (selectedCustomField == null) return;
    try {
      await submitFeedback(selectedCustomField, false, feedbackReason);
      setFeedbackDialogOpen(false);
      setSelectedCustomField(null);
      setFeedbackReason('');
    } catch {
      // dialog stays open for retry
    }
  }, [selectedCustomField, feedbackReason, submitFeedback]);

  const cancelFeedbackDialog = useCallback(() => {
    setFeedbackDialogOpen(false);
    setSelectedCustomField(null);
    setFeedbackReason('');
  }, []);

  return {
    feedbackSubmitting,
    existingFeedback,
    handleThumbsUp,
    handleThumbsDown,
    feedbackDialogOpen,
    setFeedbackDialogOpen,
    feedbackReason,
    setFeedbackReason,
    selectedCustomField,
    onDialogSubmit,
    cancelFeedbackDialog,
  };
};
