/**
 * Shared utility for updating tickets filter from Atlas handlers
 */

import { ticketsTicketFilterAtom } from '@/jotai/tickets';
import { toast } from 'sonner';
import { getDefaultStore } from 'jotai';
import { TicketMedium } from '@/app/(dashboard)/tickets/types';
import { pluralize } from '@/app/(dashboard)/agents/utils';

/**
 * Update the tickets filter with specific ticket IDs
 * @param ticketIds - Array of ticket IDs to filter by
 * @param ticketMedium - Medium type (voice, chat, email)
 * @param source - Source description for the toast message
 */
export const updateTicketsFilterWithIds = (
  ticketIds: string[],
  ticketMedium: TicketMedium,
  source: string = 'Atlas',
): void => {
  const store = getDefaultStore();

  store.set(ticketsTicketFilterAtom, (currentFilter) => ({
    ...currentFilter,
    additional_conversation_ids: ticketIds,
    conversation_ids: [],
    ticket_medium: ticketMedium,
    page: 1,
  }));

  toast.success(
    ticketIds.length > 0
      ? `Showing ${ticketIds.length} ${pluralize(ticketIds.length, 'ticket')} from ${source}`
      : `Cleared ${source} filter`,
    {
      description: ticketIds.length > 0 ? 'Added to current view' : 'Reset to all tickets',
    },
  );
};
