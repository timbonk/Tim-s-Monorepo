import { ChatTicket, EmailTicket, VoiceTicket } from '@/app/(dashboard)/tickets/types';
import { atom } from 'jotai';
import { DEFAULT_INSIGHTS_TABLE_FILTER } from '@/app/(dashboard)/insights/constants';
import { InsightsTicketTableFilter } from '@/app/(dashboard)/insights/types';

// Main tickets filter atom
export const insightsTicketFilterAtom = atom<InsightsTicketTableFilter>({
  ...DEFAULT_INSIGHTS_TABLE_FILTER,
});
export const selectedInsightsTableTicketAtom = atom<ChatTicket | VoiceTicket | EmailTicket | null>(
  null,
);
export const selectedInsightsTableTicketIndexAtom = atom<number | null>(null);

// Atom for the current insight result index
export const currentInsightResultIndexAtom = atom<number>(0);

// Atom to track if user has selected an improvement item
export const hasSelectedImprovementAtom = atom<boolean>(false);

// ---------------------------------------------------------------------------
// Persist the user's last-selected Insight across sessions (localStorage)
// ---------------------------------------------------------------------------

// Atom to persist the user's last-selected Insight ID.
// Initialise with `null` so the value is identical on the server and the client during
// the initial render. Read from `localStorage` *after* the component tree has mounted
// on the client to avoid hydration mismatches in SSR.
export const selectedInsightIdAtom = atom<string | null>(null);

// When the first component subscribes to the atom on the client, load the saved value
// from localStorage (if any). Jotai will re-render consumers once this `set` executes.
selectedInsightIdAtom.onMount = (set) => {
  if (typeof window !== 'undefined') {
    const stored = localStorage.getItem('selectedInsightId');
    if (stored) {
      set(stored);
    }
  }
};

export const selectedInsightIdSyncAtom = atom(
  (get) => get(selectedInsightIdAtom),
  (_, set, newVal: string | null) => {
    set(selectedInsightIdAtom, newVal);
    if (typeof window !== 'undefined') {
      if (newVal) {
        localStorage.setItem('selectedInsightId', newVal);
      } else {
        localStorage.removeItem('selectedInsightId');
      }
    }
  },
);
