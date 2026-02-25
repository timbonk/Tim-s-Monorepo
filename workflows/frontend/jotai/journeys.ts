import { atom } from 'jotai';
import { atomWithStorage } from 'jotai/utils';
import {
  SortBy,
  SortOrder,
  TimePeriod,
  TicketMedium,
  JourneysTicketTableFilter,
} from '@/app/(dashboard)/journeys/types';
import { DEFAULT_JOURNEY_STEPS } from '@/app/(dashboard)/journeys/constants';

// Default filter state
const defaultJourneysTicketTableFilter: JourneysTicketTableFilter = {
  ticket_medium: TicketMedium.VOICE,
  sort_by: SortBy.CREATED_AT,
  sort_order: SortOrder.DESC,
  page: 1,
  items_per_page: 50,
  tz_str: 'UTC',
  journey_steps: DEFAULT_JOURNEY_STEPS,
  duration_range: {
    min: 0,
    max: 0,
  },
};

// Filter state for journeys ticket table
export const journeysTicketFilterAtom = atom<JourneysTicketTableFilter>(
  defaultJourneysTicketTableFilter,
);

// Reset filter atom
export const resetJourneysFilterAtom = atom(null, (get, set) => {
  set(journeysTicketFilterAtom, defaultJourneysTicketTableFilter);
});

// Selected ticket index in the journeys table
export const selectedJourneysTableTicketIndexAtom = atom<number | null>(null);

// Selected ticket in the journeys table
export const selectedJourneysTableTicketAtom = atom<any>(null);

// Current journey result index
export const currentJourneyResultIndexAtom = atom<number>(0);

// Whether a journey has been selected
export const hasSelectedJourneyAtom = atom<boolean>(false);

// Selected journey ID - persisted in localStorage
export const selectedJourneyIdSyncAtom = atomWithStorage<string | null>('selectedJourneyId', null);

// Selected journey steps - persisted in localStorage
export const selectedJourneyStepsSyncAtom = atomWithStorage<string[]>(
  'selectedJourneySteps',
  DEFAULT_JOURNEY_STEPS,
);
