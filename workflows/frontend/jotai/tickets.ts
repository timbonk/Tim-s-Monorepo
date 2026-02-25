import { ChatTicket, EmailTicket, VoiceTicket } from '@/app/(dashboard)/tickets/types';
import { DEFAULT_TICKETS_TABLE_FILTER } from '@/app/(dashboard)/dashboard/constants';
import { ActiveTab } from '@/app/(dashboard)/tickets/types';
import { atom } from 'jotai';
import {
  parseTicketsURLParams,
  getTicketsInitialState,
} from '@/lib/urlParams/ticketFilterUrlParams';
import { atomWithStorage } from 'jotai/utils';
import { globalTicketFilterAtom } from './dashboard';
import { TicketFilter } from '@/app/(dashboard)/dashboard/types';
import { TicketSet } from '@/app/(dashboard)/tickets/types';

// Main tickets filter atom
export const ticketsTicketFilterAtom = atom<TicketFilter>(
  typeof window !== 'undefined'
    ? (() => {
        const { filter } = getTicketsInitialState();
        const globalFilter = globalTicketFilterAtom.init;
        return {
          ...DEFAULT_TICKETS_TABLE_FILTER,
          ...filter,
          ticket_medium: globalFilter.ticket_medium,
          time_range: globalFilter.time_range,
        };
      })()
    : DEFAULT_TICKETS_TABLE_FILTER,
);

// Write-only atom to sync with global filter
export const syncWithGlobalFilterAtom = atom(null, (get, set) => {
  const globalFilter = get(globalTicketFilterAtom);
  const currentFilter = get(ticketsTicketFilterAtom);

  // Only update if global filter values are different
  if (
    currentFilter.ticket_medium !== globalFilter.ticket_medium ||
    currentFilter.time_range.lookback !== globalFilter.time_range.lookback ||
    currentFilter.time_range.start_time !== globalFilter.time_range.start_time ||
    currentFilter.time_range.end_time !== globalFilter.time_range.end_time
  ) {
    // Use setTimeout to break potential update cycles
    setTimeout(() => {
      set(ticketsTicketFilterAtom, {
        ...currentFilter, // Preserve other filter values
        ticket_medium: globalFilter.ticket_medium,
        time_range: globalFilter.time_range,
      });
    }, 0);
  }
});

export const activeTabAtom = atom(
  typeof window !== 'undefined'
    ? (() => {
        const params = new URLSearchParams(window.location.search);
        const { activeTab } = parseTicketsURLParams(params);
        return activeTab;
      })()
    : ActiveTab.OVERVIEW,
);

// Initialize selectedTicketAtom with URL parameters if available
export const selectedTicketAtom = atom<ChatTicket | VoiceTicket | EmailTicket | null>(null);

// URL sync atom for selected ticket
export const syncSelectedTicketWithUrlAtom = atom(
  null,
  (get, set, ticket: ChatTicket | VoiceTicket | EmailTicket | null) => {
    set(selectedTicketAtom, ticket);

    if (typeof window !== 'undefined') {
      const url = new URL(window.location.href);

      // Clear existing IDs
      url.searchParams.delete('call_id');
      url.searchParams.delete('conversation_id');

      // Add new ID if ticket is provided
      if (ticket) {
        if ('call_id' in ticket) {
          url.searchParams.set('call_id', ticket.call_id);
        } else if ('conversation_id' in ticket) {
          url.searchParams.set('conversation_id', ticket.conversation_id);
        }
      }

      // Update URL without refreshing the page
      window.history.replaceState({}, '', url.toString());
    }
  },
);

export const selectedTransferReasonsAtom = atomWithStorage<string[]>(
  'selected-transfer-reasons',
  [],
);
// selectedSignal removed

// Add this reset atom
export const resetTicketsFilterAtom = atom(null, (get, set) => {
  const globalFilter = get(globalTicketFilterAtom);
  set(ticketsTicketFilterAtom, {
    ...DEFAULT_TICKETS_TABLE_FILTER,
    ticket_medium: globalFilter.ticket_medium,
    time_range: globalFilter.time_range,
  });
});

export const selectedTicketIndexAtom = atom<number | null>(null);

// Atom to store the selected dashboard view ID with local storage persistence
export const selectedTicketsTableViewIdAtom = atom<string | undefined>(
  typeof window !== 'undefined'
    ? (() => {
        // First try to get from URL params
        const params = new URLSearchParams(window.location.search);
        const viewFromUrl = params.get('view');
        if (viewFromUrl) {
          // If found in URL, save to local storage and return
          localStorage.setItem('tickets_table_view_id', viewFromUrl);
          return viewFromUrl;
        }
        // If not in URL, try local storage
        const viewFromStorage = localStorage.getItem('tickets_table_view_id');
        return viewFromStorage || undefined;
      })()
    : undefined,
);

// Atom to sync selected view ID with local storage
export const selectedViewIdSyncAtom = atom(
  (get) => get(selectedTicketsTableViewIdAtom),
  (get, set, newValue: string | undefined) => {
    set(selectedTicketsTableViewIdAtom, newValue);
    if (typeof window !== 'undefined') {
      if (newValue) {
        localStorage.setItem('tickets_table_view_id', newValue);
      } else {
        localStorage.removeItem('tickets_table_view_id');
      }
    }
  },
);

// Ticket Sets atoms
export const ticketSetsAtom = atom<TicketSet[]>([]);
export const selectedTicketSetIdAtom = atom<string | null>(null);

// Internal-only toggle: fetch tickets data from Postgres (tRPC) instead of Elasticsearch (REST).
// Activate via browser console: localStorage.setItem('use-trpc-tickets', 'true') then reload.
export const trpcEnabledAtom = atomWithStorage<boolean>('use-trpc-tickets', false);
