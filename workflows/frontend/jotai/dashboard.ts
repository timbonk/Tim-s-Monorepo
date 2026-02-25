import { DEFAULT_GLOBAL_TICKET_FILTER } from '@/app/(dashboard)/dashboard/constants';
import { atom } from 'jotai';
import { atomWithStorage } from 'jotai/utils';
import {
  getDashboardInitialState,
  serializeDashboardFilterToURLParams,
} from '@/lib/urlParams/ticketFilterUrlParams';
import { AtlasReferenceType, AtlasReferenceSection } from '@/app/constants/atlasTools';
import { TESTER_SIDEBAR_DEFAULT_WIDTH } from '@/constants/sidebar';

// Global filter atom that affects all screens
export const globalTicketFilterAtom = atom(
  typeof window !== 'undefined'
    ? (() => {
        const { filter } = getDashboardInitialState();
        return filter;
      })()
    : DEFAULT_GLOBAL_TICKET_FILTER,
);

// Derived atom that combines global and table-specific filters
export const combinedTicketFilterAtom = atom((get) => ({
  ...get(globalTicketFilterAtom),
}));

// URL sync atom specifically for global filters
export const globalUrlSyncAtom = atom(null, (get, set, update: null) => {
  if (typeof window !== 'undefined') {
    const globalFilter = get(globalTicketFilterAtom);
    const params = serializeDashboardFilterToURLParams(globalFilter);
    const newURL = `${window.location.pathname}?${params.toString()}`;
    window.history.pushState({}, '', newURL);
  }
});

export const chartHeightAtom = atom(600); // Default height
export const tagsTableHeightAtom = atom(450); // Default height

// Atom to store the selected dashboard view ID with local storage persistence
export const selectedViewIdAtom = atom<string | undefined>(
  typeof window !== 'undefined'
    ? (() => {
        // First try to get from URL params
        const params = new URLSearchParams(window.location.search);
        const viewFromUrl = params.get('view');
        if (viewFromUrl) {
          // If found in URL, save to local storage and return
          localStorage.setItem('dashboard_view_id', viewFromUrl);
          return viewFromUrl;
        }
        // If not in URL, try local storage
        const viewFromStorage = localStorage.getItem('dashboard_view_id');
        return viewFromStorage || undefined;
      })()
    : undefined,
);

// Atom to sync selected view ID with local storage
export const selectedViewIdSyncAtom = atom(
  (get) => get(selectedViewIdAtom),
  (get, set, newValue: string | undefined) => {
    set(selectedViewIdAtom, newValue);
    if (typeof window !== 'undefined') {
      if (newValue) {
        localStorage.setItem('dashboard_view_id', newValue);
      } else {
        localStorage.removeItem('dashboard_view_id');
      }
    }
  },
);

// Atom to track the current drill-down path for the Intents Drill Down view
export const intentsDrilldownPathAtom = atom<string[]>([]);

// Derived atom to get the current drill level
export const intentsDrilldownLevelAtom = atom((get) => {
  const path = get(intentsDrilldownPathAtom);
  return path.length;
});

// Atlas sidebar state atoms (for page content resize)
export const isAtlasSidebarOpenAtom = atom<boolean>(false);
export const atlasSidebarWidthAtom = atom<number>(420);

// Tester sidebar width (resizable)
export const testerSidebarWidthAtom = atomWithStorage<number>(
  'tester_sidebar_width',
  TESTER_SIDEBAR_DEFAULT_WIDTH,
);

// Sidebar content mode enum
export enum SidebarContentMode {
  TESTER = 'tester',
  HISTORY = 'history',
}

export type TesterSidebarState = {
  mode: SidebarContentMode;
  open: boolean;
};

export const testerSidebarStateAtom = atomWithStorage<TesterSidebarState>('tester_sidebar_state', {
  mode: SidebarContentMode.TESTER,
  open: true,
});

// Atlas ticket references atom - stores references (tickets, graphs, etc.) in the current chat
export interface AtlasReference {
  type: AtlasReferenceType;
  id: string;
  label?: string;
  metadata?: {
    clicked_section?: AtlasReferenceSection | string;
    section_value?: string;
    full_data?: string;
    [key: string]: string | undefined;
  };
}
export const atlasTicketReferencesAtom = atom<AtlasReference[]>([]);

// Sales mode atom with localStorage persistence
export const salesModeAtom = atomWithStorage<boolean>('sales_mode', false);
